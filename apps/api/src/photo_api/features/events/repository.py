import uuid
from datetime import date, datetime
from typing import LiteralString

from psycopg.errors import UniqueViolation
from psycopg.rows import class_row

from photo_api.core.errors import ConflictError
from photo_api.db.database import Database
from photo_api.features.events.models import (
    EventChanges,
    EventRecord,
    FolderRecord,
    PublishedEvent,
)

_EVENT: LiteralString = """
    SELECT e.id, e.owner_id, e.name, e.event_date, e.slug, e.status, e.browse_public, e.max_distance,
           e.theme,
           e.unlock_code_hash IS NOT NULL AS has_unlock_code, e.cover_photo_id,
           (SELECT count(*) FROM photos p
             WHERE p.event_id = e.id AND p.status <> 'pending_upload') AS photo_count,
           e.created_at
    FROM events e
"""

_FOLDER: LiteralString = """
    SELECT fo.id, fo.event_id, e.owner_id, fo.name, fo.visibility, fo.position,
           (SELECT count(*) FROM photos p
             WHERE p.folder_id = fo.id AND p.status <> 'pending_upload') AS photo_count
    FROM folders fo JOIN events e ON e.id = fo.event_id
"""

_DUPLICATE_FOLDER = "This event already has a folder with that name."


class EventRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def add(
        self,
        event_id: uuid.UUID,
        owner_id: uuid.UUID,
        name: str,
        event_date: date,
        slug: str,
    ) -> None:
        with self._db.connection() as conn:
            conn.execute(
                "INSERT INTO events (id, owner_id, name, event_date, slug) VALUES (%s, %s, %s, %s, %s)",
                (event_id, owner_id, name, event_date, slug),
            )

    def find_owned(self, event_id: uuid.UUID, owner_id: uuid.UUID) -> EventRecord | None:
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(EventRecord)) as cursor:
            cursor.execute(_EVENT + "WHERE e.id = %s AND e.owner_id = %s", (event_id, owner_id))
            return cursor.fetchone()

    def list_owned(
        self, owner_id: uuid.UUID, after: tuple[datetime, uuid.UUID] | None, limit: int
    ) -> list[EventRecord]:
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(EventRecord)) as cursor:
            cursor.execute(
                _EVENT
                + """
                WHERE e.owner_id = %(owner)s AND (
                    %(after_id)s::uuid IS NULL
                    OR (e.created_at, e.id) > (%(after_time)s::timestamptz, %(after_id)s::uuid))
                ORDER BY e.created_at, e.id LIMIT %(limit)s
                """,
                {
                    "owner": owner_id,
                    "after_time": after[0] if after else None,
                    "after_id": after[1] if after else None,
                    "limit": limit,
                },
            )
            return cursor.fetchall()

    def update(self, event_id: uuid.UUID, owner_id: uuid.UUID, changes: EventChanges) -> bool:
        with self._db.connection() as conn:
            result = conn.execute(
                """
                UPDATE events SET
                    name = coalesce(%(name)s, name),
                    event_date = coalesce(%(event_date)s, event_date),
                    status = coalesce(%(status)s, status),
                    browse_public = coalesce(%(browse_public)s, browse_public),
                    max_distance = coalesce(%(max_distance)s, max_distance),
                    theme = coalesce(%(theme)s, theme)
                WHERE id = %(id)s AND owner_id = %(owner)s
                """,
                {
                    "id": event_id,
                    "owner": owner_id,
                    "name": changes.name,
                    "event_date": changes.event_date,
                    "status": changes.status,
                    "browse_public": changes.browse_public,
                    "max_distance": changes.max_distance,
                    "theme": changes.theme,
                },
            )
        return result.rowcount == 1

    def set_unlock_code(self, event_id: uuid.UUID, owner_id: uuid.UUID, code_hash: str) -> bool:
        with self._db.connection() as conn:
            result = conn.execute(
                """
                UPDATE events SET unlock_code_hash = %s, unlock_version = unlock_version + 1
                WHERE id = %s AND owner_id = %s
                """,
                (code_hash, event_id, owner_id),
            )
        return result.rowcount == 1

    def find_published(self, slug: str) -> PublishedEvent | None:
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(PublishedEvent)) as cursor:
            cursor.execute(
                """
                SELECT id, name, event_date, slug, browse_public, unlock_code_hash, unlock_version,
                       max_distance, theme
                FROM events WHERE slug = %s AND status = 'published'
                """,
                (slug,),
            )
            return cursor.fetchone()

    def count_public_photos(self, event_id: uuid.UUID) -> int:
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT count(*) FROM photos p JOIN folders fo ON fo.id = p.folder_id
                WHERE p.event_id = %s AND p.status = 'ready' AND fo.visibility = 'public'
                """,
                (event_id,),
            ).fetchone()
        assert row is not None
        return row[0]

    def photo_status(self, event_id: uuid.UUID, photo_id: uuid.UUID) -> str | None:
        """The photo's status, or None when this event has no such photo."""
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT status FROM photos WHERE id = %s AND event_id = %s", (photo_id, event_id)
            ).fetchone()
        return None if row is None else row[0]

    def set_cover(self, event_id: uuid.UUID, owner_id: uuid.UUID, photo_id: uuid.UUID | None) -> bool:
        with self._db.connection() as conn:
            result = conn.execute(
                "UPDATE events SET cover_photo_id = %s WHERE id = %s AND owner_id = %s",
                (photo_id, event_id, owner_id),
            )
        return result.rowcount == 1

    def public_cover_photo(self, event_id: uuid.UUID) -> uuid.UUID | None:
        """The cover, only while it is ready and in a public folder. Read afresh on every request."""
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT p.id FROM events e
                JOIN photos p ON p.id = e.cover_photo_id AND p.event_id = e.id
                JOIN folders fo ON fo.id = p.folder_id
                WHERE e.id = %s AND p.status = 'ready' AND fo.visibility = 'public'
                """,
                (event_id,),
            ).fetchone()
        return None if row is None else row[0]

    def add_folder(self, folder_id: uuid.UUID, event_id: uuid.UUID, name: str, visibility: str) -> None:
        try:
            with self._db.connection() as conn:
                conn.execute(
                    """
                    INSERT INTO folders (id, event_id, name, visibility, position)
                    SELECT %(id)s, %(event)s, %(name)s, %(visibility)s, coalesce(max(position), 0) + 1
                    FROM folders WHERE event_id = %(event)s
                    """,
                    {"id": folder_id, "event": event_id, "name": name, "visibility": visibility},
                )
        except UniqueViolation as error:
            raise ConflictError(_DUPLICATE_FOLDER) from error

    def find_folder(self, folder_id: uuid.UUID, owner_id: uuid.UUID) -> FolderRecord | None:
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(FolderRecord)) as cursor:
            cursor.execute(_FOLDER + "WHERE fo.id = %s AND e.owner_id = %s", (folder_id, owner_id))
            return cursor.fetchone()

    def find_folder_by_name(self, slug: str, name: str) -> FolderRecord | None:
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(FolderRecord)) as cursor:
            cursor.execute(_FOLDER + "WHERE e.slug = %s AND fo.name = %s", (slug, name))
            return cursor.fetchone()

    def list_folders(
        self, event_id: uuid.UUID, after: tuple[float, uuid.UUID] | None, limit: int
    ) -> list[FolderRecord]:
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(FolderRecord)) as cursor:
            cursor.execute(
                _FOLDER
                + """
                WHERE fo.event_id = %(event)s AND (
                    %(after_id)s::uuid IS NULL
                    OR (fo.position, fo.id) > (%(after_position)s::numeric, %(after_id)s::uuid))
                ORDER BY fo.position, fo.id LIMIT %(limit)s
                """,
                {
                    "event": event_id,
                    "after_position": after[0] if after else None,
                    "after_id": after[1] if after else None,
                    "limit": limit,
                },
            )
            return cursor.fetchall()

    def update_folder(self, folder_id: uuid.UUID, name: str | None, visibility: str | None) -> None:
        try:
            with self._db.connection() as conn:
                conn.execute(
                    """
                    UPDATE folders SET name = coalesce(%s, name), visibility = coalesce(%s, visibility)
                    WHERE id = %s
                    """,
                    (name, visibility, folder_id),
                )
        except UniqueViolation as error:
            raise ConflictError(_DUPLICATE_FOLDER) from error

    def delete_folder_if_empty(self, folder_id: uuid.UUID) -> bool:
        """Call inside a transaction: the row lock keeps an upload from landing in between."""
        with self._db.connection() as conn:
            conn.execute("SELECT 1 FROM folders WHERE id = %s FOR UPDATE", (folder_id,))
            result = conn.execute(
                """
                DELETE FROM folders fo WHERE fo.id = %s
                AND NOT EXISTS (SELECT 1 FROM photos p WHERE p.folder_id = fo.id)
                """,
                (folder_id,),
            )
        return result.rowcount == 1
