import uuid
from dataclasses import dataclass
from enum import StrEnum


class Rejection(StrEnum):
    NO_FACE = "no_face"
    MULTIPLE_FACES = "multiple_faces"
    FACE_TOO_SMALL = "face_too_small"
    UNREADABLE = "unreadable"
    CONSENT_REQUIRED = "consent_required"


COMPLETED = "completed"


class Verdict(StrEnum):
    NOT_ME = "not_me"
    MISSING_PHOTOS = "missing_photos"


@dataclass(frozen=True)
class Candidate:
    photo_id: uuid.UUID
    distance: float


@dataclass(frozen=True)
class SearchRecord:
    id: uuid.UUID
    event_id: uuid.UUID
    session_id: uuid.UUID
    guest_id: uuid.UUID
    status: str
    match_count: int
    best_distance: float | None
    embed_ms: int | None
    query_ms: int | None


@dataclass(frozen=True)
class SearchOutcome:
    search_id: uuid.UUID
    match_count: int
