"""Claim a job of a wanted kind, run it, repeat. Each kind has its own threads."""

import logging
import threading
import time
from collections.abc import Callable, Mapping, Sequence

from photo_api.core.jobs import JobKind
from photo_api.core.log_context import LogContext, log_context
from photo_api.logs import describe_error
from photo_api.worker.models import ClaimedJob
from photo_api.worker.repository import JobRepository
from photo_api.worker.timing import LEASE

_log = logging.getLogger(__name__)

_IDLE_SECONDS = 1.0
_ERROR_PAUSE_SECONDS = 5.0
_CLEANUP_SECONDS = 60.0

Handler = Callable[[ClaimedJob], None]


class Worker:
    def __init__(
        self,
        jobs: JobRepository,
        handlers: Mapping[JobKind, Handler],
        *,
        clean_up: Callable[[], object],
        zip_concurrency: int,
    ) -> None:
        self._jobs = jobs
        self._handlers = handlers
        self._clean_up = clean_up
        self._zip_concurrency = zip_concurrency

    def run_once(self, kinds: Sequence[JobKind] = tuple(JobKind)) -> bool:
        """Runs one job of these kinds if there is one."""
        job = self._jobs.claim(LEASE, kinds)
        if job is None:
            return False
        with log_context(LogContext(job_id=str(job.id))):
            started = time.perf_counter()
            self._handlers[JobKind(job.kind)](job)
            _log.info(
                "job handled",
                extra={
                    "kind": job.kind,
                    "attempt": job.attempts,
                    "duration_ms": round((time.perf_counter() - started) * 1000),
                },
            )
        return True

    def lanes(self, kinds: Sequence[JobKind]) -> list[JobKind]:
        """One thread per entry. Photos go one at a time; ZIPs, which mostly wait on the network,
        run several at once and never queue behind face detection."""
        found: list[JobKind] = []
        for kind in dict.fromkeys(kinds):
            found += [kind] * (self._zip_concurrency if kind is JobKind.BUILD_ZIP else 1)
        return found

    def run_forever(self, stop: threading.Event, kinds: Sequence[JobKind] = tuple(JobKind)) -> None:
        """Until `stop` is set. Jobs in hand are always finished first."""
        threads = [
            threading.Thread(target=self._run_lane, args=(stop, kind), name=f"{kind}-{number}")
            for number, kind in enumerate(self.lanes(kinds))
        ]
        for thread in threads:
            thread.start()
        while not stop.is_set():
            if JobKind.BUILD_ZIP in kinds:
                self._guarded(self._clean_up, stop)
            stop.wait(_CLEANUP_SECONDS)
        for thread in threads:
            thread.join()

    def _run_lane(self, stop: threading.Event, kind: JobKind) -> None:
        while not stop.is_set():
            if not self._guarded(lambda: self.run_once((kind,)), stop):
                stop.wait(_IDLE_SECONDS)

    def _guarded(self, work: Callable[[], object], stop: threading.Event) -> object:
        try:
            return work()
        except Exception as error:
            # Usually the database is unreachable. The lease brings back any claimed job.
            _log.error("worker: %s", describe_error(error))
            stop.wait(_ERROR_PAUSE_SECONDS)
            return True
