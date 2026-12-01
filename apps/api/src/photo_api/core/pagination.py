"""Opaque keyset cursors. A page is fetched with one extra row to know whether another follows."""

import base64
import binascii
import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from photo_api.core.errors import InvalidInputError

DEFAULT_LIMIT = 100
MAX_LIMIT = 200


@dataclass(frozen=True)
class PageRequest:
    cursor: str | None = None
    limit: int = DEFAULT_LIMIT


@dataclass(frozen=True)
class Page[T]:
    items: list[T]
    next_cursor: str | None


@dataclass(frozen=True)
class CountedPage[T]:
    """A page that also says how many items the whole listing holds."""

    items: list[T]
    next_cursor: str | None
    total: int


def paginate[T](rows: list[T], limit: int, key: Callable[[T], tuple[str, str]]) -> Page[T]:
    """`rows` holds up to limit + 1 results in order; `key` gives a row's sort position."""
    if len(rows) <= limit:
        return Page(rows, None)
    items = rows[:limit]
    return Page(items, _encode(key(items[-1])))


def _encode(parts: tuple[str, str]) -> str:
    return base64.urlsafe_b64encode(json.dumps(parts).encode()).decode().rstrip("=")


def _decode[F](cursor: str, first: Callable[[str], F]) -> tuple[F, uuid.UUID]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        head, tail = json.loads(base64.urlsafe_b64decode(padded.encode()))
        return first(head), uuid.UUID(tail)
    except (binascii.Error, ValueError, TypeError, AttributeError) as error:
        raise InvalidInputError("That cursor is not valid.", code="invalid_cursor") from error


def time_cursor(cursor: str | None) -> tuple[datetime, uuid.UUID] | None:
    return None if cursor is None else _decode(cursor, datetime.fromisoformat)


def number_cursor(cursor: str | None) -> tuple[float, uuid.UUID] | None:
    return None if cursor is None else _decode(cursor, float)
