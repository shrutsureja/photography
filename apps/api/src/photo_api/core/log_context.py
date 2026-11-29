"""Which request, job and event the current work belongs to, for log lines and error bodies."""

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass


@dataclass
class LogContext:
    """Mutable on purpose: threads get a copy of the context that still points at this object."""

    request_id: str | None = None
    job_id: str | None = None
    event_id: str | None = None


_current: ContextVar[LogContext | None] = ContextVar("photo_log_context", default=None)


@contextmanager
def log_context(context: LogContext) -> Generator[LogContext]:
    token = _current.set(context)
    try:
        yield context
    finally:
        _current.reset(token)


def current_log_context() -> LogContext | None:
    return _current.get()


def note_event(event_id: uuid.UUID) -> None:
    context = _current.get()
    if context is not None:
        context.event_id = str(event_id)
