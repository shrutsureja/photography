import uuid

from fastapi import APIRouter, Request, Response

from photo_api.features.analytics.models import Actor, EventName
from photo_api.features.analytics.schemas import Stats, TrackRequest
from photo_api.http.cookies import visitor_id
from photo_api.http.deps import ContainerDep, CurrentUser

router = APIRouter(tags=["analytics"])


@router.post("/public/events/{slug}/track", status_code=204)
def track(
    slug: str, body: TrackRequest, request: Request, response: Response, container: ContainerDep
) -> None:
    visitor = visitor_id(request, response, secure=container.settings.cookie_secure)
    container.analytics.track(slug, EventName(body.name), Actor(visitor, None), body.properties.model_dump())


@router.get("/events/{event_id}/stats")
def event_stats(event_id: uuid.UUID, user: CurrentUser, container: ContainerDep) -> Stats:
    return Stats.model_validate(container.analytics.stats(user.id, event_id))
