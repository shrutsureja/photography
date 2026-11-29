import io
import sys

import psycopg
import pytest

from photo_api import cli


@pytest.fixture(autouse=True)
def environment(database_url: str, monkeypatch: pytest.MonkeyPatch, tmp_path: str) -> None:
    monkeypatch.chdir(tmp_path)  # no stray .env
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("STORAGE_BUCKET", "photos")


def _pipe(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))


def test_user_create_reads_the_password_from_stdin(
    database_url: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _pipe(monkeypatch, "correct horse battery\n")

    assert cli.main(["user", "create", "--email", " Pat@Example.com ", "--password-stdin"]) == 0

    with psycopg.connect(database_url) as conn:
        row = conn.execute("SELECT email, password_hash FROM users").fetchone()
    assert row is not None
    assert row[0] == "pat@example.com"
    assert row[1].startswith("$argon2")
    assert "correct horse" not in capsys.readouterr().out


def test_there_is_no_password_argument(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        cli.main(["user", "create", "--email", "pat@example.com", "--password", "correct horse battery"])

    assert "unrecognized arguments" in capsys.readouterr().err


def test_duplicate_and_short_passwords_fail(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = ["user", "create", "--email", "pat@example.com"]
    _pipe(monkeypatch, "short\n")
    assert cli.main(arguments) == 1
    _pipe(monkeypatch, "correct horse battery\n")
    assert cli.main(arguments) == 0
    _pipe(monkeypatch, "correct horse battery\n")
    assert cli.main(arguments) == 1

    assert "already exists" in capsys.readouterr().err


def test_migrate_and_event_commands_run(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["migrate", "up"]) == 0
    assert cli.main(["migrate", "status"]) == 0
    assert cli.main(["event", "list"]) == 0
    assert cli.main(["event", "purge", "no-such-slug", "--yes"]) == 1

    out = capsys.readouterr()
    assert "nothing to apply" in out.out
    assert "no events" in out.out
    assert "No event has that slug" in out.err
