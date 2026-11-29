"""Recording what happens and summarising it."""

import uuid

from photo_api.features.analytics.models import (
    BROWSER_EVENTS,
    Actor,
    EventName,
    Properties,
    Stats,
)
from photo_api.features.analytics.repository import AnalyticsRepository
from photo_api.features.events.service import EventsService


class AnalyticsService:
    def __init__(self, repository: AnalyticsRepository, events: EventsService) -> None:
        self._repository = repository
        self._events = events

    def record(
        self, event_id: uuid.UUID, name: EventName, actor: Actor, properties: Properties | None = None
    ) -> None:
        """Joins the caller's transaction, so a fact is recorded exactly when it happens."""
        self._repository.add(event_id, name, actor, properties or {})

    def track(self, slug: str, name: EventName, actor: Actor, properties: Properties) -> None:
        """What only the browser can see. The router has already checked the properties."""
        if name not in BROWSER_EVENTS:
            raise ValueError(f"{name} is not a browser event")
        self._repository.add(self._events.published(slug).id, name, actor, properties)

    def stats(self, owner_id: uuid.UUID, event_id: uuid.UUID) -> Stats:
        self._events.owned(owner_id, event_id)
        return Stats(
            funnel=self._repository.funnel(event_id),
            matching=self._repository.matching(event_id),
            library=self._repository.library(event_id),
            cost=self._repository.cost(event_id),
        )
