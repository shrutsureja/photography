from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel

from photo_api.core.pagination import DEFAULT_LIMIT, MAX_LIMIT, PageRequest


def _page_request(
    cursor: Annotated[str | None, Query(max_length=300)] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
) -> PageRequest:
    return PageRequest(cursor=cursor, limit=limit)


PageDep = Annotated[PageRequest, Depends(_page_request)]


class PageOf[T](BaseModel):
    items: list[T]
    next_cursor: str | None


class CountedPageOf[T](PageOf[T]):
    total: int
