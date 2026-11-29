import uuid
from typing import Protocol


class JobQueue(Protocol):
    def enqueue_processing(self, photo_id: uuid.UUID) -> None:
        """Queues the photo unless it already has a waiting or running job."""
        ...
