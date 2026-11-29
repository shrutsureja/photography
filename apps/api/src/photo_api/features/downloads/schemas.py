import uuid
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from photo_api.features.downloads.models import MAX_PHOTO_IDS, DownloadStatus, Quality


class ZipRequest(BaseModel):
    """Either `scope` with `search_id`, or `photo_ids`."""

    model_config = ConfigDict(extra="forbid")

    quality: Quality = Quality.PHONE
    scope: Literal["matches"] | None = None
    search_id: uuid.UUID | None = None
    photo_ids: list[uuid.UUID] | None = Field(default=None, min_length=1, max_length=MAX_PHOTO_IDS)

    @model_validator(mode="after")
    def _one_way_of_choosing(self) -> Self:
        by_search = self.scope is not None and self.search_id is not None
        partial = (self.scope is None) != (self.search_id is None)
        if partial or by_search == (self.photo_ids is not None):
            raise ValueError("send either scope and search_id, or photo_ids")
        return self


class _FromRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ZipPart(_FromRecord):
    part: int
    bytes: int
    photo_count: int
    url: str


class ZipDownload(_FromRecord):
    id: uuid.UUID
    status: DownloadStatus
    quality: Quality
    queue_position: int | None
    percent: int | None
    photo_count: int
    bytes: int
    parts: list[ZipPart]
