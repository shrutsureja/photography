"""The worker's SQL for a photo and its faces."""

import uuid
from collections.abc import Sequence

from psycopg.rows import class_row
from psycopg.types.json import Jsonb

from photo_api.db.database import Database
from photo_api.features.photos.processing_models import FaceRow, ProcessedPhoto, ProcessingTarget


def vector_literal(embedding: Sequence[float]) -> str:
    """pgvector's text form, cast with `::halfvec(512)` in the statement."""
    return "[" + ",".join(f"{value:.8g}" for value in embedding) + "]"


class ProcessingRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def lock_event_of_photo(self, photo_id: uuid.UUID) -> bool | None:
        """Holds off a purge until commit. Returns whether the event was purged, None if gone."""
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT e.purged_at IS NOT NULL FROM events e
                WHERE e.id = (SELECT event_id FROM photos WHERE id = %s)
                FOR SHARE
                """,
                (photo_id,),
            ).fetchone()
        return None if row is None else row[0]

    def lock_target(self, photo_id: uuid.UUID) -> ProcessingTarget | None:
        with self._db.connection() as conn, conn.cursor(row_factory=class_row(ProcessingTarget)) as cursor:
            cursor.execute(
                """
                SELECT id, event_id, status, sha256, bytes_original, face_model
                FROM photos WHERE id = %s FOR UPDATE
                """,
                (photo_id,),
            )
            return cursor.fetchone()

    def mark_processing(self, photo_id: uuid.UUID) -> None:
        with self._db.connection() as conn:
            conn.execute(
                "UPDATE photos SET status = 'processing', error = NULL WHERE id = %s AND status <> 'ready'",
                (photo_id,),
            )

    def replace_faces(
        self, event_id: uuid.UUID, photo_id: uuid.UUID, model: str, faces: Sequence[FaceRow]
    ) -> None:
        with self._db.connection() as conn:
            conn.execute("DELETE FROM faces WHERE photo_id = %s", (photo_id,))
            with conn.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO faces (id, event_id, photo_id, model, embedding, bbox, det_score)
                    VALUES (%s, %s, %s, %s, %s::halfvec(512), %s::real[], %s)
                    """,
                    [
                        (
                            face.id,
                            event_id,
                            photo_id,
                            model,
                            vector_literal(face.embedding),
                            list(face.bbox),
                            face.score,
                        )
                        for face in faces
                    ],
                )

    def mark_ready(self, photo_id: uuid.UUID, result: ProcessedPhoto) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                UPDATE photos SET status = 'ready', error = NULL, width = %(width)s, height = %(height)s,
                    taken_at = %(taken_at)s, bytes_preview = %(bytes_preview)s,
                    bytes_thumb = %(bytes_thumb)s, crc_original = %(crc_original)s,
                    crc_preview = %(crc_preview)s, face_count = %(face_count)s,
                    face_model = %(face_model)s, timings = %(timings)s,
                    ready_at = coalesce(ready_at, now())
                WHERE id = %(id)s
                """,
                {
                    "id": photo_id,
                    "width": result.width,
                    "height": result.height,
                    "taken_at": result.taken_at,
                    "bytes_preview": result.bytes_preview,
                    "bytes_thumb": result.bytes_thumb,
                    "crc_original": result.crc_original,
                    "crc_preview": result.crc_preview,
                    "face_count": len(result.faces),
                    "face_model": result.face_model,
                    "timings": Jsonb(result.timings),
                },
            )

    def set_status(self, photo_id: uuid.UUID, status: str, error: str | None) -> None:
        """Never takes a ready photo away from guests; a failed re-index keeps the old faces."""
        with self._db.connection() as conn:
            conn.execute(
                "UPDATE photos SET status = %s, error = %s WHERE id = %s AND status <> 'ready'",
                (status, error, photo_id),
            )
