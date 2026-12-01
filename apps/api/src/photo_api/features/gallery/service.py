"""What a guest can look at and download."""

import uuid
from datetime import timedelta

from photo_api.core.clock import Clock
from photo_api.core.errors import NotFoundError
from photo_api.core.object_keys import Variant, object_key
from photo_api.core.pagination import CountedPage, PageRequest, number_cursor, paginate, time_cursor
from photo_api.core.photo_urls import PhotoUrls
from photo_api.core.ports import Storage
from photo_api.features.analytics.models import EventName
from photo_api.features.analytics.service import AnalyticsService
from photo_api.features.gallery.models import Download, MatchView, PhotoView, ZipFile
from photo_api.features.gallery.repository import GalleryRepository
from photo_api.features.guests.models import GuestSession

DOWNLOAD_URL_LIFETIME = timedelta(minutes=5)


class GalleryService:
    def __init__(
        self,
        repository: GalleryRepository,
        analytics: AnalyticsService,
        storage: Storage,
        urls: PhotoUrls,
        clock: Clock,
    ) -> None:
        self._repository = repository
        self._analytics = analytics
        self._storage = storage
        self._urls = urls
        self._clock = clock

    def browse(
        self, session: GuestSession, folder_id: uuid.UUID | None, page: PageRequest
    ) -> CountedPage[PhotoView]:
        if not session.can_browse:
            raise NotFoundError
        event_id = session.event.id
        if folder_id is not None and not self._repository.folder_is_visible(
            event_id, folder_id, unlocked=session.unlocked
        ):
            raise NotFoundError
        rows = self._repository.browse(
            event_id,
            unlocked=session.unlocked,
            folder_id=folder_id,
            after=time_cursor(page.cursor),
            limit=page.limit + 1,
        )
        found = paginate(rows, page.limit, lambda r: (r.sort_time.isoformat(), str(r.id)))
        views: list[PhotoView] = []
        for row in found.items:
            urls = self._urls.for_photo(event_id, row.id)
            views.append(
                PhotoView(row.id, row.width, row.height, urls.thumb_url, urls.preview_url, row.taken_at)
            )
        total = self._repository.count_browse(event_id, unlocked=session.unlocked, folder_id=folder_id)
        return CountedPage(views, found.next_cursor, total)

    def matches(
        self, session: GuestSession, search_id: uuid.UUID, page: PageRequest
    ) -> CountedPage[MatchView]:
        """The caller has checked that the search belongs to this session."""
        event_id = session.event.id
        rows = self._repository.matches(
            event_id,
            session.id,
            search_id,
            unlocked=session.unlocked,
            after=number_cursor(page.cursor),
            limit=page.limit + 1,
        )
        found = paginate(rows, page.limit, lambda r: (repr(r.distance), str(r.id)))
        views: list[MatchView] = []
        for row in found.items:
            urls = self._urls.for_photo(event_id, row.id)
            views.append(
                MatchView(
                    row.id,
                    row.width,
                    row.height,
                    urls.thumb_url,
                    urls.preview_url,
                    row.taken_at,
                    row.distance,
                )
            )
        total = self._repository.count_matches(event_id, session.id, search_id, unlocked=session.unlocked)
        return CountedPage(views, found.next_cursor, total)

    def zip_files(self, session: GuestSession, photo_ids: list[uuid.UUID]) -> list[ZipFile]:
        return self._repository.zip_files(
            session.event.id,
            session.id,
            photo_ids,
            unlocked=session.unlocked,
            can_browse=session.can_browse,
        )

    def matched_ids(self, session: GuestSession, search_id: uuid.UUID) -> list[uuid.UUID]:
        """The caller has checked that the search belongs to this session."""
        return self._repository.matched_ids(
            session.event.id, session.id, search_id, unlocked=session.unlocked
        )

    def download(self, session: GuestSession, photo_id: uuid.UUID) -> Download:
        photo = self._repository.find_downloadable(
            session.event.id,
            session.id,
            photo_id,
            unlocked=session.unlocked,
            can_browse=session.can_browse,
        )
        if photo is None:
            raise NotFoundError
        url = self._storage.presign_get(
            object_key(session.event.id, photo.id, Variant.ORIGINAL),
            expires_in=DOWNLOAD_URL_LIFETIME,
            download_name=photo.filename,
        )
        # Counts requests: the file moves straight from the bucket, so we cannot see it finish.
        self._analytics.record(
            session.event.id,
            EventName.DOWNLOAD_REQUESTED,
            session.actor,
            {"bytes": photo.bytes_original, "scope": "own" if photo.own else "all"},
        )
        return Download(url, photo.filename, self._clock.now() + DOWNLOAD_URL_LIFETIME)
