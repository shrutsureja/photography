from datetime import datetime, timedelta

from photo_api.db.database import Database


class PostgresRateLimitStore:
    def __init__(self, db: Database) -> None:
        self._db = db

    def hit(self, key: str, *, now: datetime, window: timedelta) -> int:
        with self._db.connection() as conn:
            row = conn.execute(
                """
                INSERT INTO rate_limits AS r (key, window_start, count) VALUES (%(key)s, %(now)s, 1)
                ON CONFLICT (key) DO UPDATE SET
                    window_start = CASE WHEN r.window_start <= %(cutoff)s
                                        THEN %(now)s ELSE r.window_start END,
                    count = CASE WHEN r.window_start <= %(cutoff)s THEN 1 ELSE r.count + 1 END
                RETURNING count
                """,
                {"key": key, "now": now, "cutoff": now - window},
            ).fetchone()
        assert row is not None
        return row[0]

    def undo(self, key: str) -> None:
        with self._db.connection() as conn:
            conn.execute("UPDATE rate_limits SET count = greatest(count - 1, 0) WHERE key = %s", (key,))
