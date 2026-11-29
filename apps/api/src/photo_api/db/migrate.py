"""Applies migrations/NNNN_name.sql in order, one transaction each, under an advisory lock."""

import hashlib
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import psycopg

from photo_api.db.database import Conn

# apps/api/migrations, both in a checkout and in the image (the package is installed editable).
DEFAULT_DIRECTORY = Path(__file__).resolve().parents[3] / "migrations"

_FILE_NAME = re.compile(r"^(\d{4})_[a-z0-9_]+\.sql$")
# Any constant works; it only has to be the same for every runner against one database.
_LOCK_KEY = 704_112_001


class MigrationError(Exception):
    pass


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    sql: bytes

    @property
    def checksum(self) -> str:
        return hashlib.sha256(self.sql).hexdigest()


@dataclass(frozen=True)
class MigrationState:
    version: int
    name: str
    applied_at: datetime | None


@dataclass(frozen=True)
class _Applied:
    checksum: str
    applied_at: datetime


def load_migrations(directory: Path = DEFAULT_DIRECTORY) -> list[Migration]:
    if not directory.is_dir():
        raise MigrationError(f"Migrations directory not found: {directory}")
    migrations: dict[int, Migration] = {}
    for path in sorted(directory.glob("*.sql")):
        match = _FILE_NAME.match(path.name)
        if not match:
            raise MigrationError(f"{path.name} is not named NNNN_name.sql")
        version = int(match.group(1))
        if version in migrations:
            raise MigrationError(f"Two migrations are numbered {version:04d}")
        migrations[version] = Migration(version, path.name, path.read_bytes())
    return [migrations[version] for version in sorted(migrations)]


def _read_applied(conn: Conn) -> dict[int, _Applied]:
    exists = conn.execute("SELECT to_regclass('schema_migrations') IS NOT NULL").fetchone()
    if exists is None or not exists[0]:
        return {}
    rows = conn.execute("SELECT version, checksum, applied_at FROM schema_migrations").fetchall()
    return {row[0]: _Applied(row[1], row[2]) for row in rows}


def _verify(applied: Mapping[int, _Applied], migrations: list[Migration]) -> None:
    by_version = {migration.version: migration for migration in migrations}
    for version, record in applied.items():
        migration = by_version.get(version)
        if migration is None:
            raise MigrationError(f"Migration {version:04d} is applied but its file is missing")
        if migration.checksum != record.checksum:
            raise MigrationError(
                f"{migration.name} changed after it was applied. Restore it and add a new migration."
            )
    newest = max(applied, default=0)
    late = [m.name for m in migrations if m.version < newest and m.version not in applied]
    if late:
        raise MigrationError(f"{late[0]} is numbered below an applied migration. Renumber it.")


def status(url: str, directory: Path = DEFAULT_DIRECTORY) -> list[MigrationState]:
    migrations = load_migrations(directory)
    with psycopg.connect(url, autocommit=True, prepare_threshold=None) as conn:
        applied = _read_applied(conn)
    _verify(applied, migrations)
    return [
        MigrationState(m.version, m.name, applied[m.version].applied_at if m.version in applied else None)
        for m in migrations
    ]


def _apply_next(conn: Conn, migrations: list[Migration]) -> Migration | None:
    with conn.transaction():
        # Transaction-scoped, so it also holds behind a pooler and releases on any failure.
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (_LOCK_KEY,))
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version    integer PRIMARY KEY,
                checksum   text NOT NULL,
                applied_at timestamptz NOT NULL DEFAULT now()
            )
            """
        )
        applied = _read_applied(conn)
        _verify(applied, migrations)
        pending = next((m for m in migrations if m.version not in applied), None)
        if pending is None:
            return None
        conn.execute(pending.sql)
        conn.execute(
            "INSERT INTO schema_migrations (version, checksum) VALUES (%s, %s)",
            (pending.version, pending.checksum),
        )
        return pending


def up(url: str, directory: Path = DEFAULT_DIRECTORY) -> list[str]:
    """Applies every pending migration and returns the names applied."""
    migrations = load_migrations(directory)
    done: list[str] = []
    with psycopg.connect(url, autocommit=True, prepare_threshold=None) as conn:
        while (applied := _apply_next(conn, migrations)) is not None:
            done.append(applied.name)
    return done
