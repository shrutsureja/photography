"""Storage backed by files, so a memory measurement sees only what the code under test holds."""

import shutil
import threading
import uuid
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta
from pathlib import Path

from photo_api.core.ports import ObjectInfo, ObjectNotFoundError, PresignedUpload


class DiskStorage:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.part_sizes: dict[str, list[int]] = {}
        # Called with each finished multipart file; it may delete it to save disk.
        self.on_complete: Callable[[str, Path], None] | None = None
        self._lock = threading.Lock()

    def path(self, key: str) -> Path:
        return self.root / key.replace("/", "_")

    def presign_put(self, key: str, *, content_type: str, expires_in: timedelta) -> PresignedUpload:
        return PresignedUpload(f"disk://bucket/{key}", {"Content-Type": content_type})

    def presign_get(
        self,
        key: str,
        *,
        expires_in: timedelta,
        signed_at: datetime | None = None,
        download_name: str | None = None,
    ) -> str:
        return f"disk://bucket/{key}"

    def head(self, key: str) -> ObjectInfo | None:
        path = self.path(key)
        return ObjectInfo(path.stat().st_size, None) if path.exists() else None

    def get(self, key: str) -> bytes:
        if not self.path(key).exists():
            raise ObjectNotFoundError("get")
        return self.path(key).read_bytes()

    def put(self, key: str, data: bytes, *, content_type: str, cache_control: str | None = None) -> None:
        self.path(key).write_bytes(data)

    def delete(self, key: str) -> None:
        self.path(key).unlink(missing_ok=True)

    def list_keys(self, prefix: str, *, limit: int) -> list[str]:
        return []

    def stream(self, key: str, *, chunk_size: int) -> Iterator[bytes]:
        if not self.path(key).exists():
            raise ObjectNotFoundError("stream")
        with self.path(key).open("rb") as handle:
            while chunk := handle.read(chunk_size):
                yield chunk

    def create_multipart(self, key: str, *, content_type: str) -> str:
        upload_id = uuid.uuid4().hex
        (self.root / upload_id).mkdir()
        with self._lock:
            self.part_sizes[upload_id] = []
        return upload_id

    def upload_part(self, key: str, upload_id: str, number: int, data: bytes) -> str:
        (self.root / upload_id / f"{number:05}").write_bytes(data)
        self.part_sizes[upload_id].append(len(data))
        return str(number)

    def complete_multipart(self, key: str, upload_id: str, tags: list[str]) -> None:
        with self.path(key).open("wb") as target:
            for number in range(1, len(tags) + 1):
                with (self.root / upload_id / f"{number:05}").open("rb") as source:
                    shutil.copyfileobj(source, target, length=256 * 1024)
        shutil.rmtree(self.root / upload_id)
        if self.on_complete is not None:
            self.on_complete(key, self.path(key))

    def abort_multipart(self, key: str, upload_id: str) -> None:
        shutil.rmtree(self.root / upload_id, ignore_errors=True)
