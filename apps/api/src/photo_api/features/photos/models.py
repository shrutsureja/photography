import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

MAX_UPLOAD_BYTES = 60 * 1024 * 1024
MAX_BATCH = 100


class PhotoStatus(StrEnum):
    PENDING_UPLOAD = "pending_upload"
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class ContentType(StrEnum):
    JPEG = "image/jpeg"
    PNG = "image/png"
    WEBP = "image/webp"


class FailureReason(StrEnum):
    SIZE_MISMATCH = "size_mismatch"
    ORIGINAL_MISSING = "original_missing"
    CHECKSUM_MISMATCH = "checksum_mismatch"
    UNREADABLE = "unreadable"
    TOO_LARGE = "too_large"
    STORAGE_ERROR = "storage_error"
    FACE_ENGINE_ERROR = "face_engine_error"
    PROCESSING_ERROR = "processing_error"
    INTERRUPTED = "processing_interrupted"


# The bucket does not hold the file that was registered, so only a new upload can help.
NEEDS_UPLOAD = frozenset(
    {FailureReason.SIZE_MISMATCH, FailureReason.ORIGINAL_MISSING, FailureReason.CHECKSUM_MISMATCH}
)


class UploadAction(StrEnum):
    UPLOAD = "upload"
    RESUME = "resume"
    DUPLICATE = "duplicate"


@dataclass(frozen=True)
class UploadRequest:
    filename: str
    bytes: int
    sha256: str
    content_type: ContentType


@dataclass(frozen=True)
class UploadTicket:
    photo_id: uuid.UUID
    action: UploadAction
    put_url: str | None
    headers: dict[str, str]


@dataclass(frozen=True)
class CompletedUpload:
    photo_id: uuid.UUID
    status: PhotoStatus


@dataclass(frozen=True)
class PhotoRecord:
    id: uuid.UUID
    event_id: uuid.UUID
    folder_id: uuid.UUID
    filename: str
    content_type: str
    status: str
    width: int | None
    height: int | None
    taken_at: datetime | None
    bytes_original: int
    face_count: int | None
    error: str | None
    created_at: datetime


@dataclass(frozen=True)
class StudioPhotoView:
    record: PhotoRecord
    thumb_url: str | None
    preview_url: str | None


@dataclass(frozen=True)
class Progress:
    counts: dict[PhotoStatus, int]
    pending_jobs: int
    oldest_pending_seconds: int | None
