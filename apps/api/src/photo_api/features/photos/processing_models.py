import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class ProcessingTarget:
    id: uuid.UUID
    event_id: uuid.UUID
    status: str
    sha256: str
    bytes_original: int
    face_model: str | None


@dataclass(frozen=True)
class FaceRow:
    id: uuid.UUID
    # Fractions of the upright image's width and height.
    bbox: tuple[float, float, float, float]
    score: float
    # Biometric data: only ever written to the faces table.
    embedding: tuple[float, ...]


@dataclass(frozen=True)
class ProcessedPhoto:
    width: int
    height: int
    taken_at: datetime | None
    bytes_preview: int
    bytes_thumb: int
    crc_original: int
    crc_preview: int
    faces: tuple[FaceRow, ...]
    face_model: str
    # Seconds for decode, variants and faces, plus CPU seconds over all threads.
    timings: dict[str, float]
