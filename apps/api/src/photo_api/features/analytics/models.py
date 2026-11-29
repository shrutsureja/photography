import uuid
from dataclasses import dataclass
from enum import StrEnum


class EventName(StrEnum):
    # Reported by the browser.
    LINK_OPENED = "link_opened"
    SELFIE_OPENED = "selfie_opened"
    PHOTO_VIEWED = "photo_viewed"
    # Recorded by the service that causes them.
    GUEST_ENTERED = "guest_entered"
    CONSENT_GIVEN = "consent_given"
    SELFIE_REJECTED = "selfie_rejected"
    SEARCH_COMPLETED = "search_completed"
    DOWNLOAD_REQUESTED = "download_requested"
    ZIP_REQUESTED = "zip_requested"
    ZIP_READY = "zip_ready"
    MATCH_REJECTED = "match_rejected"
    UNLOCK_SUCCEEDED = "unlock_succeeded"
    UNLOCK_FAILED = "unlock_failed"


BROWSER_EVENTS = frozenset({EventName.LINK_OPENED, EventName.SELFIE_OPENED, EventName.PHOTO_VIEWED})

# Property values are counts, flags and short fixed words: never names, numbers of phones or vectors.
Properties = dict[str, str | int | float | bool | None]


@dataclass(frozen=True)
class Actor:
    """Who did it, as far as statistics care: a random visitor id and the session, if any."""

    visitor_id: uuid.UUID | None
    session_id: uuid.UUID | None


@dataclass(frozen=True)
class Ratio:
    numerator: float
    denominator: int


@dataclass(frozen=True)
class Percentiles:
    p50: float | None
    p95: float | None


@dataclass(frozen=True)
class Funnel:
    opened: int
    entered: int
    consented: int
    searched: int
    matched: int
    downloaded: int


@dataclass(frozen=True)
class Rejections:
    no_face: int
    multiple_faces: int
    face_too_small: int
    unreadable: int
    consent_required: int


@dataclass(frozen=True)
class Matching:
    searches: int
    zero_match: Ratio
    rejected: Ratio
    rejections: Rejections
    not_me: Ratio
    missing_photos_reports: int
    search_ms: Percentiles
    embed_ms: Percentiles
    query_ms: Percentiles


@dataclass(frozen=True)
class PhotoCount:
    status: str
    visibility: str
    count: int


@dataclass(frozen=True)
class Library:
    photos: list[PhotoCount]
    faces: int
    faces_per_photo: Ratio


@dataclass(frozen=True)
class Cost:
    bytes_original: int
    bytes_preview: int
    bytes_thumb: int
    bytes_per_photo: Ratio
    faces_table_bytes_per_row: Ratio
    cpu_seconds_per_photo: Ratio
    upload_to_searchable_seconds: Percentiles
    downloads: int
    download_bytes: int
    zip_requests: int
    zips_ready: int
    zip_bytes: int


@dataclass(frozen=True)
class Stats:
    funnel: Funnel
    matching: Matching
    library: Library
    cost: Cost
