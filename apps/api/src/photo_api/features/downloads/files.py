"""The bucket side of a download: removing its files, and ending what a guest erased."""

import uuid

from photo_api.core.ports import Storage
from photo_api.features.downloads.models import Part
from photo_api.features.downloads.repository import DownloadRepository


def delete_parts(storage: Storage, parts: list[Part]) -> None:
    for part in parts:
        # Abort first: it removes the pieces of an unfinished upload, and stops it being finished.
        storage.abort_multipart(part.key, part.upload_id)
        storage.delete(part.key)


class SessionDownloads:
    """Ends a session's downloads when the guest erases their data. The worker deletes the files."""

    def __init__(self, repository: DownloadRepository) -> None:
        self._repository = repository

    def erase(self, session_id: uuid.UUID) -> None:
        self._repository.end_for_session(session_id)
