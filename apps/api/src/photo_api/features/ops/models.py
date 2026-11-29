from dataclasses import dataclass

from photo_api.core.jobs import JobKind


@dataclass(frozen=True)
class QueueDepth:
    kind: JobKind
    queued: int
    running: int


@dataclass(frozen=True)
class SearchTimes:
    p50: float | None
    p95: float | None


@dataclass(frozen=True)
class QueueStatus:
    queues: list[QueueDepth]
    oldest_job_age_seconds: int | None
    failures_last_hour: int
    search_ms: SearchTimes


@dataclass(frozen=True)
class OpsStatus(QueueStatus):
    memory_bytes: int | None
    disk_free_bytes: int
