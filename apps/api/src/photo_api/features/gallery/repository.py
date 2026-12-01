"""Every query that hands a photo to a guest. The access rules live here and in db/sql.py."""

import uuid
from datetime import datetime
from typing import LiteralString

from psycopg.rows import class_row

from photo_api.db.database import Database
from photo_api.db.sql import FOLDER_VISIBLE, NOT_REJECTED
from photo_api.features.gallery.models import DownloadCandidate, MatchRow, PhotoRow, ZipFile

# A photo of this event that is processed and in a folder the session may open.
_REACHABLE: LiteralString = " p.event_id = %(event)s AND p.status = 'ready' AND " + FOLDER_VISIBLE + " "

# One of this session's own results that it has not rejected.
_OWN: LiteralString = (
    """
    (EXISTS (
        SELECT 1 FROM search_matches m JOIN searches s ON s.id = m.search_id
        WHERE s.session_id = %(session)s AND m.photo_id = p.id AND m.shown)
     AND """
    + NOT_REJECTED
    + ")"
)


class GalleryRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def folder_is_visible(self, event_id: uuid.UUID, folder_id: uuid.UUID, *, unlocked: bool) -> bool:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM folders fo WHERE fo.id = %(folder)s AND fo.event_id = %(event)s AND "
                + FOLDER_VISIBLE,
                {"folder": folder_id, "event": event_id, "unlocked": unlocked},
            ).fetchone()
        return row is not None

    def browse(
        self,
        event_id: uuid.UUID,
        *,
        unlocked: bool,
        folder_id: uuid.UUID | None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[PhotoRow]:
        """Every reachable photo. Only call when the session may browse."""
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(PhotoRow)) as cursor:
            cursor.execute(
                """
                SELECT p.id, p.width, p.height, p.taken_at, coalesce(p.taken_at, p.created_at) AS sort_time
                FROM photos p JOIN folders fo ON fo.id = p.folder_id
                WHERE """
                + _REACHABLE
                + """
                  AND (%(folder)s::uuid IS NULL OR p.folder_id = %(folder)s)
                  AND (%(after_id)s::uuid IS NULL OR (coalesce(p.taken_at, p.created_at), p.id)
                       > (%(after_time)s::timestamptz, %(after_id)s::uuid))
                ORDER BY coalesce(p.taken_at, p.created_at), p.id LIMIT %(limit)s
                """,
                {
                    "event": event_id,
                    "unlocked": unlocked,
                    "folder": folder_id,
                    "after_time": after[0] if after else None,
                    "after_id": after[1] if after else None,
                    "limit": limit,
                },
            )
            return cursor.fetchall()

    def count_browse(self, event_id: uuid.UUID, *, unlocked: bool, folder_id: uuid.UUID | None) -> int:
        """How many photos `browse` can list, with the same access rule."""
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT count(*) FROM photos p JOIN folders fo ON fo.id = p.folder_id
                WHERE """
                + _REACHABLE
                + " AND (%(folder)s::uuid IS NULL OR p.folder_id = %(folder)s)",
                {"event": event_id, "unlocked": unlocked, "folder": folder_id},
            ).fetchone()
        return 0 if row is None else int(row[0])

    def count_matches(
        self, event_id: uuid.UUID, session_id: uuid.UUID, search_id: uuid.UUID, *, unlocked: bool
    ) -> int:
        """How many results `matches` can list, with the same access rule."""
        return len(self.matched_ids(event_id, session_id, search_id, unlocked=unlocked))

    def matches(
        self,
        event_id: uuid.UUID,
        session_id: uuid.UUID,
        search_id: uuid.UUID,
        *,
        unlocked: bool,
        after: tuple[float, uuid.UUID] | None,
        limit: int,
    ) -> list[MatchRow]:
        """One of this session's searches, filtered by what it may see now, not at search time."""
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(MatchRow)) as cursor:
            cursor.execute(
                """
                SELECT p.id, p.width, p.height, p.taken_at, m.distance
                FROM search_matches m
                JOIN searches s ON s.id = m.search_id
                JOIN photos p ON p.id = m.photo_id
                JOIN folders fo ON fo.id = p.folder_id
                WHERE m.search_id = %(search)s AND s.session_id = %(session)s AND m.shown AND """
                + _REACHABLE
                + " AND "
                + NOT_REJECTED
                + """
                  AND (%(after_id)s::uuid IS NULL
                       OR (m.distance, m.photo_id) > (%(after_distance)s::real, %(after_id)s::uuid))
                ORDER BY m.distance, m.photo_id LIMIT %(limit)s
                """,
                {
                    "event": event_id,
                    "session": session_id,
                    "search": search_id,
                    "unlocked": unlocked,
                    "after_distance": after[0] if after else None,
                    "after_id": after[1] if after else None,
                    "limit": limit,
                },
            )
            return cursor.fetchall()

    def find_downloadable(
        self,
        event_id: uuid.UUID,
        session_id: uuid.UUID,
        photo_id: uuid.UUID,
        *,
        unlocked: bool,
        can_browse: bool,
    ) -> DownloadCandidate | None:
        """None unless this session may see this photo."""
        with (
            self._db.connection() as conn,
            conn.cursor(row_factory=class_row(DownloadCandidate)) as cursor,
        ):
            cursor.execute(
                "SELECT p.id, p.filename, p.content_type, p.bytes_original, "
                + _OWN
                + """ AS own
                FROM photos p JOIN folders fo ON fo.id = p.folder_id
                WHERE p.id = %(photo)s AND """
                + _REACHABLE
                + " AND (%(can_browse)s OR "
                + _OWN
                + ")",
                {
                    "event": event_id,
                    "session": session_id,
                    "photo": photo_id,
                    "unlocked": unlocked,
                    "can_browse": can_browse,
                },
            )
            return cursor.fetchone()

    def zip_files(
        self,
        event_id: uuid.UUID,
        session_id: uuid.UUID,
        photo_ids: list[uuid.UUID],
        *,
        unlocked: bool,
        can_browse: bool,
    ) -> list[ZipFile]:
        """Those of the given photos this session may see, in capture order."""
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(ZipFile)) as cursor:
            cursor.execute(
                """
                SELECT p.id, p.filename, p.bytes_original, p.crc_original, p.bytes_preview, p.crc_preview,
                       p.taken_at
                FROM photos p JOIN folders fo ON fo.id = p.folder_id
                WHERE p.id = ANY(%(photos)s) AND """
                + _REACHABLE
                + " AND (%(can_browse)s OR "
                + _OWN
                + """)
                ORDER BY coalesce(p.taken_at, p.created_at), p.id
                """,
                {
                    "event": event_id,
                    "session": session_id,
                    "photos": photo_ids,
                    "unlocked": unlocked,
                    "can_browse": can_browse,
                },
            )
            return cursor.fetchall()

    def matched_ids(
        self, event_id: uuid.UUID, session_id: uuid.UUID, search_id: uuid.UUID, *, unlocked: bool
    ) -> list[uuid.UUID]:
        """Every result of one of the session's searches that it can see now."""
        with self._db.connection() as conn:
            rows = conn.execute(
                """
                SELECT p.id FROM search_matches m
                JOIN searches s ON s.id = m.search_id
                JOIN photos p ON p.id = m.photo_id
                JOIN folders fo ON fo.id = p.folder_id
                WHERE m.search_id = %(search)s AND s.session_id = %(session)s AND m.shown AND """
                + _REACHABLE
                + " AND "
                + NOT_REJECTED,
                {"event": event_id, "session": session_id, "search": search_id, "unlocked": unlocked},
            ).fetchall()
        return [row[0] for row in rows]
