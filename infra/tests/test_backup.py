"""The decisions backup.py makes without a database or a bucket."""

import unittest
from datetime import UTC, datetime, timedelta

from backup import ALWAYS_KEEP, expired, new_key, seconds_until, taken_at, with_database

PREFIX = "backups/db/"
NOW = datetime(2026, 12, 20, 21, 0, tzinfo=UTC)


def key(days_ago: int) -> str:
    return new_key(PREFIX, NOW - timedelta(days=days_ago))


class RetentionTest(unittest.TestCase):
    def test_removes_only_dumps_past_the_retention(self) -> None:
        old, edge = key(15), key(14)
        recent = [key(days) for days in range(ALWAYS_KEEP)]
        self.assertEqual(expired([*recent, old, edge], PREFIX, NOW, 14), [old])

    def test_keeps_the_newest_few_however_old(self) -> None:
        stale = [key(days) for days in range(60, 60 + ALWAYS_KEEP)]
        after_a_rebuild = key(0)
        self.assertEqual(expired([*stale, after_a_rebuild], PREFIX, NOW, 14), [stale[-1]])

    def test_never_touches_objects_it_did_not_make(self) -> None:
        foreign = ["backups/db/notes.txt", "backups/db/manual.dump", "events/a/b/original"]
        ours = [key(days) for days in range(ALWAYS_KEEP + 1)]
        self.assertEqual(expired([*foreign, *ours], PREFIX, NOW, 0), [ours[-1]])

    def test_keys_are_unguessable_and_carry_their_time(self) -> None:
        self.assertNotEqual(key(0), key(0))
        self.assertEqual(taken_at(key(3), PREFIX), NOW - timedelta(days=3))


class ScheduleTest(unittest.TestCase):
    def test_waits_for_the_next_occurrence_of_the_hour(self) -> None:
        self.assertEqual(seconds_until(22, NOW), 3600)
        self.assertEqual(seconds_until(21, NOW), 24 * 3600)


class RestoreTargetTest(unittest.TestCase):
    def test_changes_only_the_database_name(self) -> None:
        url = "postgresql://user:pw@host:5432/photo?sslmode=require"
        self.assertEqual(with_database(url, "copy"), "postgresql://user:pw@host:5432/copy?sslmode=require")


if __name__ == "__main__":
    unittest.main()
