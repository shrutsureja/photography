import shutil
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg
import pytest

from photo_api.db import migrate
from photo_api.db.migrate import MigrationError


@pytest.fixture
def directory(tmp_path: Path) -> Path:
    target = tmp_path / "migrations"
    shutil.copytree(migrate.DEFAULT_DIRECTORY, target)
    return target


def _tables(url: str) -> set[str]:
    with psycopg.connect(url) as conn:
        rows = conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'").fetchall()
    return {row[0] for row in rows}


def test_up_applies_once(empty_database: Callable[[], str], directory: Path) -> None:
    url = empty_database()
    assert [s.applied_at for s in migrate.status(url, directory)] == [None, None]

    assert migrate.up(url, directory) == ["0001_initial.sql", "0002_event_cover.sql"]
    assert migrate.up(url, directory) == []

    assert all(state.applied_at for state in migrate.status(url, directory))
    assert {"users", "events", "photos", "faces", "jobs", "rate_limits"} <= _tables(url)


def test_a_changed_file_is_refused(empty_database: Callable[[], str], directory: Path) -> None:
    url = empty_database()
    migrate.up(url, directory)
    first = directory / "0001_initial.sql"
    first.write_text(first.read_text() + "\n-- edited\n")
    (directory / "0003_more.sql").write_text("CREATE TABLE more (id int);")

    with pytest.raises(MigrationError, match="changed after it was applied"):
        migrate.up(url, directory)
    assert "more" not in _tables(url)


def test_a_missing_file_is_refused(empty_database: Callable[[], str], directory: Path) -> None:
    url = empty_database()
    migrate.up(url, directory)
    (directory / "0001_initial.sql").unlink()

    with pytest.raises(MigrationError, match="file is missing"):
        migrate.status(url, directory)


def test_a_lower_number_added_late_is_refused(empty_database: Callable[[], str], directory: Path) -> None:
    url = empty_database()
    (directory / "0010_later.sql").write_text("CREATE TABLE later (id int);")
    migrate.up(url, directory)
    (directory / "0003_late.sql").write_text("CREATE TABLE late (id int);")

    with pytest.raises(MigrationError, match="Renumber"):
        migrate.up(url, directory)


def test_a_failing_migration_leaves_nothing(empty_database: Callable[[], str], directory: Path) -> None:
    url = empty_database()
    (directory / "0003_broken.sql").write_text("CREATE TABLE half (id int); SELECT nonsense;")

    with pytest.raises(psycopg.Error):
        migrate.up(url, directory)

    assert "half" not in _tables(url)
    assert [s.applied_at is None for s in migrate.status(url, directory)] == [False, False, True]


def test_two_runners_apply_each_file_once(empty_database: Callable[[], str], directory: Path) -> None:
    url = empty_database()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(migrate.up, url, directory) for _ in range(2)]
        results = [future.result() for future in futures]

    # The runners may split the files between them, but each file is applied by exactly one.
    assert sorted(name for applied in results for name in applied) == [
        "0001_initial.sql",
        "0002_event_cover.sql",
    ]


@pytest.mark.parametrize("name", ["1_short.sql", "0001_second.sql"])
def test_bad_file_names_are_refused(directory: Path, name: str) -> None:
    (directory / name).write_text("SELECT 1;")

    with pytest.raises(MigrationError):
        migrate.load_migrations(directory)


def test_there_is_no_approximate_vector_index(database_url: str) -> None:
    """The spike's HNSW index returned 40 of 1,500 matches. Search must stay an exact scan."""
    with psycopg.connect(database_url) as conn:
        rows = conn.execute("SELECT indexdef FROM pg_indexes WHERE schemaname = 'public'").fetchall()

    assert not [row[0] for row in rows if "hnsw" in row[0].lower() or "ivfflat" in row[0].lower()]


def test_every_foreign_key_has_an_index(database_url: str) -> None:
    with psycopg.connect(database_url) as conn:
        rows = conn.execute(
            """
            SELECT c.conrelid::regclass::text, c.conname FROM pg_constraint c
            WHERE c.contype = 'f' AND NOT EXISTS (
                SELECT 1 FROM pg_index i
                WHERE i.indrelid = c.conrelid AND i.indpred IS NULL
                  AND (i.indkey::int2[])[0] = c.conkey[1])
            """
        ).fetchall()

    assert rows == []
