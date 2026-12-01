"""Registering uploads, accepting them, and managing photos."""

import uuid
from datetime import timedelta

from photo_api.core.clock import Clock
from photo_api.core.errors import ConflictError, NotFoundError
from photo_api.core.ids import new_id
from photo_api.core.jobs import JobQueue
from photo_api.core.object_keys import Variant, object_key
from photo_api.core.pagination import Page, PageRequest, paginate, time_cursor
from photo_api.core.photo_urls import PhotoUrls
from photo_api.core.ports import Storage, Transactor
from photo_api.features.events.models import FolderRecord, Visibility
from photo_api.features.events.service import EventsService
from photo_api.features.photos.models import (
    NEEDS_UPLOAD,
    CompletedUpload,
    FailureReason,
    PhotoRecord,
    PhotoStatus,
    Progress,
    StudioPhotoView,
    UploadAction,
    UploadRequest,
    UploadTicket,
)
from photo_api.features.photos.repository import PhotoRepository

# Long enough for a batch of large files on a slow line; an expired URL is replaced by registering again.
UPLOAD_URL_LIFETIME = timedelta(hours=2)


class PhotosService:
    def __init__(
        self,
        repository: PhotoRepository,
        events: EventsService,
        jobs: JobQueue,
        storage: Storage,
        urls: PhotoUrls,
        transactor: Transactor,
        clock: Clock,
    ) -> None:
        self._repository = repository
        self._events = events
        self._jobs = jobs
        self._storage = storage
        self._urls = urls
        self._transactor = transactor
        self._clock = clock

    def register(
        self, owner_id: uuid.UUID, folder_id: uuid.UUID, uploads: list[UploadRequest]
    ) -> list[UploadTicket]:
        folder = self._events.owned_folder(owner_id, folder_id)
        decided: list[tuple[uuid.UUID, UploadAction, UploadRequest]] = []
        seen: set[str] = set()
        # A file listed twice in one batch is registered once.
        first: dict[str, UploadRequest] = {}
        for upload in uploads:
            first.setdefault(upload.sha256, upload)
        with self._transactor.transaction():
            # Locking rows in checksum order keeps two overlapping batches from deadlocking.
            outcomes = {checksum: self._register_one(folder, first[checksum]) for checksum in sorted(first)}
        for upload in uploads:
            photo_id, action = outcomes[upload.sha256]
            if upload.sha256 in seen:
                action = UploadAction.DUPLICATE
            seen.add(upload.sha256)
            decided.append((photo_id, action, upload))
        return [self._ticket(folder.event_id, *item) for item in decided]

    def _register_one(self, folder: FolderRecord, upload: UploadRequest) -> tuple[uuid.UUID, UploadAction]:
        photo_id = new_id()
        if self._repository.add_pending(photo_id, folder.event_id, folder.id, upload):
            return photo_id, UploadAction.UPLOAD
        existing = self._repository.lock_by_checksum(folder.event_id, upload.sha256)
        if existing is None:
            raise ConflictError("That photo changed while it was being registered. Try again.")
        unfinished = existing.status == PhotoStatus.PENDING_UPLOAD or (
            existing.status == PhotoStatus.FAILED and existing.error in NEEDS_UPLOAD
        )
        if not unfinished:
            return existing.id, UploadAction.DUPLICATE
        self._repository.reset_pending(existing.id, folder.id, upload)
        return existing.id, UploadAction.RESUME

    def _ticket(
        self, event_id: uuid.UUID, photo_id: uuid.UUID, action: UploadAction, upload: UploadRequest
    ) -> UploadTicket:
        if action is UploadAction.DUPLICATE:
            return UploadTicket(photo_id, action, None, {})
        signed = self._storage.presign_put(
            object_key(event_id, photo_id, Variant.ORIGINAL),
            content_type=upload.content_type,
            expires_in=UPLOAD_URL_LIFETIME,
        )
        return UploadTicket(photo_id, action, signed.url, signed.headers)

    def complete(self, owner_id: uuid.UUID, photo_ids: list[uuid.UUID]) -> list[CompletedUpload]:
        wanted = list(dict.fromkeys(photo_ids))
        found = {photo.id: photo for photo in self._repository.find_owned(wanted, owner_id)}
        if len(found) != len(wanted):
            raise NotFoundError
        statuses = {photo_id: self._accept(owner_id, found[photo_id]) for photo_id in wanted}
        return [CompletedUpload(photo_id, statuses[photo_id]) for photo_id in photo_ids]

    def _accept(self, owner_id: uuid.UUID, photo: PhotoRecord) -> PhotoStatus:
        if photo.status != PhotoStatus.PENDING_UPLOAD:
            return PhotoStatus(photo.status)
        key = object_key(photo.event_id, photo.id, Variant.ORIGINAL)
        stored = self._storage.head(key)  # network call, outside the transaction
        with self._transactor.transaction():
            locked = self._repository.find_owned([photo.id], owner_id, lock=True)
            if not locked:
                raise NotFoundError
            current = locked[0]
            if current.status != PhotoStatus.PENDING_UPLOAD or stored is None:
                return PhotoStatus(current.status)
            if stored.size != current.bytes_original:
                # A presigned PUT cannot cap the size, so it is checked here.
                self._storage.delete(key)
                self._repository.mark_failed(current.id, FailureReason.SIZE_MISMATCH)
                return PhotoStatus.FAILED
            self._repository.mark_uploaded(current.id, self._clock.now())
            self._jobs.enqueue_processing(current.id)
        return PhotoStatus.UPLOADED

    def list_for_event(
        self,
        owner_id: uuid.UUID,
        event_id: uuid.UUID,
        folder_id: uuid.UUID | None,
        status: PhotoStatus | None,
        page: PageRequest,
    ) -> Page[StudioPhotoView]:
        self._events.owned(owner_id, event_id)
        rows = self._repository.list_for_event(
            event_id, folder_id, status, time_cursor(page.cursor), page.limit + 1
        )
        found = paginate(rows, page.limit, lambda p: (p.created_at.isoformat(), str(p.id)))
        return Page([self._view(photo) for photo in found.items], found.next_cursor)

    def _view(self, photo: PhotoRecord) -> StudioPhotoView:
        if photo.status != PhotoStatus.READY:
            return StudioPhotoView(photo, None, None)
        urls = self._urls.for_photo(photo.event_id, photo.id)
        return StudioPhotoView(photo, urls.thumb_url, urls.preview_url)

    def move(
        self,
        owner_id: uuid.UUID,
        event_id: uuid.UUID,
        photo_ids: list[uuid.UUID],
        folder_id: uuid.UUID,
        *,
        confirm_public: bool,
    ) -> int:
        """Moves photos within one event. Returns how many changed folder.

        Access rules read the folder on every request, so the move is effective immediately.
        """
        self._events.owned(owner_id, event_id)
        target = self._events.owned_folder(owner_id, folder_id)
        if target.event_id != event_id:
            raise NotFoundError
        wanted = list(dict.fromkeys(photo_ids))
        with self._transactor.transaction():
            found = self._repository.lock_in_event(event_id, wanted)
            if len(found) != len(wanted):
                raise NotFoundError
            moving = [photo for photo in found if photo.folder_id != folder_id]
            if not moving:
                return 0
            if target.visibility == Visibility.PUBLIC and not confirm_public:
                sources = self._repository.folder_visibilities(list({photo.folder_id for photo in moving}))
                exposed = sum(1 for photo in moving if sources[photo.folder_id] != Visibility.PUBLIC)
                if exposed:
                    raise ConflictError(
                        "These photos are private now. Confirm to make them public.",
                        code="confirmation_required",
                        details={"becoming_public": exposed},
                    )
            self._repository.set_folder([photo.id for photo in moving], folder_id)
        return len(moving)

    def delete(self, owner_id: uuid.UUID, photo_id: uuid.UUID) -> None:
        with self._transactor.transaction():
            photo = self._locked(owner_id, photo_id)
            # Objects first: if the bucket fails, the row stays and the delete can be repeated.
            for variant in Variant:
                self._storage.delete(object_key(photo.event_id, photo.id, variant))
            self._repository.delete(photo.id)

    def retry(self, owner_id: uuid.UUID, photo_id: uuid.UUID) -> StudioPhotoView:
        with self._transactor.transaction():
            photo = self._locked(owner_id, photo_id)
            if photo.status != PhotoStatus.FAILED:
                raise ConflictError("Only failed photos can be retried.", code="not_failed")
            if photo.error in NEEDS_UPLOAD:
                raise ConflictError("Upload this file again.", code="reupload_required")
            self._repository.mark_uploaded(photo.id, self._clock.now())
            self._jobs.enqueue_processing(photo.id)
            return self._view(self._locked(owner_id, photo_id))

    def _locked(self, owner_id: uuid.UUID, photo_id: uuid.UUID) -> PhotoRecord:
        found = self._repository.find_owned([photo_id], owner_id, lock=True)
        if not found:
            raise NotFoundError
        return found[0]

    def progress(self, owner_id: uuid.UUID, event_id: uuid.UUID) -> Progress:
        self._events.owned(owner_id, event_id)
        return self._repository.progress(event_id)

    def reindex(self, slug: str | None) -> int:
        """Queues face detection again, for one event or all of them. Photos stay visible meanwhile."""
        with self._transactor.transaction():
            photo_ids = self._repository.mark_for_reindex(slug)
            for photo_id in photo_ids:
                self._jobs.enqueue_processing(photo_id)
        return len(photo_ids)
