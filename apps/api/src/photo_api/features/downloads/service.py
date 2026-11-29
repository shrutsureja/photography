"""Asking for a ZIP, watching it, and cleaning up after it. The worker builds it."""

import hashlib
import logging
import uuid

from photo_api.core.clock import Clock
from photo_api.core.errors import ConflictError, InvalidInputError, NotFoundError
from photo_api.core.ids import new_id
from photo_api.core.ports import Storage, Transactor
from photo_api.features.analytics.models import EventName
from photo_api.features.analytics.service import AnalyticsService
from photo_api.features.downloads.files import delete_parts
from photo_api.features.downloads.models import (
    ACTIVE,
    LIVE,
    MAX_ORIGINAL_BYTES,
    URL_LIFETIME,
    DownloadRecord,
    DownloadStatus,
    DownloadView,
    PartLink,
    Quality,
)
from photo_api.features.downloads.repository import DownloadRepository
from photo_api.features.gallery.service import GalleryService
from photo_api.features.guests.models import GuestSession
from photo_api.features.search.service import SearchService
from photo_api.logs import describe_error
from photo_api.worker.repository import JobRepository

_log = logging.getLogger(__name__)

_CLEANUP_BATCH = 50


class DownloadsService:
    def __init__(
        self,
        repository: DownloadRepository,
        gallery: GalleryService,
        search: SearchService,
        analytics: AnalyticsService,
        jobs: JobRepository,
        storage: Storage,
        transactor: Transactor,
        clock: Clock,
    ) -> None:
        self._repository = repository
        self._gallery = gallery
        self._search = search
        self._analytics = analytics
        self._jobs = jobs
        self._storage = storage
        self._transactor = transactor
        self._clock = clock

    def request_matches(self, session: GuestSession, search_id: uuid.UUID, quality: Quality) -> DownloadView:
        """Every photo of one of the session's searches that it can see now."""
        self._search.require_own(session, search_id)
        return self._request(session, self._gallery.matched_ids(session, search_id), quality)

    def request_photos(
        self, session: GuestSession, photo_ids: list[uuid.UUID], quality: Quality
    ) -> DownloadView:
        return self._request(session, list(dict.fromkeys(photo_ids)), quality)

    def _request(self, session: GuestSession, photo_ids: list[uuid.UUID], quality: Quality) -> DownloadView:
        if not photo_ids:
            raise InvalidInputError("There are no photos to download.", code="nothing_to_download")
        files = self._gallery.zip_files(session, photo_ids)
        if len(files) != len(photo_ids):
            raise NotFoundError
        size = sum(f.bytes_original if quality is Quality.ORIGINAL else f.bytes_preview for f in files)
        if quality is Quality.ORIGINAL and size > MAX_ORIGINAL_BYTES:
            raise InvalidInputError(
                "That is more than 5 GB. Choose phone size or fewer photos.",
                code="download_too_large",
                details={"bytes": size, "limit": MAX_ORIGINAL_BYTES},
            )
        wanted = ",".join(sorted(str(photo_id) for photo_id in photo_ids))
        fingerprint = hashlib.sha256(f"{quality}:{wanted}".encode()).hexdigest()
        download_id = new_id()
        with self._transactor.transaction():
            existing = self._repository.find_reusable(session.id, fingerprint, self._clock.now())
            if existing is None and self._repository.add(
                download_id, session.event.id, session.id, quality, fingerprint, photo_ids, size
            ):
                self._jobs.enqueue_zip(download_id, size)
                self._analytics.record(
                    session.event.id,
                    EventName.ZIP_REQUESTED,
                    session.actor,
                    {"bytes": size, "photos": len(photo_ids), "quality": quality},
                )
            elif existing is None:
                # Refused: another build is active. It may be this very request, made a moment ago.
                existing = self._repository.find_reusable(session.id, fingerprint, self._clock.now())
                if existing is None:
                    active = self._repository.find_active(session.id)
                    raise ConflictError(
                        "Wait for your other download to finish.",
                        code="download_in_progress",
                        details={"id": str(active.id)} if active else {},
                    )
        return self.view(session, existing.id if existing else download_id)

    def view(self, session: GuestSession, download_id: uuid.UUID) -> DownloadView:
        """Access is checked again on every call, and links are signed only if it still holds."""
        record = self._repository.find(download_id)
        if record is None or record.session_id != session.id or record.event_id != session.event.id:
            raise NotFoundError
        status = DownloadStatus(record.status)
        if status in LIVE:
            expired = record.expires_at is not None and record.expires_at <= self._clock.now()
            visible = len(self._gallery.zip_files(session, record.photo_ids))
            if expired or visible != len(record.photo_ids):
                self.end(record)
                status = DownloadStatus.EXPIRED
        parts: list[PartLink] = []
        if status is DownloadStatus.READY:
            parts = [
                PartLink(
                    part=number,
                    bytes=part.bytes,
                    photo_count=part.photo_count,
                    url=self._storage.presign_get(
                        part.key,
                        expires_in=URL_LIFETIME,
                        download_name=f"photos-{number}.zip",
                    ),
                )
                for number, part in enumerate(record.parts, start=1)
            ]
        percent = None
        if status is DownloadStatus.BUILDING:
            percent = min(99, record.built_bytes * 100 // max(record.bytes, 1))
        position = None
        if status is DownloadStatus.QUEUED:
            position = self._jobs.zip_queue_position(record.id)
        return DownloadView(
            id=record.id,
            status=status,
            quality=Quality(record.quality),
            # A queued download whose job was just claimed is about to start.
            queue_position=position,
            percent=percent,
            photo_count=len(record.photo_ids),
            bytes=record.bytes,
            parts=parts,
        )

    def end(self, record: DownloadRecord) -> None:
        """Marks it expired at once, then removes its files."""
        with self._transactor.transaction():
            current = self._repository.find(record.id, lock=True)
            if current is None:
                return
            self._repository.set_status(record.id, DownloadStatus.EXPIRED)
        self._remove_files(current)

    def clean_up(self) -> int:
        """Ends downloads past their 48 hours or without a session, and retries failed deletions."""
        due = self._repository.due_for_cleanup(self._clock.now(), _CLEANUP_BATCH)
        for record in due:
            if record.status in ACTIVE | {DownloadStatus.READY}:
                self.end(record)
            else:
                self._remove_files(record)
        return len(due)

    def _remove_files(self, record: DownloadRecord) -> None:
        try:
            delete_parts(self._storage, record.parts)
        except Exception as error:
            # The parts stay recorded, so the worker's next clean-up tries again.
            _log.warning("download %s files not deleted: %s", record.id, describe_error(error))
            return
        self._repository.set_parts(record.id, [])
