"""The job queue, in Postgres."""

import uuid
from datetime import timedelta

from psycopg.rows import class_row

from photo_api.core.ids import new_id
from photo_api.db.database import Database
from photo_api.worker.models import ClaimedJob


class JobRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def enqueue_processing(self, photo_id: uuid.UUID) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO jobs (id, kind, photo_id) VALUES (%s, 'process_photo', %s)
                ON CONFLICT (kind, photo_id) WHERE status IN ('queued', 'running') DO NOTHING
                """,
                (new_id(), photo_id),
            )

    def claim(self, lease: timedelta) -> ClaimedJob | None:
        """The oldest runnable job, including one whose worker stopped renewing its lease."""
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(ClaimedJob)) as cursor:
            cursor.execute(
                """
                UPDATE jobs SET status = 'running', attempts = attempts + 1, lease_until = now() + %s
                WHERE id = (
                    SELECT id FROM jobs
                    WHERE (status = 'queued' AND run_after <= now())
                       OR (status = 'running' AND lease_until < now())
                    ORDER BY run_after, created_at
                    FOR UPDATE SKIP LOCKED LIMIT 1)
                RETURNING id, photo_id, attempts
                """,
                (lease,),
            )
            return cursor.fetchone()

    def lock_if_owned(self, job: ClaimedJob) -> bool:
        """Call inside a transaction. False means another worker has claimed the job since."""
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM jobs WHERE id = %s AND status = 'running' AND attempts = %s FOR UPDATE",
                (job.id, job.attempts),
            ).fetchone()
        return row is not None

    def finish(self, job: ClaimedJob) -> None:
        self._close(job, "done", None)

    def give_up(self, job: ClaimedJob, error: str) -> None:
        self._close(job, "failed", error)

    def retry_later(self, job: ClaimedJob, delay: timedelta, error: str) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                UPDATE jobs SET status = 'queued', run_after = now() + %s, lease_until = NULL, last_error = %s
                WHERE id = %s
                """,
                (delay, error, job.id),
            )

    def _close(self, job: ClaimedJob, status: str, error: str | None) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                UPDATE jobs SET status = %s, last_error = %s, lease_until = NULL, finished_at = now()
                WHERE id = %s
                """,
                (status, error, job.id),
            )
