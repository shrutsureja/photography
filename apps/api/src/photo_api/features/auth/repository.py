import uuid
from datetime import datetime

from psycopg.errors import UniqueViolation
from psycopg.rows import class_row

from photo_api.core.errors import ConflictError
from photo_api.db.database import Database
from photo_api.features.auth.models import User, UserCredentials


class AuthRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def add_user(self, user_id: uuid.UUID, email: str, password_hash: str) -> None:
        try:
            with self._db.connection() as conn:
                conn.execute(
                    "INSERT INTO users (id, email, password_hash) VALUES (%s, %s, %s)",
                    (user_id, email, password_hash),
                )
        except UniqueViolation as error:
            raise ConflictError("An account with this email already exists.") from error

    def find_credentials(self, email: str) -> UserCredentials | None:
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(UserCredentials)) as cursor:
            cursor.execute("SELECT id, email, password_hash FROM users WHERE email = %s", (email,))
            return cursor.fetchone()

    def add_session(
        self, session_id: uuid.UUID, token_hash: str, user_id: uuid.UUID, expires_at: datetime
    ) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO sessions (id, token_hash, kind, user_id, expires_at)
                VALUES (%s, %s, 'user', %s, %s)
                """,
                (session_id, token_hash, user_id, expires_at),
            )

    def find_session_user(self, token_hash: str, now: datetime) -> User | None:
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(User)) as cursor:
            cursor.execute(
                """
                SELECT u.id, u.email FROM sessions s JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = %s AND s.kind = 'user' AND s.expires_at > %s
                """,
                (token_hash, now),
            )
            return cursor.fetchone()

    def delete_session(self, token_hash: str) -> None:
        with self._db.connection() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = %s AND kind = 'user'", (token_hash,))
