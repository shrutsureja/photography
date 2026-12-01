import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from photo_api.features.photos.models import (
    MAX_BATCH,
    MAX_UPLOAD_BYTES,
    ContentType,
    PhotoStatus,
    UploadAction,
)

# Control characters, including NUL which Postgres refuses, never belong in a file name.
Filename = Annotated[str, StringConstraints(min_length=1, max_length=255, pattern=r"^[^\x00-\x1f\x7f]+$")]


class UploadFile(BaseModel):
    filename: Filename
    bytes: int = Field(ge=1, le=MAX_UPLOAD_BYTES)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    content_type: ContentType


class UploadRequestBody(BaseModel):
    files: list[UploadFile] = Field(min_length=1, max_length=MAX_BATCH)


class UploadTicket(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    photo_id: uuid.UUID
    action: UploadAction
    put_url: str | None
    headers: dict[str, str]


class CompleteRequest(BaseModel):
    photo_ids: list[uuid.UUID] = Field(min_length=1, max_length=MAX_BATCH)


class MoveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    photo_ids: list[uuid.UUID] = Field(min_length=1, max_length=MAX_BATCH)
    folder_id: uuid.UUID
    confirm_public: bool = False


class MoveResult(BaseModel):
    moved: int


class CompletedUpload(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    photo_id: uuid.UUID
    status: PhotoStatus


class StudioPhoto(BaseModel):
    id: uuid.UUID
    width: int | None
    height: int | None
    thumb_url: str | None
    preview_url: str | None
    taken_at: datetime | None
    filename: str
    folder_id: uuid.UUID
    status: PhotoStatus
    face_count: int | None
    bytes_original: int
    error: str | None


class StatusCounts(BaseModel):
    pending_upload: int
    uploaded: int
    processing: int
    ready: int
    failed: int


class Progress(BaseModel):
    counts: StatusCounts
    pending_jobs: int
    oldest_pending_seconds: int | None
