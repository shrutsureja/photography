"""Where each object lives. Keys hold random ids only; file names stay in the database."""

import uuid
from enum import StrEnum


class Variant(StrEnum):
    ORIGINAL = "original"
    PREVIEW = "preview"
    THUMB = "thumb"


def object_key(event_id: uuid.UUID, photo_id: uuid.UUID, variant: Variant) -> str:
    return f"events/{event_id}/{photo_id}/{variant.value}"


def download_part_key(event_id: uuid.UUID, download_id: uuid.UUID, part_id: uuid.UUID) -> str:
    return f"events/{event_id}/downloads/{download_id}/{part_id}"
