from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from photo_api.features.events.models import Visibility
from photo_api.features.photos.models import PhotoStatus


class _Closed(BaseModel):
    # No extra properties, so nothing personal can be slipped into the statistics.
    model_config = ConfigDict(extra="forbid")


class LinkOpenedProperties(_Closed):
    in_app: StrictBool


class SelfieOpenedProperties(_Closed):
    source: Literal["camera", "file"]


class PhotoViewedProperties(_Closed):
    scope: Literal["own", "all"]


class LinkOpened(_Closed):
    name: Literal["link_opened"]
    properties: LinkOpenedProperties


class SelfieOpened(_Closed):
    name: Literal["selfie_opened"]
    properties: SelfieOpenedProperties


class PhotoViewed(_Closed):
    name: Literal["photo_viewed"]
    properties: PhotoViewedProperties


TrackRequest = Annotated[LinkOpened | SelfieOpened | PhotoViewed, Field(discriminator="name")]


class _FromRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Ratio(_FromRecord):
    numerator: float
    denominator: int


class Percentiles(_FromRecord):
    p50: float | None
    p95: float | None


class Funnel(_FromRecord):
    opened: int
    entered: int
    consented: int
    searched: int
    matched: int
    downloaded: int


class Rejections(_FromRecord):
    no_face: int
    multiple_faces: int
    face_too_small: int
    unreadable: int
    consent_required: int


class Matching(_FromRecord):
    searches: int
    zero_match: Ratio
    rejected: Ratio
    rejections: Rejections
    not_me: Ratio
    missing_photos_reports: int
    search_ms: Percentiles
    embed_ms: Percentiles
    query_ms: Percentiles


class PhotoCount(_FromRecord):
    status: PhotoStatus
    visibility: Visibility
    count: int


class Library(_FromRecord):
    photos: list[PhotoCount]
    faces: int
    faces_per_photo: Ratio


class Cost(_FromRecord):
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


class Stats(_FromRecord):
    funnel: Funnel
    matching: Matching
    library: Library
    cost: Cost
