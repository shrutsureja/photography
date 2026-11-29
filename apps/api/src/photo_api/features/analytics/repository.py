import uuid

from psycopg.rows import class_row
from psycopg.types.json import Jsonb

from photo_api.core.ids import new_id
from photo_api.db.database import Database
from photo_api.features.analytics.models import (
    Actor,
    Cost,
    EventName,
    Funnel,
    Library,
    Matching,
    Percentiles,
    PhotoCount,
    Properties,
    Ratio,
    Rejections,
)


class AnalyticsRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def add(self, event_id: uuid.UUID, name: EventName, actor: Actor, properties: Properties) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO analytics_events (id, event_id, visitor_id, session_id, name, properties)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (new_id(), event_id, actor.visitor_id, actor.session_id, name, Jsonb(properties)),
            )

    def funnel(self, event_id: uuid.UUID) -> Funnel:
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(Funnel)) as cursor:
            cursor.execute(
                """
                SELECT
                  count(DISTINCT visitor_id) FILTER (WHERE name = 'link_opened') AS opened,
                  count(DISTINCT visitor_id) FILTER (WHERE name = 'guest_entered') AS entered,
                  count(DISTINCT visitor_id) FILTER (WHERE name = 'consent_given') AS consented,
                  count(DISTINCT visitor_id) FILTER (WHERE name = 'search_completed'
                      OR (name = 'selfie_rejected' AND properties->>'reason' <> 'consent_required'))
                      AS searched,
                  count(DISTINCT visitor_id) FILTER (WHERE name = 'search_completed'
                      AND (properties->>'matches')::int > 0) AS matched,
                  count(DISTINCT visitor_id) FILTER (WHERE name IN ('download_requested', 'zip_ready'))
                      AS downloaded
                FROM analytics_events WHERE event_id = %s
                """,
                (event_id,),
            )
            row = cursor.fetchone()
        assert row is not None
        return row

    def matching(self, event_id: uuid.UUID) -> Matching:
        params = {"event": event_id}
        with self._db.connection() as conn:
            searches = conn.execute(
                """
                SELECT count(*), count(*) FILTER (WHERE match_count = 0),
                       coalesce(sum(match_count), 0)::bigint,
                       percentile_cont(0.5) WITHIN GROUP (ORDER BY embed_ms + query_ms),
                       percentile_cont(0.95) WITHIN GROUP (ORDER BY embed_ms + query_ms),
                       percentile_cont(0.5) WITHIN GROUP (ORDER BY embed_ms),
                       percentile_cont(0.95) WITHIN GROUP (ORDER BY embed_ms),
                       percentile_cont(0.5) WITHIN GROUP (ORDER BY query_ms),
                       percentile_cont(0.95) WITHIN GROUP (ORDER BY query_ms)
                FROM searches WHERE event_id = %(event)s AND status = 'completed'
                """,
                params,
            ).fetchone()
            rejected_by_reason = conn.execute(
                """
                SELECT properties->>'reason', count(*) FROM analytics_events
                WHERE event_id = %(event)s AND name = 'selfie_rejected' GROUP BY 1
                """,
                params,
            ).fetchall()
            reasons: dict[str, int] = {row[0]: row[1] for row in rejected_by_reason}
            other = conn.execute(
                """
                SELECT
                  (SELECT count(*) FROM analytics_events
                    WHERE event_id = %(event)s AND name = 'match_rejected'),
                  (SELECT count(*) FROM match_feedback f JOIN searches s ON s.id = f.search_id
                    WHERE s.event_id = %(event)s AND f.verdict = 'missing_photos')
                """,
                params,
            ).fetchone()
        assert searches is not None
        assert other is not None
        completed, zero, shown = searches[0], searches[1], searches[2]
        rejections = Rejections(
            no_face=reasons.get("no_face", 0),
            multiple_faces=reasons.get("multiple_faces", 0),
            face_too_small=reasons.get("face_too_small", 0),
            unreadable=reasons.get("unreadable", 0),
            consent_required=reasons.get("consent_required", 0),
        )
        rejected = sum(reasons.values()) - rejections.consent_required
        return Matching(
            searches=completed,
            zero_match=Ratio(zero, completed),
            rejected=Ratio(rejected, rejected + completed),
            rejections=rejections,
            not_me=Ratio(other[0], shown),
            missing_photos_reports=other[1],
            search_ms=Percentiles(searches[3], searches[4]),
            embed_ms=Percentiles(searches[5], searches[6]),
            query_ms=Percentiles(searches[7], searches[8]),
        )

    def library(self, event_id: uuid.UUID) -> Library:
        with self._db.connection() as conn:
            with conn.cursor(row_factory=class_row(PhotoCount)) as cursor:
                cursor.execute(
                    """
                    SELECT p.status, fo.visibility, count(*) AS count
                    FROM photos p JOIN folders fo ON fo.id = p.folder_id
                    WHERE p.event_id = %s GROUP BY p.status, fo.visibility ORDER BY p.status, fo.visibility
                    """,
                    (event_id,),
                )
                photos = cursor.fetchall()
            totals = conn.execute(
                """
                SELECT (SELECT count(*) FROM faces WHERE event_id = %(event)s),
                       (SELECT count(*) FROM photos WHERE event_id = %(event)s AND status = 'ready')
                """,
                {"event": event_id},
            ).fetchone()
        assert totals is not None
        return Library(photos=photos, faces=totals[0], faces_per_photo=Ratio(totals[0], totals[1]))

    def cost(self, event_id: uuid.UUID) -> Cost:
        params = {"event": event_id}
        with self._db.connection() as conn:
            photos = conn.execute(
                """
                SELECT
                  coalesce(sum(bytes_original) FILTER (WHERE status <> 'pending_upload'), 0)::bigint,
                  coalesce(sum(bytes_preview), 0)::bigint,
                  coalesce(sum(bytes_thumb), 0)::bigint,
                  coalesce(sum(bytes_original + bytes_preview + bytes_thumb)
                           FILTER (WHERE status = 'ready'), 0)::bigint,
                  count(*) FILTER (WHERE status = 'ready'),
                  coalesce(sum((timings->>'cpu_s')::float) FILTER (WHERE status = 'ready'), 0),
                  count(*) FILTER (WHERE status = 'ready' AND timings ? 'cpu_s'),
                  percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM ready_at - uploaded_at)),
                  percentile_cont(0.95) WITHIN GROUP (ORDER BY extract(epoch FROM ready_at - uploaded_at))
                FROM photos WHERE event_id = %(event)s
                """,
                params,
            ).fetchone()
            # The table's size on disk covers every event, so it is divided by every event's rows.
            faces = conn.execute(
                "SELECT pg_total_relation_size('faces'), (SELECT count(*) FROM faces)"
            ).fetchone()
            downloads = conn.execute(
                """
                SELECT count(*), coalesce(sum((properties->>'bytes')::bigint), 0)::bigint
                FROM analytics_events WHERE event_id = %(event)s AND name = 'download_requested'
                """,
                params,
            ).fetchone()
        with self._db.connection() as conn:
            zips = conn.execute(
                """
                SELECT count(*) FILTER (WHERE name = 'zip_requested'),
                       count(*) FILTER (WHERE name = 'zip_ready'),
                       coalesce(sum((properties->>'bytes')::bigint)
                                FILTER (WHERE name = 'zip_ready'), 0)::bigint
                FROM analytics_events
                WHERE event_id = %(event)s AND name IN ('zip_requested', 'zip_ready')
                """,
                params,
            ).fetchone()
        assert zips is not None
        assert photos is not None
        assert faces is not None
        assert downloads is not None
        return Cost(
            bytes_original=photos[0],
            bytes_preview=photos[1],
            bytes_thumb=photos[2],
            bytes_per_photo=Ratio(photos[3], photos[4]),
            faces_table_bytes_per_row=Ratio(faces[0], faces[1]),
            cpu_seconds_per_photo=Ratio(round(photos[5], 4), photos[6]),
            upload_to_searchable_seconds=Percentiles(
                None if photos[7] is None else float(photos[7]),
                None if photos[8] is None else float(photos[8]),
            ),
            downloads=downloads[0],
            download_bytes=downloads[1],
            zip_requests=zips[0],
            zips_ready=zips[1],
            zip_bytes=zips[2],
        )
