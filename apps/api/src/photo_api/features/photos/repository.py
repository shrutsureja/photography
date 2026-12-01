import uuid
from datetime import datetime
from typing import LiteralString

from psycopg.rows import class_row

from photo_api.db.database import Database
from photo_api.features.photos.models import PhotoRecord, PhotoStatus, Progress, UploadRequest

_PHOTO: LiteralString = """
    SELECT p.id, p.event_id, p.folder_id, p.filename, p.content_type, p.status, p.width, p.height,
           p.taken_at, p.bytes_original, p.face_count, p.error, p.created_at
    FROM photos p
"""
_OWNED: LiteralString = " JOIN events e ON e.id = p.event_id "


class PhotoRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def add_pending(
        self, photo_id: uuid.UUID, event_id: uuid.UUID, folder_id: uuid.UUID, upload: UploadRequest
    ) -> bool:
        """False when the event already has a photo with this checksum."""
        with self._db.connection() as conn:
            result = conn.execute(
                """
                INSERT INTO photos (id, event_id, folder_id, filename, sha256, content_type, bytes_original,
                                    created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, clock_timestamp())
                ON CONFLICT (event_id, sha256) DO NOTHING
                """,
                (
                    photo_id,
                    event_id,
                    folder_id,
                    upload.filename,
                    upload.sha256,
                    upload.content_type,
                    upload.bytes,
                ),
            )
        return result.rowcount == 1

    def lock_by_checksum(self, event_id: uuid.UUID, sha256: str) -> PhotoRecord | None:
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(PhotoRecord)) as cursor:
            cursor.execute(_PHOTO + "WHERE p.event_id = %s AND p.sha256 = %s FOR UPDATE", (event_id, sha256))
            return cursor.fetchone()

    def reset_pending(self, photo_id: uuid.UUID, folder_id: uuid.UUID, upload: UploadRequest) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                UPDATE photos SET status = 'pending_upload', error = NULL, folder_id = %s, filename = %s,
                                  content_type = %s, bytes_original = %s
                WHERE id = %s
                """,
                (folder_id, upload.filename, upload.content_type, upload.bytes, photo_id),
            )

    def find_owned(
        self, photo_ids: list[uuid.UUID], owner_id: uuid.UUID, *, lock: bool = False
    ) -> list[PhotoRecord]:
        suffix: LiteralString = " ORDER BY p.id FOR UPDATE OF p" if lock else ""
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(PhotoRecord)) as cursor:
            cursor.execute(
                _PHOTO + _OWNED + "WHERE p.id = ANY(%s) AND e.owner_id = %s" + suffix, (photo_ids, owner_id)
            )
            return cursor.fetchall()

    def lock_in_event(self, event_id: uuid.UUID, photo_ids: list[uuid.UUID]) -> list[PhotoRecord]:
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(PhotoRecord)) as cursor:
            cursor.execute(
                _PHOTO + "WHERE p.event_id = %s AND p.id = ANY(%s) ORDER BY p.id FOR UPDATE OF p",
                (event_id, photo_ids),
            )
            return cursor.fetchall()

    def folder_visibilities(self, folder_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT id, visibility FROM folders WHERE id = ANY(%s)", (folder_ids,)
            ).fetchall()
        return {row[0]: row[1] for row in rows}

    def set_folder(self, photo_ids: list[uuid.UUID], folder_id: uuid.UUID) -> None:
        with self._db.connection() as conn:
            conn.execute("UPDATE photos SET folder_id = %s WHERE id = ANY(%s)", (folder_id, photo_ids))

    def mark_uploaded(self, photo_id: uuid.UUID, now: datetime) -> None:
        with self._db.connection() as conn:
            conn.execute(
                "UPDATE photos SET status = 'uploaded', error = NULL, uploaded_at = %s WHERE id = %s",
                (now, photo_id),
            )

    def mark_failed(self, photo_id: uuid.UUID, reason: str) -> None:
        with self._db.connection() as conn:
            conn.execute("UPDATE photos SET status = 'failed', error = %s WHERE id = %s", (reason, photo_id))

    def list_for_event(
        self,
        event_id: uuid.UUID,
        folder_id: uuid.UUID | None,
        status: PhotoStatus | None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[PhotoRecord]:
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(PhotoRecord)) as cursor:
            cursor.execute(
                _PHOTO
                + """
                WHERE p.event_id = %(event)s
                  AND (%(folder)s::uuid IS NULL OR p.folder_id = %(folder)s)
                  AND (%(status)s::text IS NULL OR p.status = %(status)s)
                  AND (%(after_id)s::uuid IS NULL
                       OR (p.created_at, p.id) > (%(after_time)s::timestamptz, %(after_id)s::uuid))
                ORDER BY p.created_at, p.id LIMIT %(limit)s
                """,
                {
                    "event": event_id,
                    "folder": folder_id,
                    "status": status,
                    "after_time": after[0] if after else None,
                    "after_id": after[1] if after else None,
                    "limit": limit,
                },
            )
            return cursor.fetchall()

    def delete(self, photo_id: uuid.UUID) -> None:
        with self._db.connection() as conn:
            conn.execute("DELETE FROM photos WHERE id = %s", (photo_id,))

    def progress(self, event_id: uuid.UUID) -> Progress:
        with self._db.connection() as conn:
            counts = dict.fromkeys(PhotoStatus, 0)
            rows = conn.execute(
                "SELECT status, count(*) FROM photos WHERE event_id = %s GROUP BY status", (event_id,)
            ).fetchall()
            counts.update({PhotoStatus(row[0]): row[1] for row in rows})
            pending = conn.execute(
                """
                SELECT count(*), floor(extract(epoch FROM now() - min(j.created_at)))::bigint
                FROM jobs j JOIN photos p ON p.id = j.photo_id
                WHERE p.event_id = %s AND j.status IN ('queued', 'running')
                """,
                (event_id,),
            ).fetchone()
        assert pending is not None
        return Progress(counts=counts, pending_jobs=pending[0], oldest_pending_seconds=pending[1])

    def mark_for_reindex(self, slug: str | None) -> list[uuid.UUID]:
        """Ready photos of events that have not been purged, with their face model forgotten."""
        with self._db.connection() as conn:
            rows = conn.execute(
                """
                UPDATE photos p SET face_model = NULL FROM events e
                WHERE e.id = p.event_id AND p.status = 'ready' AND e.purged_at IS NULL
                  AND (%(slug)s::text IS NULL OR e.slug = %(slug)s)
                RETURNING p.id
                """,
                {"slug": slug},
            ).fetchall()
        return [row[0] for row in rows]
