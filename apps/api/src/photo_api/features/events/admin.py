"""The operator's view of events: listing and deleting guests' personal data."""

from photo_api.core.clock import Clock
from photo_api.core.errors import NotFoundError
from photo_api.core.ports import Transactor
from photo_api.features.events.admin_repository import EventAdminRepository
from photo_api.features.events.models import EventOverview, PurgeResult


class EventAdminService:
    def __init__(self, repository: EventAdminRepository, transactor: Transactor, clock: Clock) -> None:
        self._repository = repository
        self._transactor = transactor
        self._clock = clock

    def list_all(self) -> list[EventOverview]:
        return self._repository.list_all()

    def require(self, slug: str) -> None:
        if not self._repository.slug_exists(slug):
            raise NotFoundError("No event has that slug.")

    def purge(self, slug: str) -> PurgeResult:
        """Deletes faces, matches and guests, and takes the event offline. Photos stay."""
        with self._transactor.transaction():
            event_id = self._repository.close_for_purge(slug, self._clock.now())
            if event_id is None:
                raise NotFoundError("No event has that slug.")
            return self._repository.delete_personal_data(event_id)
