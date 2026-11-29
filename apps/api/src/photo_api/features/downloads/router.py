import uuid

from fastapi import APIRouter

from photo_api.features.downloads.schemas import ZipDownload, ZipRequest
from photo_api.http.deps import ContainerDep, CurrentGuest

router = APIRouter(prefix="/public/events/{slug}/downloads", tags=["downloads"])


@router.post("")
def request_zip(body: ZipRequest, session: CurrentGuest, container: ContainerDep) -> ZipDownload:
    if body.search_id is not None:
        view = container.downloads.request_matches(session, body.search_id, body.quality)
    else:
        view = container.downloads.request_photos(session, body.photo_ids or [], body.quality)
    return ZipDownload.model_validate(view)


@router.get("/{download_id}")
def get_zip(download_id: uuid.UUID, session: CurrentGuest, container: ContainerDep) -> ZipDownload:
    return ZipDownload.model_validate(container.downloads.view(session, download_id))
