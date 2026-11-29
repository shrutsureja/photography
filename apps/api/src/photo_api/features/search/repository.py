import uuid
from collections.abc import Sequence

from psycopg.rows import class_row

from photo_api.core.ids import new_id
from photo_api.db.database import Database
from photo_api.db.sql import FOLDER_VISIBLE, NOT_REJECTED
from photo_api.features.search.models import COMPLETED, Candidate, SearchRecord, Verdict


class SearchRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def scan(
        self,
        event_id: uuid.UUID,
        model: str,
        embedding: Sequence[float],
        *,
        unlocked: bool,
        ceiling: float,
    ) -> list[Candidate]:
        """Exact search: the best distance of every reachable photo within the ceiling.

        No index and no LIMIT on faces, because one person can be in thousands of photos.
        The embedding is a query parameter only; it is never stored.
        """
        vector = "[" + ",".join(f"{value:.8g}" for value in embedding) + "]"
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(Candidate)) as cursor:
            cursor.execute(
                """
                SELECT photo_id, distance FROM (
                    SELECT f.photo_id, min(f.embedding <=> %(embedding)s::halfvec(512))::real AS distance
                    FROM faces f
                    JOIN photos p ON p.id = f.photo_id
                    JOIN folders fo ON fo.id = p.folder_id
                    WHERE f.event_id = %(event)s AND f.model = %(model)s AND p.status = 'ready'
                      AND """
                + FOLDER_VISIBLE
                + """
                    GROUP BY f.photo_id
                ) best
                WHERE distance <= %(ceiling)s::real
                ORDER BY distance, photo_id
                """,
                {
                    "embedding": vector,
                    "event": event_id,
                    "model": model,
                    "unlocked": unlocked,
                    "ceiling": ceiling,
                },
            )
            return cursor.fetchall()

    def session_still_consents(self, session_id: uuid.UUID, version: str) -> bool:
        """Call inside a transaction: it holds off an erasure until the search is saved."""
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT consent_version FROM sessions WHERE id = %s FOR UPDATE", (session_id,)
            ).fetchone()
        return row is not None and row[0] == version

    def add(self, search: SearchRecord) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO searches (id, event_id, session_id, guest_id, status, match_count,
                                      best_distance, embed_ms, query_ms, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, clock_timestamp())
                """,
                (
                    search.id,
                    search.event_id,
                    search.session_id,
                    search.guest_id,
                    search.status,
                    search.match_count,
                    search.best_distance,
                    search.embed_ms,
                    search.query_ms,
                ),
            )

    def add_matches(self, search_id: uuid.UUID, candidates: Sequence[Candidate], threshold: float) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO search_matches (search_id, photo_id, distance, shown)
                SELECT %(search)s, c.photo_id, c.distance, c.distance <= %(threshold)s::real
                FROM unnest(%(photos)s::uuid[], %(distances)s::real[]) AS c (photo_id, distance)
                """,
                {
                    "search": search_id,
                    "threshold": threshold,
                    "photos": [c.photo_id for c in candidates],
                    "distances": [c.distance for c in candidates],
                },
            )

    def count_shown(self, search_id: uuid.UUID, session_id: uuid.UUID) -> int:
        """The results the session will actually see: photos it rejected earlier are not counted."""
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT count(*) FROM search_matches m JOIN photos p ON p.id = m.photo_id
                WHERE m.search_id = %(search)s AND m.shown AND """
                + NOT_REJECTED,
                {"search": search_id, "session": session_id},
            ).fetchone()
        assert row is not None
        return row[0]

    def set_match_count(self, search_id: uuid.UUID, count: int) -> None:
        with self._db.connection() as conn:
            conn.execute("UPDATE searches SET match_count = %s WHERE id = %s", (count, search_id))

    def is_completed_search_of(self, search_id: uuid.UUID, session_id: uuid.UUID) -> bool:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM searches WHERE id = %s AND session_id = %s AND status = %s",
                (search_id, session_id, COMPLETED),
            ).fetchone()
        return row is not None

    def latest_search_id(self, session_id: uuid.UUID) -> uuid.UUID | None:
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT id FROM searches WHERE session_id = %s AND status = %s
                ORDER BY created_at DESC, id LIMIT 1
                """,
                (session_id, COMPLETED),
            ).fetchone()
        return row[0] if row else None

    def shown_distance(self, search_id: uuid.UUID, photo_id: uuid.UUID, *, unlocked: bool) -> float | None:
        """The distance of one result the session can currently see."""
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT m.distance FROM search_matches m
                JOIN photos p ON p.id = m.photo_id
                JOIN folders fo ON fo.id = p.folder_id
                WHERE m.search_id = %(search)s AND m.photo_id = %(photo)s AND m.shown AND """
                + FOLDER_VISIBLE,
                {"search": search_id, "photo": photo_id, "unlocked": unlocked},
            ).fetchone()
        return row[0] if row else None

    def add_feedback(self, search_id: uuid.UUID, photo_id: uuid.UUID | None, verdict: Verdict) -> bool:
        """False when the same feedback was already given."""
        with self._db.connection() as conn:
            result = conn.execute(
                """
                INSERT INTO match_feedback (id, search_id, photo_id, verdict) VALUES (%s, %s, %s, %s)
                ON CONFLICT (search_id, photo_id, verdict) DO NOTHING
                """,
                (new_id(), search_id, photo_id, verdict),
            )
        return result.rowcount == 1

    def erase(self, session_id: uuid.UUID) -> None:
        with self._db.connection() as conn:
            conn.execute("DELETE FROM searches WHERE session_id = %s", (session_id,))
