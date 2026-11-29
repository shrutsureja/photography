import uuid
from enum import StrEnum
from typing import Protocol


class JobKind(StrEnum):
    PROCESS_PHOTO = "process_photo"
    BUILD_ZIP = "build_zip"


class JobQueue(Protocol):
    def enqueue_processing(self, photo_id: uuid.UUID) -> None:
        """Queues the photo unless it already has a waiting or running job."""
        ...
