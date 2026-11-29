"""SQL for the operator's commands, which act across owners."""

import uuid
from datetime import datetime

from psycopg.rows import class_row

from photo_api.db.database import Database
from photo_api.features.events.models import EventOverview, PurgeResult


class EventAdminRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def list_all(self) -> list[EventOverview]:
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(EventOverview)) as cursor:
            cursor.execute(
                """
                SELECT e.id, e.name, e.event_date, e.slug, e.status, u.email AS owner_email,
                       (SELECT count(*) FROM photos p
                         WHERE p.event_id = e.id AND p.status <> 'pending_upload') AS photo_count,
                       (SELECT count(*) FROM faces f WHERE f.event_id = e.id) AS face_count,
                       e.delete_after
                FROM events e JOIN users u ON u.id = e.owner_id
                ORDER BY e.event_date, e.created_at
                """
            )
            return cursor.fetchall()

    def slug_exists(self, slug: str) -> bool:
        with self._db.connection() as conn:
            return conn.execute("SELECT 1 FROM events WHERE slug = %s", (slug,)).fetchone() is not None

    def close_for_purge(self, slug: str, now: datetime) -> uuid.UUID | None:
        """Takes the event offline and locks its row, so no worker can add faces afterwards."""
        with self._db.connection() as conn:
            row = conn.execute(
                """
                UPDATE events
                SET purged_at = %s, status = 'draft', unlock_code_hash = NULL,
                    unlock_version = unlock_version + 1
                WHERE slug = %s
                RETURNING id
                """,
                (now, slug),
            ).fetchone()
        return row[0] if row else None

    def delete_personal_data(self, event_id: uuid.UUID) -> PurgeResult:
        params = {"event": event_id}
        with self._db.connection() as conn:
            faces = conn.execute("DELETE FROM faces WHERE event_id = %(event)s", params).rowcount
            # Guests go before their results. Deleting a guest cascades to their sessions, which waits for
            # a search that is being saved right now, so its matches are included below.
            # The anonymous search rows stay for the statistics.
            guests = conn.execute("DELETE FROM guests WHERE event_id = %(event)s", params).rowcount
            conn.execute(
                """
                DELETE FROM match_feedback f USING searches s
                WHERE f.search_id = s.id AND s.event_id = %(event)s
                """,
                params,
            )
            matches = conn.execute(
                """
                DELETE FROM search_matches m USING searches s
                WHERE m.search_id = s.id AND s.event_id = %(event)s
                """,
                params,
            ).rowcount
        return PurgeResult(faces=faces, guests=guests, matches=matches)
