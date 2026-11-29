import uuid
from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

GuestName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[^\x00]*$")
]


class PublicEvent(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    event_date: date
    cover_url: str | None
    photo_count: int
    browse_public: bool
    consent_version: str
    theme: str


class EnterRequest(BaseModel):
    name: GuestName
    phone: str = Field(max_length=32)
    # Required in the body so that leaving consent out is a deliberate null.
    consent_version: str | None = Field(max_length=40)


class ConsentRequest(BaseModel):
    consent_version: str = Field(max_length=40)


class UnlockRequest(BaseModel):
    code: str = Field(min_length=1, max_length=40)


class GuestSession(BaseModel):
    guest_name: str
    consented: bool
    unlocked: bool
    event_slug: str
    last_search_id: uuid.UUID | None
