import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from photo_api.features.events.models import EventStatus, Visibility
from photo_api.settings import EventTheme

EventTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
FolderName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class Event(BaseModel):
    id: uuid.UUID
    name: str
    event_date: date
    slug: str
    share_url: str
    status: EventStatus
    browse_public: bool
    max_distance: float
    theme: str
    has_unlock_code: bool
    cover_photo_id: uuid.UUID | None
    photo_count: int
    created_at: datetime


class EventCreate(BaseModel):
    name: EventTitle
    event_date: date


class EventUpdate(BaseModel):
    """Leave a field out to keep it."""

    model_config = ConfigDict(extra="forbid")

    name: EventTitle | None = None
    event_date: date | None = None
    status: EventStatus | None = None
    browse_public: bool | None = None
    max_distance: float | None = Field(default=None, ge=0.2, le=0.8)
    theme: EventTheme | None = None


class CoverChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    photo_id: uuid.UUID | None


class UnlockCode(BaseModel):
    code: str


class Folder(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_id: uuid.UUID
    name: str
    visibility: Visibility
    photo_count: int


class FolderCreate(BaseModel):
    name: FolderName
    visibility: Visibility = Visibility.PRIVATE


class FolderUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: FolderName | None = None
    visibility: Visibility | None = None
