from typing import Annotated, cast

from fastapi import Depends, Request

from photo_api.container import Container
from photo_api.features.auth.models import User
from photo_api.features.guests.models import GuestSession
from photo_api.http.cookies import STUDIO_COOKIE, guest_cookie


def get_container(request: Request) -> Container:
    # app.state is untyped; create_app is the only writer.
    return cast(Container, request.app.state.container)


ContainerDep = Annotated[Container, Depends(get_container)]


def _current_user(request: Request, container: ContainerDep) -> User:
    return container.auth.authenticate(request.cookies.get(STUDIO_COOKIE))


CurrentUser = Annotated[User, Depends(_current_user)]


def _guest_session(slug: str, request: Request, container: ContainerDep) -> GuestSession:
    """404 for a draft or unknown event, then 401 without this event's session."""
    event = container.events.published(slug)
    return container.guests.authenticate(event, request.cookies.get(guest_cookie(event.id)))


CurrentGuest = Annotated[GuestSession, Depends(_guest_session)]
