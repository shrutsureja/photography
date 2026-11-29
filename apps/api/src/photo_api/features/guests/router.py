from fastapi import APIRouter, Request, Response

from photo_api.features.guests import models, schemas
from photo_api.features.guests.service import SESSION_LIFETIME
from photo_api.http.cookies import guest_cookie, set_cookie, visitor_id
from photo_api.http.deps import ContainerDep, CurrentGuest

router = APIRouter(prefix="/public/events/{slug}", tags=["guests"])


def _session(session: models.GuestSession, container: ContainerDep) -> schemas.GuestSession:
    return schemas.GuestSession(
        guest_name=session.guest_name,
        consented=session.consented,
        unlocked=session.unlocked,
        event_slug=session.event.slug,
        last_search_id=container.guests.last_search_id(session),
    )


@router.get("")
def public_event(
    slug: str, request: Request, response: Response, container: ContainerDep
) -> schemas.PublicEvent:
    view = container.guests.public_event(slug)
    visitor_id(request, response, secure=container.settings.cookie_secure)
    return schemas.PublicEvent.model_validate(view)


@router.post("/enter")
def enter_event(
    slug: str, body: schemas.EnterRequest, request: Request, response: Response, container: ContainerDep
) -> schemas.GuestSession:
    secure = container.settings.cookie_secure
    visitor = visitor_id(request, response, secure=secure)
    result = container.guests.enter(slug, body.name, body.phone, body.consent_version, visitor)
    set_cookie(response, guest_cookie(result.session.event.id), result.token, SESSION_LIFETIME, secure=secure)
    return _session(result.session, container)


@router.get("/session")
def guest_session(session: CurrentGuest, container: ContainerDep) -> schemas.GuestSession:
    return _session(session, container)


@router.post("/consent")
def give_consent(
    body: schemas.ConsentRequest, session: CurrentGuest, container: ContainerDep
) -> schemas.GuestSession:
    return _session(container.guests.consent(session, body.consent_version), container)


@router.post("/unlock")
def unlock(
    body: schemas.UnlockRequest, session: CurrentGuest, container: ContainerDep
) -> schemas.GuestSession:
    return _session(container.guests.unlock(session, body.code), container)


@router.delete("/session/data", status_code=204)
def erase_session_data(session: CurrentGuest, container: ContainerDep) -> None:
    container.guests.erase(session)
