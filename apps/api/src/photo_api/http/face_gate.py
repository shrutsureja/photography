"""How many selfies may be matched at once, and how many may wait."""

from collections.abc import Generator
from contextlib import contextmanager

import anyio

from photo_api.core.errors import BusyError

# Beyond this the wait is long enough that retrying is better than holding the picture in memory.
MAX_WAITING = 20


class FaceGate:
    """Used only from the event loop, so the counter needs no lock."""

    def __init__(self, concurrency: int, max_waiting: int = MAX_WAITING) -> None:
        self.limiter = anyio.CapacityLimiter(concurrency)
        self._capacity = concurrency + max_waiting
        self._admitted = 0

    @contextmanager
    def admit(self) -> Generator[None]:
        if self._admitted >= self._capacity:
            raise BusyError
        self._admitted += 1
        try:
            yield
        finally:
            self._admitted -= 1
