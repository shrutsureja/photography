"""Bulk upload of a local directory, the safe route for a full set of event photos."""

import hashlib
import logging
import uuid
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from itertools import batched
from pathlib import Path

from photo_api.core.object_keys import Variant, object_key
from photo_api.core.ports import Storage, StorageError
from photo_api.features.events.models import FolderRecord
from photo_api.features.photos.models import (
    MAX_BATCH,
    MAX_UPLOAD_BYTES,
    ContentType,
    PhotoStatus,
    UploadAction,
    UploadRequest,
    UploadTicket,
)
from photo_api.features.photos.service import PhotosService
from photo_api.logs import describe_error

_log = logging.getLogger(__name__)

_TYPES = {
    ".jpg": ContentType.JPEG,
    ".jpeg": ContentType.JPEG,
    ".png": ContentType.PNG,
    ".webp": ContentType.WEBP,
}
_PARALLEL_UPLOADS = 4


@dataclass
class IngestSummary:
    found: int = 0
    uploaded: int = 0
    duplicates: int = 0
    skipped: int = 0
    failed: int = 0


@dataclass(frozen=True)
class _LocalFile:
    path: Path
    upload: UploadRequest


def find_images(directory: Path) -> Iterator[Path]:
    """Images under the directory, in a stable order, ignoring hidden files and folders."""
    for path in sorted(directory.rglob("*")):
        hidden = any(part.startswith(".") for part in path.relative_to(directory).parts)
        if not hidden and path.suffix.lower() in _TYPES and path.is_file():
            yield path


def _describe(path: Path) -> _LocalFile | None:
    size = path.stat().st_size
    if not 0 < size <= MAX_UPLOAD_BYTES:
        return None
    with path.open("rb") as handle:
        checksum = hashlib.file_digest(handle, "sha256").hexdigest()
    return _LocalFile(path, UploadRequest(path.name[-255:], size, checksum, _TYPES[path.suffix.lower()]))


class Ingest:
    def __init__(self, photos: PhotosService, storage: Storage) -> None:
        self._photos = photos
        self._storage = storage

    def run(self, directory: Path, folder: FolderRecord, report: Callable[[str], None]) -> IngestSummary:
        """Safe to repeat: finished files report as duplicates and interrupted ones are sent again."""
        summary = IngestSummary()
        for paths in batched(find_images(directory), MAX_BATCH):
            files: list[_LocalFile] = []
            for path in paths:
                summary.found += 1
                try:
                    described = _describe(path)
                except OSError as error:
                    report(f"failed: {path} cannot be read ({error.strerror})")
                    summary.failed += 1
                    continue
                if described is None:
                    report(f"skipped: {path} is empty or larger than 60 MB")
                    summary.skipped += 1
                    continue
                files.append(described)
            if files:
                self._send(folder, files, summary, report)
                report(
                    f"{summary.found} found, {summary.uploaded} uploaded, "
                    f"{summary.duplicates} already there, {summary.failed} failed"
                )
        return summary

    def _send(
        self,
        folder: FolderRecord,
        files: list[_LocalFile],
        summary: IngestSummary,
        report: Callable[[str], None],
    ) -> None:
        tickets = self._photos.register(folder.owner_id, folder.id, [f.upload for f in files])
        pending = [
            (file, ticket)
            for file, ticket in zip(files, tickets, strict=True)
            if ticket.action is not UploadAction.DUPLICATE
        ]
        summary.duplicates += len(files) - len(pending)
        with ThreadPoolExecutor(max_workers=_PARALLEL_UPLOADS) as pool:
            futures = [pool.submit(self._put, folder.event_id, file, ticket) for file, ticket in pending]
            results = [future.result() for future in futures]
        sent: list[uuid.UUID] = []
        for (file, ticket), ok in zip(pending, results, strict=True):
            if ok:
                sent.append(ticket.photo_id)
            else:
                report(f"failed: {file.path} did not upload; run the command again")
                summary.failed += 1
        if not sent:
            return
        for completed in self._photos.complete(folder.owner_id, sent):
            if completed.status in (PhotoStatus.PENDING_UPLOAD, PhotoStatus.FAILED):
                summary.failed += 1
            else:
                summary.uploaded += 1

    def _put(self, event_id: uuid.UUID, file: _LocalFile, ticket: UploadTicket) -> bool:
        try:
            self._storage.put(
                object_key(event_id, ticket.photo_id, Variant.ORIGINAL),
                file.path.read_bytes(),
                content_type=file.upload.content_type,
            )
        except (OSError, StorageError) as error:
            _log.warning("upload of photo %s failed: %s", ticket.photo_id, describe_error(error))
            return False
        return True
