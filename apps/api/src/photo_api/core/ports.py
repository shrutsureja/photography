"""The seams that exist because what is behind them will be swapped, plus the transaction boundary."""

from collections.abc import Iterator
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from PIL import Image


class Transactor(Protocol):
    def transaction(self) -> AbstractContextManager[None]:
        """Everything repositories do inside the block commits or rolls back together."""
        ...


@dataclass(frozen=True)
class ObjectInfo:
    size: int
    content_type: str | None


@dataclass(frozen=True)
class PresignedUpload:
    url: str
    # The client must send exactly these headers with the PUT.
    headers: dict[str, str]


class ObjectNotFoundError(Exception):
    pass


class StorageError(Exception):
    """The bucket refused or could not be reached. The message never contains a signed URL."""


class Storage(Protocol):
    """The S3 subset that AWS S3, Cloudflare R2 and the local server share."""

    def presign_put(self, key: str, *, content_type: str, expires_in: timedelta) -> PresignedUpload: ...

    def presign_get(
        self,
        key: str,
        *,
        expires_in: timedelta,
        signed_at: datetime | None = None,
        download_name: str | None = None,
    ) -> str:
        """The same arguments with the same `signed_at` give the same URL, so browsers can cache it."""
        ...

    def head(self, key: str) -> ObjectInfo | None: ...

    def get(self, key: str) -> bytes: ...

    def put(self, key: str, data: bytes, *, content_type: str, cache_control: str | None = None) -> None: ...

    def delete(self, key: str) -> None:
        """Succeeds when the object is already gone."""
        ...

    def list_keys(self, prefix: str, *, limit: int) -> list[str]: ...

    def stream(self, key: str, *, chunk_size: int) -> Iterator[bytes]:
        """The object's bytes in pieces, so a large one never sits whole in memory."""
        ...

    def create_multipart(self, key: str, *, content_type: str) -> str:
        """Starts an upload sent in parts and returns its id."""
        ...

    def upload_part(self, key: str, upload_id: str, number: int, data: bytes) -> str:
        """Parts count from 1. All but the last must be the same size, 5 MB or more. Returns a tag."""
        ...

    def complete_multipart(self, key: str, upload_id: str, tags: list[str]) -> None: ...

    def abort_multipart(self, key: str, upload_id: str) -> None:
        """Succeeds when the upload is already finished or gone."""
        ...


EMBEDDING_SIZE = 512


@dataclass(frozen=True)
class Face:
    # x1, y1, x2, y2 in pixels of the image that was given to the engine.
    bbox: tuple[float, float, float, float]
    score: float
    # L2-normalised, EMBEDDING_SIZE long. Biometric data: never log or return it.
    embedding: tuple[float, ...]


class FaceEngine(Protocol):
    @property
    def model_name(self) -> str:
        """Stored with each face; a search only compares faces of the same model."""
        ...

    def load(self) -> None:
        """Loads the model now instead of on first use. Safe to call again."""
        ...

    def detect_and_embed(self, image: Image.Image) -> list[Face]:
        """Faces in an upright RGB image. Raises on engine failure; no faces is an empty list."""
        ...
