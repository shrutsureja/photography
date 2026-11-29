from photo_api.core.jobs import JobKind
from photo_api.db.database import Database
from photo_api.features.ops.models import QueueDepth, QueueStatus, SearchTimes


class OpsRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def queue_status(self) -> QueueStatus:
        with self._db.connection() as conn:
            depths = {
                row[0]: (row[1], row[2])
                for row in conn.execute(
                    """
                    SELECT kind, count(*) FILTER (WHERE status = 'queued'),
                           count(*) FILTER (WHERE status = 'running')
                    FROM jobs WHERE status IN ('queued', 'running') GROUP BY kind
                    """
                ).fetchall()
            }
            totals = conn.execute(
                """
                SELECT
                  (SELECT floor(extract(epoch FROM now() - min(created_at)))::bigint
                     FROM jobs WHERE status IN ('queued', 'running')),
                  (SELECT count(*) FROM jobs
                    WHERE status = 'failed' AND finished_at > now() - interval '1 hour')
                """
            ).fetchone()
            times = conn.execute(
                """
                SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY embed_ms + query_ms),
                       percentile_cont(0.95) WITHIN GROUP (ORDER BY embed_ms + query_ms)
                FROM searches WHERE status = 'completed' AND created_at > now() - interval '1 hour'
                """
            ).fetchone()
        assert totals is not None
        assert times is not None
        return QueueStatus(
            queues=[QueueDepth(kind, *depths.get(kind, (0, 0))) for kind in JobKind],
            oldest_job_age_seconds=totals[0],
            failures_last_hour=totals[1],
            search_ms=SearchTimes(times[0], times[1]),
        )
