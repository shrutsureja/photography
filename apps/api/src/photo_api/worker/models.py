import uuid
from dataclasses import dataclass


@dataclass(frozen=True)
class ClaimedJob:
    id: uuid.UUID
    photo_id: uuid.UUID
    # Which claim this is. Only the holder of the latest claim may record an outcome.
    attempts: int
