from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from photo_api.core.clock import Clock
from photo_api.core.errors import RateLimitedError
from photo_api.core.ids import digest


class RateLimitStore(Protocol):
    def hit(self, key: str, *, now: datetime, window: timedelta) -> int:
        """Counts one attempt, atomically and committed at once, and returns the window's total."""
        ...

    def undo(self, key: str) -> None: ...


@dataclass(frozen=True)
class RateLimit:
    scope: str
    limit: int
    window: timedelta


class RateLimiter:
    def __init__(self, store: RateLimitStore, clock: Clock) -> None:
        self._store = store
        self._clock = clock

    def take(self, rule: RateLimit, subject: str) -> None:
        """Raises once the subject has used up the rule's attempts. Call outside any transaction."""
        count = self._store.hit(self._key(rule, subject), now=self._clock.now(), window=rule.window)
        if count > rule.limit:
            raise RateLimitedError

    def give_back(self, rule: RateLimit, subject: str) -> None:
        """For limits that count failures only: call after a success."""
        self._store.undo(self._key(rule, subject))

    def _key(self, rule: RateLimit, subject: str) -> str:
        return f"{rule.scope}:{digest(subject)}"
