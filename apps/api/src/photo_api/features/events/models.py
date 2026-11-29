import uuid
from dataclasses import dataclass
from datetime import date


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
