"""`process_photo`: thumbnail, preview, dimensions and faces. Running it twice changes nothing."""

import hashlib
import logging
import time
import uuid
import zlib
from dataclasses import replace

from photo_api.core.imaging import (
    PHOTO_MAX_PIXELS,
    DecodedImage,
    ImageTooLargeError,
    ImageUnreadableError,
    decode_image,
    encode_jpeg,
    encode_webp,
)
from photo_api.core.log_context import note_event
from photo_api.core.object_keys import Variant, object_key
from photo_api.core.ports import FaceEngine, ObjectNotFoundError, Storage, StorageError, Transactor
from photo_api.features.photos.models import FailureReason, PhotoStatus
from photo_api.features.photos.processing_models import FaceRow, ProcessedPhoto, ProcessingTarget
from photo_api.features.photos.processing_repository import ProcessingRepository
from photo_api.logs import describe_error
from photo_api.worker.models import ClaimedJob
from photo_api.worker.repository import JobRepository
from photo_api.worker.timing import MAX_ATTEMPTS, RETRY_DELAY

_log = logging.getLogger(__name__)

# The preview is also what "phone size" downloads give, so it is a JPEG people can share.
PREVIEW_SIDE = 2048
THUMB_SIDE = 480
_PREVIEW_QUALITY = 85
_THUMB_QUALITY = 78
_CACHE_CONTROL = "private, max-age=21600"


class _ProcessingError(Exception):
    def __init__(self, reason: FailureReason) -> None:
        super().__init__(reason)
        self.reason = reason


def face_id(photo_id: uuid.UUID, model: str, index: int) -> uuid.UUID:
    """The same photo and model always give the same ids, so a repeat writes the same rows."""
    return uuid.uuid5(photo_id, f"{model}:{index}")


class PhotoProcessor:
    def __init__(
        self,
        photos: ProcessingRepository,
        jobs: JobRepository,
        storage: Storage,
        engine: FaceEngine,
        transactor: Transactor,
        *,
        decode_side: int,
    ) -> None:
        self._photos = photos
        self._jobs = jobs
        self._storage = storage
        self._engine = engine
        self._transactor = transactor
        # Large enough for both the preview and the face detector.
        self._decode_side = max(decode_side, PREVIEW_SIDE)

    def run(self, job: ClaimedJob) -> None:
        if job.attempts > MAX_ATTEMPTS:
            # Every earlier claim ran out without an outcome, as when a photo kills the process.
            self._record_failure(job, FailureReason.INTERRUPTED)
            return
        target = self._start(job)
        if target is None:
            return
        note_event(target.event_id)
        try:
            result = self._process(target)
        except _ProcessingError as failure:
            _log.warning("photo %s: %s", target.id, failure.reason)
            self._record_failure(job, failure.reason)
        except Exception as error:
            # Anything else must not stop the worker; the job is retried and then marked failed.
            _log.error("photo %s: %s", target.id, describe_error(error))
            self._record_failure(job, FailureReason.PROCESSING_ERROR)
        else:
            self._save(job, target, result)

    def _start(self, job: ClaimedJob) -> ProcessingTarget | None:
        with self._transactor.transaction():
            purged = self._photos.lock_event_of_photo(job.subject_id)
            target = self._photos.lock_target(job.subject_id)
            if purged is None or target is None or not self._jobs.lock_if_owned(job):
                return None
            done = target.status == PhotoStatus.READY and (
                purged or target.face_model == self._engine.model_name
            )
            if done or target.status == PhotoStatus.PENDING_UPLOAD:
                self._jobs.finish(job)
                return None
            self._photos.mark_processing(target.id)
        return target

    def _process(self, target: ProcessingTarget) -> ProcessedPhoto:
        cpu_started = time.process_time()
        data = self._read_original(target)

        started = time.perf_counter()
        decoded = self._decode(data)
        decoded_at = time.perf_counter()
        preview = encode_jpeg(decoded.image, max_side=PREVIEW_SIDE, quality=_PREVIEW_QUALITY)
        thumb = encode_webp(decoded.image, max_side=THUMB_SIDE, quality=_THUMB_QUALITY)
        encoded_at = time.perf_counter()
        faces = self._find_faces(target, decoded)
        found_at = time.perf_counter()

        for variant, body, content_type in (
            (Variant.PREVIEW, preview, "image/jpeg"),
            (Variant.THUMB, thumb, "image/webp"),
        ):
            try:
                self._storage.put(
                    object_key(target.event_id, target.id, variant),
                    body,
                    content_type=content_type,
                    cache_control=_CACHE_CONTROL,
                )
            except StorageError as error:
                raise _ProcessingError(FailureReason.STORAGE_ERROR) from error
        return ProcessedPhoto(
            width=decoded.width,
            height=decoded.height,
            taken_at=decoded.taken_at,
            bytes_preview=len(preview),
            bytes_thumb=len(thumb),
            crc_original=zlib.crc32(data),
            crc_preview=zlib.crc32(preview),
            faces=faces,
            face_model=self._engine.model_name,
            timings={
                "decode_s": round(decoded_at - started, 4),
                "variants_s": round(encoded_at - decoded_at, 4),
                "faces_s": round(found_at - encoded_at, 4),
                "cpu_s": round(time.process_time() - cpu_started, 4),
            },
        )

    def _read_original(self, target: ProcessingTarget) -> bytes:
        try:
            data = self._storage.get(object_key(target.event_id, target.id, Variant.ORIGINAL))
        except ObjectNotFoundError as error:
            raise _ProcessingError(FailureReason.ORIGINAL_MISSING) from error
        except StorageError as error:
            raise _ProcessingError(FailureReason.STORAGE_ERROR) from error
        if len(data) != target.bytes_original or hashlib.sha256(data).hexdigest() != target.sha256:
            raise _ProcessingError(FailureReason.CHECKSUM_MISMATCH)
        return data

    def _decode(self, data: bytes) -> DecodedImage:
        try:
            return decode_image(data, max_pixels=PHOTO_MAX_PIXELS, max_side=self._decode_side)
        except ImageTooLargeError as error:
            raise _ProcessingError(FailureReason.TOO_LARGE) from error
        except ImageUnreadableError as error:
            raise _ProcessingError(FailureReason.UNREADABLE) from error

    def _find_faces(self, target: ProcessingTarget, decoded: DecodedImage) -> tuple[FaceRow, ...]:
        try:
            found = self._engine.detect_and_embed(decoded.image)
        except Exception as error:
            _log.error("photo %s face engine: %s", target.id, describe_error(error))
            raise _ProcessingError(FailureReason.FACE_ENGINE_ERROR) from error
        width, height = decoded.image.size
        return tuple(
            FaceRow(
                id=face_id(target.id, self._engine.model_name, index),
                bbox=(
                    face.bbox[0] / width,
                    face.bbox[1] / height,
                    face.bbox[2] / width,
                    face.bbox[3] / height,
                ),
                score=face.score,
                embedding=face.embedding,
            )
            for index, face in enumerate(found)
        )

    def _save(self, job: ClaimedJob, target: ProcessingTarget, result: ProcessedPhoto) -> None:
        with self._transactor.transaction():
            # Lock order everywhere: event, photo, job.
            purged = self._photos.lock_event_of_photo(target.id)
            current = self._photos.lock_target(target.id)
            if purged is None or current is None:
                self._discard_variants(target)
                return
            if not self._jobs.lock_if_owned(job):
                return
            if purged:
                result = replace(result, faces=())
            self._photos.replace_faces(target.event_id, target.id, result.face_model, result.faces)
            self._photos.mark_ready(target.id, result)
            self._jobs.finish(job)

    def _record_failure(self, job: ClaimedJob, reason: FailureReason) -> None:
        with self._transactor.transaction():
            current = self._photos.lock_target(job.subject_id)
            if current is None or not self._jobs.lock_if_owned(job):
                return
            if job.attempts >= MAX_ATTEMPTS:
                self._jobs.give_up(job, reason)
                self._photos.set_status(current.id, PhotoStatus.FAILED, reason)
            else:
                self._jobs.retry_later(job, RETRY_DELAY * job.attempts, reason)
                self._photos.set_status(current.id, PhotoStatus.UPLOADED, None)

    def _discard_variants(self, target: ProcessingTarget) -> None:
        """The photo was deleted while we worked on it."""
        for variant in (Variant.PREVIEW, Variant.THUMB):
            self._storage.delete(object_key(target.event_id, target.id, variant))
