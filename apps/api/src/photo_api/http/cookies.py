"""Session and visitor cookies: HTTP-only, SameSite=Lax."""

import uuid
from datetime import timedelta

from fastapi import Request, Response

from photo_api.core.ids import new_id

STUDIO_COOKIE = "photo_session"
VISITOR_COOKIE = "photo_visitor"
VISITOR_LIFETIME = timedelta(days=180)


def guest_cookie(event_id: uuid.UUID) -> str:
    # One per event, so visiting a second event does not sign a guest out of the first.
    return f"photo_guest_{event_id.hex}"


def set_cookie(response: Response, name: str, value: str, lifetime: timedelta, *, secure: bool) -> None:
    response.set_cookie(
        name,
        value,
        max_age=int(lifetime.total_seconds()),
        path="/",
        secure=secure,
        httponly=True,
        samesite="lax",
    )


def visitor_id(request: Request, response: Response, *, secure: bool) -> uuid.UUID:
    """The random id that joins one browser's steps in the statistics. Creates it when missing."""
    try:
        current = uuid.UUID(request.cookies.get(VISITOR_COOKIE, ""))
    except ValueError:
        current = new_id()
        set_cookie(response, VISITOR_COOKIE, str(current), VISITOR_LIFETIME, secure=secure)
    return current
