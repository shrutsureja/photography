import uuid
from collections.abc import Sequence
from dataclasses import asdict
from datetime import datetime
from typing import Any, LiteralString  # Any: a jsonb value as the driver decodes it

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from photo_api.db.database import Database
from photo_api.features.downloads.models import DownloadRecord, DownloadStatus, Part

_SELECT: LiteralString = """
    SELECT id, event_id, session_id, quality, photo_ids, status, bytes, built_bytes, parts, expires_at
    FROM downloads
"""


def _record(row: dict[str, Any]) -> DownloadRecord:
    return DownloadRecord(
        id=row["id"],
        event_id=row["event_id"],
        session_id=row["session_id"],
        quality=row["quality"],
        photo_ids=row["photo_ids"],
        status=row["status"],
        bytes=row["bytes"],
        built_bytes=row["built_bytes"],
        parts=[Part(**part) for part in row["parts"]],
        expires_at=row["expires_at"],
    )


class DownloadRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def _fetch(self, query: LiteralString, params: Sequence[object]) -> list[DownloadRecord]:
        with self._db.connection() as conn, conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query, params)
            return [_record(row) for row in cursor.fetchall()]

    def add(
        self,
        download_id: uuid.UUID,
        event_id: uuid.UUID,
        session_id: uuid.UUID,
        quality: str,
        fingerprint: str,
        photo_ids: list[uuid.UUID],
        size: int,
    ) -> bool:
        """False when the session already has a build waiting or running."""
        with self._db.connection() as conn:
            result = conn.execute(
                """
                INSERT INTO downloads (id, event_id, session_id, quality, fingerprint, photo_ids, bytes,
                                       created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, clock_timestamp())
                ON CONFLICT (session_id) WHERE status IN ('queued', 'building') DO NOTHING
                """,
                (download_id, event_id, session_id, quality, fingerprint, photo_ids, size),
            )
        return result.rowcount == 1

    def find(self, download_id: uuid.UUID, *, lock: bool = False) -> DownloadRecord | None:
        suffix: LiteralString = " FOR UPDATE" if lock else ""
        found = self._fetch(_SELECT + "WHERE id = %s" + suffix, (download_id,))
        return found[0] if found else None

    def find_reusable(self, session_id: uuid.UUID, fingerprint: str, now: datetime) -> DownloadRecord | None:
        found = self._fetch(
            _SELECT
            + """
            WHERE session_id = %s AND fingerprint = %s AND status IN ('queued', 'building', 'ready')
              AND (expires_at IS NULL OR expires_at > %s)
            ORDER BY created_at DESC LIMIT 1
            """,
            (session_id, fingerprint, now),
        )
        return found[0] if found else None

    def find_active(self, session_id: uuid.UUID) -> DownloadRecord | None:
        found = self._fetch(
            _SELECT + "WHERE session_id = %s AND status IN ('queued', 'building')", (session_id,)
        )
        return found[0] if found else None

    def due_for_cleanup(self, now: datetime, limit: int) -> list[DownloadRecord]:
        """Past their time or without a session, and finished ones that still have files."""
        return self._fetch(
            _SELECT
            + """
            WHERE (status IN ('queued', 'building', 'ready') AND (session_id IS NULL OR expires_at <= %s))
               OR (status IN ('expired', 'failed') AND parts <> '[]'::jsonb)
            ORDER BY created_at LIMIT %s
            """,
            (now, limit),
        )

    def set_status(self, download_id: uuid.UUID, status: DownloadStatus) -> None:
        with self._db.connection() as conn:
            conn.execute("UPDATE downloads SET status = %s WHERE id = %s", (status, download_id))

    def start_build(self, download_id: uuid.UUID) -> None:
        with self._db.connection() as conn:
            conn.execute(
                "UPDATE downloads SET status = 'building', built_bytes = 0 WHERE id = %s", (download_id,)
            )

    def set_parts(self, download_id: uuid.UUID, parts: Sequence[Part]) -> None:
        with self._db.connection() as conn:
            conn.execute(
                "UPDATE downloads SET parts = %s WHERE id = %s",
                (Jsonb([asdict(part) for part in parts]), download_id),
            )

    def set_progress(self, download_id: uuid.UUID, built_bytes: int) -> None:
        with self._db.connection() as conn:
            conn.execute("UPDATE downloads SET built_bytes = %s WHERE id = %s", (built_bytes, download_id))

    def mark_ready(
        self, download_id: uuid.UUID, parts: Sequence[Part], ready_at: datetime, expires_at: datetime
    ) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                UPDATE downloads SET status = 'ready', parts = %s, bytes = %s, built_bytes = %s,
                                     ready_at = %s, expires_at = %s
                WHERE id = %s
                """,
                (
                    Jsonb([asdict(part) for part in parts]),
                    sum(part.bytes for part in parts),
                    sum(part.bytes for part in parts),
                    ready_at,
                    expires_at,
                    download_id,
                ),
            )

    def end_for_session(self, session_id: uuid.UUID) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                UPDATE downloads SET status = 'expired'
                WHERE session_id = %s AND status IN ('queued', 'building', 'ready')
                """,
                (session_id,),
            )
