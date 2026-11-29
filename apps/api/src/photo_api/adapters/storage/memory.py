"""In-memory storage for tests. Signed URLs are readable stand-ins that no server answers."""

import threading
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import quote, urlencode

from photo_api.core.ports import ObjectInfo, ObjectNotFoundError, PresignedUpload


@dataclass(frozen=True)
class StoredObject:
    data: bytes
    content_type: str
    cache_control: str | None


class MemoryStorage:
    def __init__(self, bucket: str = "memory") -> None:
        self.bucket = bucket
        self.objects: dict[str, StoredObject] = {}
        # Unfinished multipart uploads: id -> key, content type and the parts so far.
        self.uploads: dict[str, tuple[str, str, dict[int, bytes]]] = {}
        self._lock = threading.Lock()

    def presign_put(self, key: str, *, content_type: str, expires_in: timedelta) -> PresignedUpload:
        query = urlencode({"method": "PUT", "expires": int(expires_in.total_seconds())})
        return PresignedUpload(url=self._url(key, query), headers={"Content-Type": content_type})

    def presign_get(
        self,
        key: str,
        *,
        expires_in: timedelta,
        signed_at: datetime | None = None,
        download_name: str | None = None,
    ) -> str:
        values: dict[str, str | int] = {"method": "GET", "expires": int(expires_in.total_seconds())}
        if signed_at is not None:
            values["signed_at"] = int(signed_at.timestamp())
        if download_name is not None:
            values["download"] = download_name
        return self._url(key, urlencode(values))

    def head(self, key: str) -> ObjectInfo | None:
        stored = self.objects.get(key)
        return None if stored is None else ObjectInfo(len(stored.data), stored.content_type)

    def get(self, key: str) -> bytes:
        stored = self.objects.get(key)
        if stored is None:
            raise ObjectNotFoundError("get")
        return stored.data

    def put(self, key: str, data: bytes, *, content_type: str, cache_control: str | None = None) -> None:
        with self._lock:
            self.objects[key] = StoredObject(data, content_type, cache_control)

    def delete(self, key: str) -> None:
        with self._lock:
            self.objects.pop(key, None)

    def list_keys(self, prefix: str, *, limit: int) -> list[str]:
        with self._lock:
            return sorted(key for key in self.objects if key.startswith(prefix))[:limit]

    def stream(self, key: str, *, chunk_size: int) -> Iterator[bytes]:
        data = self.get(key)
        for start in range(0, len(data), chunk_size):
            yield data[start : start + chunk_size]

    def create_multipart(self, key: str, *, content_type: str) -> str:
        upload_id = uuid.uuid4().hex
        with self._lock:
            self.uploads[upload_id] = (key, content_type, {})
        return upload_id

    def upload_part(self, key: str, upload_id: str, number: int, data: bytes) -> str:
        with self._lock:
            if upload_id not in self.uploads or self.uploads[upload_id][0] != key:
                raise ObjectNotFoundError("upload_part")
            self.uploads[upload_id][2][number] = data
        return f"tag-{number}"

    def complete_multipart(self, key: str, upload_id: str, tags: list[str]) -> None:
        with self._lock:
            if upload_id not in self.uploads or self.uploads[upload_id][0] != key:
                raise ObjectNotFoundError("complete_multipart")
            _, content_type, parts = self.uploads.pop(upload_id)
            data = b"".join(parts[number] for number in range(1, len(tags) + 1))
            self.objects[key] = StoredObject(data, content_type, None)

    def abort_multipart(self, key: str, upload_id: str) -> None:
        with self._lock:
            if upload_id in self.uploads and self.uploads[upload_id][0] == key:
                del self.uploads[upload_id]

    def _url(self, key: str, query: str) -> str:
        return f"memory://{self.bucket}/{quote(key)}?{query}"
