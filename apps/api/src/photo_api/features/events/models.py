import uuid
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from photo_api.settings import EventTheme


class EventStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"


class Visibility(StrEnum):
    PUBLIC = "public"
    PRIVATE = "private"


@dataclass(frozen=True)
class EventRecord:
    id: uuid.UUID
    owner_id: uuid.UUID
    name: str
    event_date: date
    slug: str
    status: str
    browse_public: bool
    max_distance: float
    theme: str
    has_unlock_code: bool
    cover_photo_id: uuid.UUID | None
    photo_count: int
    created_at: datetime


@dataclass(frozen=True)
class EventChanges:
    """None means leave as it is."""

    name: str | None = None
    event_date: date | None = None
    status: EventStatus | None = None
    browse_public: bool | None = None
    max_distance: float | None = None
    theme: EventTheme | None = None


@dataclass(frozen=True)
class PublishedEvent:
    """What guest features need. Only published events are ever loaded into this."""

    id: uuid.UUID
    name: str
    event_date: date
    slug: str
    browse_public: bool
    unlock_code_hash: str | None
    unlock_version: int
    max_distance: float
    theme: str


@dataclass(frozen=True)
class FolderRecord:
    id: uuid.UUID
    event_id: uuid.UUID
    owner_id: uuid.UUID
    name: str
    visibility: str
    position: int
    photo_count: int


@dataclass(frozen=True)
class EventOverview:
    """One line of `photo event list`."""

    id: uuid.UUID
    name: str
    event_date: date
    slug: str
    status: str
    owner_email: str
    photo_count: int
    face_count: int
    delete_after: date | None


@dataclass(frozen=True)
class PurgeResult:
    faces: int
    guests: int
    matches: int
