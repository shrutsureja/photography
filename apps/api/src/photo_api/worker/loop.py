"""Claim a job, run it, repeat."""

import logging
import threading
import time
from datetime import timedelta

from photo_api.core.jobs import JobKind
from photo_api.core.log_context import LogContext, log_context
from photo_api.logs import describe_error
from photo_api.worker.process_photo import PhotoProcessor
from photo_api.worker.repository import JobRepository

_log = logging.getLogger(__name__)

# A crashed worker's job becomes claimable again after this long.
LEASE = timedelta(minutes=5)
_IDLE_SECONDS = 1.0
_ERROR_PAUSE_SECONDS = 5.0


class Worker:
    def __init__(self, jobs: JobRepository, processor: PhotoProcessor) -> None:
        self._jobs = jobs
        self._processor = processor

    def run_once(self) -> bool:
        """Runs one job if there is one."""
        job = self._jobs.claim(LEASE)
        if job is None:
            return False
        with log_context(LogContext(job_id=str(job.id))):
            started = time.perf_counter()
            self._processor.run(job)
            _log.info(
                "job handled",
                extra={
                    "kind": JobKind.PROCESS_PHOTO,
                    "attempt": job.attempts,
                    "duration_ms": round((time.perf_counter() - started) * 1000),
                },
            )
        return True

    def run_forever(self, stop: threading.Event) -> None:
        """Until `stop` is set. The job in hand is always finished first."""
        while not stop.is_set():
            try:
                worked = self.run_once()
            except Exception as error:
                # Usually the database is unreachable. The lease brings back any claimed job.
                _log.error("worker loop: %s", describe_error(error))
                stop.wait(_ERROR_PAUSE_SECONDS)
                continue
            if not worked:
                stop.wait(_IDLE_SECONDS)
