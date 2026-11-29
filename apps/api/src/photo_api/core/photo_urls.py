"""Signed thumbnail and preview URLs."""

import uuid
from dataclasses import dataclass
from datetime import timedelta

from photo_api.core.clock import Clock
from photo_api.core.object_keys import Variant, object_key
from photo_api.core.ports import Storage

IMAGE_URL_LIFETIME = timedelta(hours=6)
# URLs are signed as of the start of the current window, so they repeat and the browser can cache.
_SIGNING_WINDOW_SECONDS = 3600


@dataclass(frozen=True)
class ImageUrls:
    thumb_url: str
    preview_url: str


class PhotoUrls:
    def __init__(self, storage: Storage, clock: Clock) -> None:
        self._storage = storage
        self._clock = clock

    def for_photo(self, event_id: uuid.UUID, photo_id: uuid.UUID) -> ImageUrls:
        now = self._clock.now()
        signed_at = now.fromtimestamp(
            int(now.timestamp()) // _SIGNING_WINDOW_SECONDS * _SIGNING_WINDOW_SECONDS, tz=now.tzinfo
        )
        thumb, preview = (
            self._storage.presign_get(
                object_key(event_id, photo_id, variant), expires_in=IMAGE_URL_LIFETIME, signed_at=signed_at
            )
            for variant in (Variant.THUMB, Variant.PREVIEW)
        )
        return ImageUrls(thumb_url=thumb, preview_url=preview)
