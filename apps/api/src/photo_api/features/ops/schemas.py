from pydantic import BaseModel, ConfigDict

from photo_api.core.jobs import JobKind
from photo_api.features.analytics.schemas import Percentiles


class _FromRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class QueueDepth(_FromRecord):
    kind: JobKind
    queued: int
    running: int


class OpsStatus(_FromRecord):
    queues: list[QueueDepth]
    oldest_job_age_seconds: int | None
    failures_last_hour: int
    memory_bytes: int | None
    disk_free_bytes: int
    search_ms: Percentiles
