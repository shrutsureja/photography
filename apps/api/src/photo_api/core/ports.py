"""The seams that exist because what is behind them will be swapped, plus the transaction boundary."""

from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol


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
