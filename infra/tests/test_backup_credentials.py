"""A failing Postgres tool must not put the database password in arguments, errors or logs."""

import os
import tempfile
import traceback
import unittest
from collections.abc import Callable, Iterator
from pathlib import Path
from unittest.mock import patch

from backup import Settings, back_up, restore

SECRET = "s3cret"
# Percent-encoded in the URL, as a password with a special character has to be.
PASSWORD = f"{SECRET}/word"
ENCODED = f"{SECRET}%2Fword"
# Stands in for pg_dump and psql: records what it was given, then fails.
FAKE_TOOL = '#!/bin/sh\nprintf "%s\\n" "$*" "$PGPASSWORD" >"$SEEN"\nexit 1\n'


class Body:
    def iter_chunks(self, _size: int) -> Iterator[bytes]:
        yield b"dump"


class Bucket:
    def get_object(self, **_kwargs: str) -> dict[str, Body]:
        return {"Body": Body()}


def settings(url: str) -> Settings:
    return Settings(database_url=url, bucket="b", prefix="backups/db/", keep_days=14, hour_utc=21)


class CredentialsTest(unittest.TestCase):
    def failure_of(self, action: Callable[[], object]) -> tuple[str, list[str]]:
        """Runs the action against failing tools: the full traceback, and what the tool received."""
        with tempfile.TemporaryDirectory() as folder:
            for tool in ("pg_dump", "psql"):
                path = Path(folder, tool)
                path.write_text(FAKE_TOOL)
                path.chmod(0o755)
            seen = Path(folder, "seen")
            environment = {"PATH": f"{folder}{os.pathsep}{os.environ['PATH']}", "SEEN": str(seen)}
            with patch.dict(os.environ, environment), self.assertRaises(Exception) as failure:
                action()
            received = seen.read_text().splitlines() if seen.exists() else []
        return "".join(traceback.format_exception(failure.exception)), received

    def check_hidden(self, action: Callable[[], object]) -> None:
        report, (arguments, password) = self.failure_of(action)
        self.assertNotIn(SECRET, report)
        self.assertNotIn(SECRET, arguments)
        self.assertEqual(password, PASSWORD)

    def test_a_failed_dump_hides_the_password(self) -> None:
        url = f"postgresql://photo:{ENCODED}@db:5432/photo"
        self.check_hidden(lambda: back_up(Bucket(), settings(url)))

    def test_a_failed_restore_hides_the_password(self) -> None:
        url = f"postgresql://photo:{ENCODED}@db:5432/photo"
        self.check_hidden(lambda: restore(Bucket(), settings(url), "backups/db/some.dump", "copy"))

    def test_a_password_in_the_query_is_hidden_too(self) -> None:
        url = f"postgresql://photo@db:5432/photo?sslmode=require&password={ENCODED}"
        self.check_hidden(lambda: back_up(Bucket(), settings(url)))

    def test_an_unreadable_url_is_refused_without_repeating_it(self) -> None:
        for character in "/?#":
            with self.subTest(character=character):
                url = f"postgresql://photo:{SECRET}{character}word@db:5432/photo"
                report, received = self.failure_of(lambda: back_up(Bucket(), settings(url)))
                self.assertNotIn(SECRET, report)
                self.assertEqual(received, [], "the tool must not run with an unreadable URL")


if __name__ == "__main__":
    unittest.main()
