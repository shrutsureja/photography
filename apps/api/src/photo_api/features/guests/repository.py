import uuid
from datetime import datetime

from psycopg.rows import class_row

from photo_api.core.ids import new_id
from photo_api.db.database import Database
from photo_api.features.guests.models import SessionRecord


class GuestRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def lock_published_event(self, event_id: uuid.UUID) -> bool:
        """Call inside a transaction: a purge cannot slip between this check and the new guest."""
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM events WHERE id = %s AND status = 'published' FOR SHARE", (event_id,)
            ).fetchone()
        return row is not None

    def save_guest(self, event_id: uuid.UUID, name: str, phone: str) -> tuple[uuid.UUID, bool]:
        """One guest row per phone and event. The flag says whether it already existed."""
        guest_id = new_id()
        with self._db.connection() as conn:
            inserted = conn.execute(
                """
                INSERT INTO guests (id, event_id, name, phone) VALUES (%s, %s, %s, %s)
                ON CONFLICT (event_id, phone) DO NOTHING
                """,
                (guest_id, event_id, name, phone),
            )
            if inserted.rowcount == 1:
                return guest_id, False
            row = conn.execute(
                "UPDATE guests SET name = %s WHERE event_id = %s AND phone = %s RETURNING id",
                (name, event_id, phone),
            ).fetchone()
        assert row is not None
        return row[0], True

    def add_session(
        self,
        session_id: uuid.UUID,
        token_hash: str,
        event_id: uuid.UUID,
        guest_id: uuid.UUID,
        guest_name: str,
        visitor_id: uuid.UUID,
        expires_at: datetime,
    ) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO sessions (id, token_hash, kind, event_id, guest_id, guest_name, visitor_id,
                                      expires_at)
                VALUES (%s, %s, 'guest', %s, %s, %s, %s, %s)
                """,
                (session_id, token_hash, event_id, guest_id, guest_name, visitor_id, expires_at),
            )

    def find_session(self, token_hash: str, event_id: uuid.UUID, now: datetime) -> SessionRecord | None:
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(SessionRecord)) as cursor:
            cursor.execute(
                """
                SELECT s.id, s.guest_id, s.guest_name, s.visitor_id, s.consent_version,
                       s.unlocked_at IS NOT NULL AND s.unlock_version IS NOT DISTINCT FROM e.unlock_version
                           AS unlocked
                FROM sessions s JOIN events e ON e.id = s.event_id
                WHERE s.token_hash = %s AND s.kind = 'guest' AND s.event_id = %s AND s.expires_at > %s
                """,
                (token_hash, event_id, now),
            )
            return cursor.fetchone()

    def find_session_by_id(self, session_id: uuid.UUID, now: datetime) -> tuple[str, SessionRecord] | None:
        """The event's slug and the session, while it has not expired."""
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT e.slug, s.id, s.guest_id, s.guest_name, s.visitor_id, s.consent_version,
                       s.unlocked_at IS NOT NULL AND s.unlock_version IS NOT DISTINCT FROM e.unlock_version
                FROM sessions s JOIN events e ON e.id = s.event_id
                WHERE s.id = %s AND s.kind = 'guest' AND s.expires_at > %s
                """,
                (session_id, now),
            ).fetchone()
        return None if row is None else (row[0], SessionRecord(*row[1:]))

    def give_consent(self, session_id: uuid.UUID, guest_id: uuid.UUID, version: str, now: datetime) -> None:
        with self._db.connection() as conn:
            conn.execute(
                "UPDATE sessions SET consent_version = %s, consented_at = %s WHERE id = %s",
                (version, now, session_id),
            )
            conn.execute(
                "UPDATE guests SET consent_version = %s, consented_at = %s WHERE id = %s",
                (version, now, guest_id),
            )

    def withdraw_consent(self, session_id: uuid.UUID, guest_id: uuid.UUID) -> None:
        """The guest row keeps the newest consent any other session of theirs still holds."""
        with self._db.connection() as conn:
            conn.execute(
                "UPDATE sessions SET consent_version = NULL, consented_at = NULL WHERE id = %s",
                (session_id,),
            )
            conn.execute(
                """
                UPDATE guests g SET (consent_version, consented_at) = (
                    SELECT s.consent_version, s.consented_at FROM sessions s
                    WHERE s.guest_id = g.id AND s.consent_version IS NOT NULL
                    ORDER BY s.consented_at DESC LIMIT 1)
                WHERE g.id = %s
                """,
                (guest_id,),
            )

    def unlock(self, session_id: uuid.UUID, version: int, now: datetime) -> None:
        with self._db.connection() as conn:
            conn.execute(
                "UPDATE sessions SET unlocked_at = %s, unlock_version = %s WHERE id = %s",
                (now, version, session_id),
            )
