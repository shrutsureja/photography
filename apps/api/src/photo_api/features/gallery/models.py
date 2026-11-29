import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class PhotoRow:
    id: uuid.UUID
    width: int
    height: int
    taken_at: datetime | None
    # Taken time, or upload time when the camera gave none.
    sort_time: datetime


@dataclass(frozen=True)
class MatchRow:
    id: uuid.UUID
    width: int
    height: int
    taken_at: datetime | None
    distance: float


@dataclass(frozen=True)
class PhotoView:
    id: uuid.UUID
    width: int
    height: int
    thumb_url: str
    preview_url: str
    taken_at: datetime | None


@dataclass(frozen=True)
class MatchView(PhotoView):
    distance: float


@dataclass(frozen=True)
class DownloadCandidate:
    id: uuid.UUID
    filename: str
    content_type: str
    bytes_original: int
    own: bool


@dataclass(frozen=True)
class Download:
    url: str
    filename: str
    expires_at: datetime


@dataclass(frozen=True)
class ZipFile:
    """What a ZIP needs to know about a photo."""

    id: uuid.UUID
    filename: str
    bytes_original: int
    crc_original: int
    bytes_preview: int
    crc_preview: int
    taken_at: datetime | None
