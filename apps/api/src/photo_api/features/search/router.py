import uuid
from functools import partial
from typing import cast

from anyio.to_thread import run_sync
from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from photo_api.features.gallery.schemas import MatchedPhoto
from photo_api.features.search.schemas import Feedback, SearchResult
from photo_api.http.deps import ContainerDep, CurrentGuest
from photo_api.http.face_gate import FaceGate
from photo_api.http.pagination import CountedPageOf, PageDep
from photo_api.http.selfie import OPENAPI_BODY, read_selfie

router = APIRouter(prefix="/public/events/{slug}/searches", tags=["search"])


@router.post("", openapi_extra=OPENAPI_BODY)
async def search_by_selfie(request: Request, session: CurrentGuest, container: ContainerDep) -> SearchResult:
    # app.state is untyped; create_app is the only writer.
    gate = cast(FaceGate, request.app.state.face_gate)
    # Raises `busy` before the picture is read when too many are already waiting.
    with gate.admit():
        # Refuse without consent before a single byte of the picture is read.
        await run_in_threadpool(container.search.require_consent, session)
        selfie = await read_selfie(request)
        # Its own limit on threads: waiting selfies must not use up the pool every other request needs.
        outcome = await run_sync(partial(container.search.search, session, selfie), limiter=gate.limiter)
    return SearchResult.model_validate(outcome)


@router.get("/{search_id}/photos")
def search_photos(
    search_id: uuid.UUID, session: CurrentGuest, page: PageDep, container: ContainerDep
) -> CountedPageOf[MatchedPhoto]:
    found = container.search.matches(session, search_id, page)
    return CountedPageOf[MatchedPhoto](
        items=[MatchedPhoto.model_validate(item) for item in found.items],
        next_cursor=found.next_cursor,
        total=found.total,
    )


@router.post("/{search_id}/feedback", status_code=204)
def search_feedback(
    search_id: uuid.UUID, body: Feedback, session: CurrentGuest, container: ContainerDep
) -> None:
    container.search.feedback(session, search_id, body.verdict, body.photo_id)
