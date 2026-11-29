import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

MAX_PHOTO_IDS = 500
MAX_ORIGINAL_BYTES = 5 * 1024**3
# Each ZIP file handed to a guest. Phones cope with this, and a failed download loses less.
ZIP_FILE_LIMIT = 500 * 1024**2
LIFETIME = timedelta(hours=48)
URL_LIFETIME = timedelta(minutes=15)


class Quality(StrEnum):
    PHONE = "phone"
    ORIGINAL = "original"


class DownloadStatus(StrEnum):
    QUEUED = "queued"
    BUILDING = "building"
    READY = "ready"
    FAILED = "failed"
    EXPIRED = "expired"


ACTIVE = frozenset({DownloadStatus.QUEUED, DownloadStatus.BUILDING})
LIVE = ACTIVE | {DownloadStatus.READY}


@dataclass(frozen=True)
class Part:
    """One ZIP file in the bucket, recorded before it is written so it can always be deleted."""

    key: str
    upload_id: str
    bytes: int
    photo_count: int


@dataclass(frozen=True)
class DownloadRecord:
    id: uuid.UUID
    event_id: uuid.UUID
    session_id: uuid.UUID | None
    quality: str
    photo_ids: list[uuid.UUID]
    status: str
    bytes: int
    built_bytes: int
    parts: list[Part]
    expires_at: datetime | None


@dataclass(frozen=True)
class PartLink:
    part: int
    bytes: int
    photo_count: int
    url: str


@dataclass(frozen=True)
class DownloadView:
    id: uuid.UUID
    status: DownloadStatus
    quality: Quality
    queue_position: int | None
    percent: int | None
    photo_count: int
    bytes: int
    parts: list[PartLink]
