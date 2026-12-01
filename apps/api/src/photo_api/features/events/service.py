"""Events, folders, sharing and unlock codes."""

import re
import unicodedata
import uuid
from datetime import date

from photo_api.core.errors import ConflictError, NotFoundError
from photo_api.core.ids import new_id, random_slug_suffix, random_unlock_code
from photo_api.core.log_context import note_event
from photo_api.core.pagination import Page, PageRequest, number_cursor, paginate, time_cursor
from photo_api.core.ports import Transactor
from photo_api.core.security import SecretHasher
from photo_api.features.events.models import (
    EventChanges,
    EventRecord,
    FolderRecord,
    PublishedEvent,
    Visibility,
)
from photo_api.features.events.repository import EventRepository
from photo_api.features.photos.models import PhotoStatus

_SLUG_PREFIX_LENGTH = 40


def slug_prefix(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    words = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")
    return words[:_SLUG_PREFIX_LENGTH].strip("-") or "event"


class EventsService:
    def __init__(
        self,
        repository: EventRepository,
        transactor: Transactor,
        hasher: SecretHasher,
        public_base_url: str,
    ) -> None:
        self._repository = repository
        self._transactor = transactor
        self._hasher = hasher
        self._public_base_url = public_base_url

    def share_url(self, slug: str) -> str:
        return f"{self._public_base_url}/e/{slug}"

    def create(self, owner_id: uuid.UUID, name: str, event_date: date) -> EventRecord:
        event_id = new_id()
        slug = f"{slug_prefix(name)}-{random_slug_suffix()}"
        self._repository.add(event_id, owner_id, name, event_date, slug)
        return self.owned(owner_id, event_id)

    def owned(self, owner_id: uuid.UUID, event_id: uuid.UUID) -> EventRecord:
        event = self._repository.find_owned(event_id, owner_id)
        if event is None:
            raise NotFoundError
        note_event(event.id)
        return event

    def list_owned(self, owner_id: uuid.UUID, page: PageRequest) -> Page[EventRecord]:
        rows = self._repository.list_owned(owner_id, time_cursor(page.cursor), page.limit + 1)
        return paginate(rows, page.limit, lambda e: (e.created_at.isoformat(), str(e.id)))

    def update(self, owner_id: uuid.UUID, event_id: uuid.UUID, changes: EventChanges) -> EventRecord:
        if not self._repository.update(event_id, owner_id, changes):
            raise NotFoundError
        return self.owned(owner_id, event_id)

    def rotate_unlock_code(self, owner_id: uuid.UUID, event_id: uuid.UUID) -> str:
        """Returns the new code, which is stored only as a hash. Earlier unlocks stop working."""
        self.owned(owner_id, event_id)
        code = random_unlock_code()
        self._repository.set_unlock_code(event_id, owner_id, self._hasher.hash(code))
        return code

    def published(self, slug: str) -> PublishedEvent:
        event = self._repository.find_published(slug)
        if event is None:
            raise NotFoundError
        note_event(event.id)
        return event

    def public_photo_count(self, event_id: uuid.UUID) -> int:
        return self._repository.count_public_photos(event_id)

    def set_cover(self, owner_id: uuid.UUID, event_id: uuid.UUID, photo_id: uuid.UUID | None) -> EventRecord:
        self.owned(owner_id, event_id)
        if photo_id is not None:
            status = self._repository.photo_status(event_id, photo_id)
            if status is None:
                raise NotFoundError
            if status != PhotoStatus.READY:
                raise ConflictError("Only a processed photo can be the cover.", code="photo_not_ready")
        self._repository.set_cover(event_id, owner_id, photo_id)
        return self.owned(owner_id, event_id)

    def public_cover_photo(self, event_id: uuid.UUID) -> uuid.UUID | None:
        return self._repository.public_cover_photo(event_id)

    def create_folder(
        self, owner_id: uuid.UUID, event_id: uuid.UUID, name: str, visibility: Visibility
    ) -> FolderRecord:
        self.owned(owner_id, event_id)
        folder_id = new_id()
        self._repository.add_folder(folder_id, event_id, name, visibility)
        return self.owned_folder(owner_id, folder_id)

    def owned_folder(self, owner_id: uuid.UUID, folder_id: uuid.UUID) -> FolderRecord:
        folder = self._repository.find_folder(folder_id, owner_id)
        if folder is None:
            raise NotFoundError
        return folder

    def folder_by_name(self, slug: str, name: str) -> FolderRecord:
        """For the operator's CLI, which works across owners."""
        folder = self._repository.find_folder_by_name(slug, name)
        if folder is None:
            raise NotFoundError("No event with that slug has a folder with that name.")
        return folder

    def list_folders(self, owner_id: uuid.UUID, event_id: uuid.UUID, page: PageRequest) -> Page[FolderRecord]:
        self.owned(owner_id, event_id)
        rows = self._repository.list_folders(event_id, number_cursor(page.cursor), page.limit + 1)
        return paginate(rows, page.limit, lambda f: (str(f.position), str(f.id)))

    def update_folder(
        self, owner_id: uuid.UUID, folder_id: uuid.UUID, name: str | None, visibility: Visibility | None
    ) -> FolderRecord:
        self.owned_folder(owner_id, folder_id)
        self._repository.update_folder(folder_id, name, visibility)
        return self.owned_folder(owner_id, folder_id)

    def delete_folder(self, owner_id: uuid.UUID, folder_id: uuid.UUID) -> None:
        with self._transactor.transaction():
            self.owned_folder(owner_id, folder_id)
            if not self._repository.delete_folder_if_empty(folder_id):
                raise ConflictError("Delete or move its photos first.", code="folder_not_empty")
