"""`build_zip`: streams photos from the bucket into ZIP files in the bucket, with no disk.

Memory per build stays near one upload piece: photos arrive in small chunks and leave as soon as a
piece is full. A build that fails or crashes deletes what it wrote and starts again.
"""

import logging
import re
import time
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, replace

from photo_api.core.clock import Clock
from photo_api.core.ids import new_id
from photo_api.core.log_context import note_event
from photo_api.core.object_keys import Variant, download_part_key, object_key
from photo_api.core.ports import Storage, Transactor
from photo_api.core.zipstream import ZipEntry, entry_overhead, zip_stream
from photo_api.features.analytics.models import Actor, EventName
from photo_api.features.analytics.service import AnalyticsService
from photo_api.features.downloads.files import delete_parts
from photo_api.features.downloads.models import (
    ACTIVE,
    LIFETIME,
    ZIP_FILE_LIMIT,
    DownloadRecord,
    DownloadStatus,
    Part,
    Quality,
)
from photo_api.features.downloads.repository import DownloadRepository
from photo_api.features.downloads.service import DownloadsService
from photo_api.features.gallery.models import ZipFile
from photo_api.features.gallery.service import GalleryService
from photo_api.features.guests.models import GuestSession
from photo_api.features.guests.service import GuestsService
from photo_api.logs import describe_error
from photo_api.worker.models import ClaimedJob
from photo_api.worker.repository import JobRepository
from photo_api.worker.timing import LEASE, MAX_ATTEMPTS, RETRY_DELAY

_log = logging.getLogger(__name__)

# Every piece of a multipart upload but the last has this size; R2 insists they are equal.
UPLOAD_PIECE = 8 * 1024 * 1024
_READ_CHUNK = 256 * 1024
_UNSAFE = re.compile(r'[\x00-\x1f\x7f<>:"/\\|?*]')


@dataclass(frozen=True)
class _Source:
    key: str
    entry: ZipEntry


class _Superseded(Exception):  # noqa: N818 - not a failure: another claim or an ended download
    pass


def entry_name(filename: str, quality: Quality, taken: set[str]) -> str:
    """A safe file name, unique in the archive whatever the case of its letters."""
    base = _UNSAFE.sub("_", filename.replace("\\", "/").rsplit("/", 1)[-1]).strip(". ") or "photo"
    stem, dot, suffix = base.rpartition(".")
    if not dot:
        stem, suffix = base, ""
    if quality is Quality.PHONE:
        suffix = "jpg"
    extension = f".{suffix}" if suffix else ""
    candidate, number = f"{stem}{extension}", 1
    while candidate.lower() in taken:
        number += 1
        candidate = f"{stem} ({number}){extension}"
    taken.add(candidate.lower())
    return candidate


def plan_parts(sources: list[_Source], limit: int) -> list[list[_Source]]:
    """Splits the photos, in order, into ZIP files no larger than the limit."""
    parts: list[list[_Source]] = []
    size = 0
    for source in sources:
        added = source.entry.size + entry_overhead(source.entry.name)
        if not parts or size + added > limit:
            parts.append([])
            size = 0
        parts[-1].append(source)
        size += added
    return parts


class ZipBuilder:
    def __init__(
        self,
        downloads: DownloadRepository,
        service: DownloadsService,
        jobs: JobRepository,
        guests: GuestsService,
        gallery: GalleryService,
        analytics: AnalyticsService,
        storage: Storage,
        transactor: Transactor,
        clock: Clock,
        *,
        file_limit: int = ZIP_FILE_LIMIT,
        piece: int = UPLOAD_PIECE,
    ) -> None:
        self._downloads = downloads
        self._service = service
        self._jobs = jobs
        self._guests = guests
        self._gallery = gallery
        self._analytics = analytics
        self._storage = storage
        self._transactor = transactor
        self._clock = clock
        self.file_limit = file_limit
        self.piece = piece

    def run(self, job: ClaimedJob) -> None:
        record = self._start(job)
        if record is None:
            return
        note_event(record.event_id)
        try:
            # What an earlier, crashed attempt left behind.
            delete_parts(self._storage, record.parts)
            with self._transactor.transaction():
                self._owned(job, record.id)
                self._downloads.set_parts(record.id, [])
            if job.attempts > MAX_ATTEMPTS:
                self._fail(job, record.id, "interrupted")
                return
            self._build(job, replace(record, parts=[]))
        except _Superseded:
            _log.info("download %s is no longer ours to build", record.id)
            self._abandon(job, record.id)
        except Exception as error:
            # The worker must go on; the job is retried and then marked failed.
            _log.error("download %s: %s", record.id, describe_error(error))
            self._fail(job, record.id, type(error).__name__)

    def _start(self, job: ClaimedJob) -> DownloadRecord | None:
        with self._transactor.transaction():
            record = self._downloads.find(job.subject_id, lock=True)
            if record is None or not self._jobs.lock_if_owned(job):
                return None
            if record.status not in ACTIVE:
                self._jobs.finish(job)
                return None
            self._downloads.start_build(record.id)
        return record

    def _owned(self, job: ClaimedJob, download_id: uuid.UUID) -> DownloadRecord:
        """Inside a transaction: the download, provided this claim may still write to it."""
        record = self._downloads.find(download_id, lock=True)
        if record is None or record.status not in ACTIVE or not self._jobs.lock_if_owned(job):
            raise _Superseded
        return record

    def _permitted(self, record: DownloadRecord) -> tuple[GuestSession, list[ZipFile]] | None:
        """The session and files, if the session may still see every one of them."""
        session = self._guests.session_by_id(record.session_id) if record.session_id else None
        if session is None:
            return None
        files = self._gallery.zip_files(session, record.photo_ids)
        return (session, files) if len(files) == len(record.photo_ids) else None

    def _build(self, job: ClaimedJob, record: DownloadRecord) -> None:
        started = time.perf_counter()
        permitted = self._permitted(record)
        if permitted is None:
            self._end(job, record)
            return
        quality = Quality(record.quality)
        taken: set[str] = set()
        sources = [self._source(record.event_id, file, quality, taken) for file in permitted[1]]
        parts: list[Part] = []
        done = 0
        for chosen in plan_parts(sources, self.file_limit):
            part = self._write_part(job, record, chosen, parts, done)
            parts.append(part)
            done += part.bytes
        # Asked again: access may have changed while we were writing.
        permitted = self._permitted(record)
        if permitted is None:
            self._end(job, replace(record, parts=parts))
            return
        now = self._clock.now()
        with self._transactor.transaction():
            self._owned(job, record.id)
            self._downloads.mark_ready(record.id, parts, now, now + LIFETIME)
            self._jobs.finish(job)
            self._analytics.record(
                record.event_id,
                EventName.ZIP_READY,
                Actor(permitted[0].visitor_id, permitted[0].id),
                {"bytes": done, "photos": len(sources), "quality": quality},
            )
        _log.info(
            "download %s ready",
            record.id,
            extra={"duration_ms": round((time.perf_counter() - started) * 1000)},
        )

    def _source(self, event_id: uuid.UUID, file: ZipFile, quality: Quality, taken: set[str]) -> _Source:
        original = quality is Quality.ORIGINAL
        return _Source(
            key=object_key(event_id, file.id, Variant.ORIGINAL if original else Variant.PREVIEW),
            entry=ZipEntry(
                name=entry_name(file.filename, quality, taken),
                size=file.bytes_original if original else file.bytes_preview,
                crc32=file.crc_original if original else file.crc_preview,
                modified=file.taken_at,
            ),
        )

    def _write_part(
        self,
        job: ClaimedJob,
        record: DownloadRecord,
        sources: list[_Source],
        finished: list[Part],
        done: int,
    ) -> Part:
        download_id = record.id
        key = download_part_key(record.event_id, download_id, new_id())
        upload_id = self._storage.create_multipart(key, content_type="application/zip")
        part = Part(key=key, upload_id=upload_id, bytes=0, photo_count=len(sources))
        try:
            with self._transactor.transaction():
                self._owned(job, download_id)
                self._downloads.set_parts(download_id, [*finished, part])
        except Exception:
            self._storage.abort_multipart(key, upload_id)
            raise
        tags: list[str] = []
        buffer = bytearray()
        written = 0

        def send(size: int) -> None:
            nonlocal written
            tags.append(self._storage.upload_part(key, upload_id, len(tags) + 1, bytes(buffer[:size])))
            del buffer[:size]
            written += size
            # Between pieces: keep the lease, show progress, and stop if the download has ended.
            if not self._jobs.renew(job, LEASE):
                raise _Superseded
            with self._transactor.transaction():
                self._owned(job, download_id)
                self._downloads.set_progress(download_id, done + written)

        for chunk in zip_stream((source.entry, self._chunks(source)) for source in sources):
            buffer += chunk
            while len(buffer) >= self.piece:
                send(self.piece)
        if buffer:
            send(len(buffer))
        self._storage.complete_multipart(key, upload_id, tags)
        return replace(part, bytes=written)

    def _chunks(self, source: _Source) -> Iterator[bytes]:
        return self._storage.stream(source.key, chunk_size=_READ_CHUNK)

    def _end(self, job: ClaimedJob, record: DownloadRecord) -> None:
        with self._transactor.transaction():
            self._owned(job, record.id)
            self._downloads.set_parts(record.id, record.parts)
            self._jobs.finish(job)
        self._service.end(record)

    def _abandon(self, job: ClaimedJob, download_id: uuid.UUID) -> None:
        """Either the download was ended, or another worker has the job and will clean up itself."""
        with self._transactor.transaction():
            record = self._downloads.find(download_id, lock=True)
            if record is None or not self._jobs.lock_if_owned(job):
                return
            self._jobs.finish(job)
        if record.status not in ACTIVE:
            self._service.end(record)

    def _fail(self, job: ClaimedJob, download_id: uuid.UUID, reason: str) -> None:
        with self._transactor.transaction():
            record = self._downloads.find(download_id, lock=True)
            if record is None or not self._jobs.lock_if_owned(job):
                return
        try:
            delete_parts(self._storage, record.parts)
            remaining: list[Part] = []
        except Exception as error:
            _log.warning("download %s files not deleted: %s", download_id, describe_error(error))
            remaining = record.parts
        with self._transactor.transaction():
            current = self._downloads.find(download_id, lock=True)
            if current is None or not self._jobs.lock_if_owned(job):
                return
            self._downloads.set_parts(download_id, remaining)
            if current.status not in ACTIVE:
                self._jobs.finish(job)
            elif job.attempts >= MAX_ATTEMPTS:
                self._jobs.give_up(job, reason)
                self._downloads.set_status(download_id, DownloadStatus.FAILED)
            else:
                self._jobs.retry_later(job, RETRY_DELAY * job.attempts, reason)
                self._downloads.set_status(download_id, DownloadStatus.QUEUED)
