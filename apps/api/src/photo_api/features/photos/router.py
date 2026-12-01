import uuid

from fastapi import APIRouter

from photo_api.features.photos.models import PhotoStatus, StudioPhotoView, UploadRequest
from photo_api.features.photos.schemas import (
    CompletedUpload,
    CompleteRequest,
    MoveRequest,
    MoveResult,
    Progress,
    StatusCounts,
    StudioPhoto,
    UploadRequestBody,
    UploadTicket,
)
from photo_api.http.deps import ContainerDep, CurrentUser
from photo_api.http.pagination import PageDep, PageOf

router = APIRouter(tags=["photos"])


def _studio_photo(view: StudioPhotoView) -> StudioPhoto:
    record = view.record
    ready = record.status == PhotoStatus.READY
    return StudioPhoto(
        id=record.id,
        width=record.width if ready else None,
        height=record.height if ready else None,
        thumb_url=view.thumb_url,
        preview_url=view.preview_url,
        taken_at=record.taken_at if ready else None,
        filename=record.filename,
        folder_id=record.folder_id,
        status=PhotoStatus(record.status),
        face_count=record.face_count if ready else None,
        bytes_original=record.bytes_original,
        error=record.error,
    )


@router.post("/folders/{folder_id}/uploads")
def register_uploads(
    folder_id: uuid.UUID, body: UploadRequestBody, user: CurrentUser, container: ContainerDep
) -> list[UploadTicket]:
    uploads = [UploadRequest(f.filename, f.bytes, f.sha256, f.content_type) for f in body.files]
    tickets = container.photos.register(user.id, folder_id, uploads)
    return [UploadTicket.model_validate(ticket) for ticket in tickets]


@router.post("/uploads/complete")
def complete_uploads(
    body: CompleteRequest, user: CurrentUser, container: ContainerDep
) -> list[CompletedUpload]:
    completed = container.photos.complete(user.id, body.photo_ids)
    return [CompletedUpload.model_validate(item) for item in completed]


@router.get("/events/{event_id}/photos")
def list_event_photos(
    event_id: uuid.UUID,
    user: CurrentUser,
    page: PageDep,
    container: ContainerDep,
    folder_id: uuid.UUID | None = None,
    status: PhotoStatus | None = None,
) -> PageOf[StudioPhoto]:
    found = container.photos.list_for_event(user.id, event_id, folder_id, status, page)
    return PageOf[StudioPhoto](
        items=[_studio_photo(item) for item in found.items], next_cursor=found.next_cursor
    )


@router.post("/events/{event_id}/photos/move")
def move_photos(
    event_id: uuid.UUID, body: MoveRequest, user: CurrentUser, container: ContainerDep
) -> MoveResult:
    moved = container.photos.move(
        user.id, event_id, body.photo_ids, body.folder_id, confirm_public=body.confirm_public
    )
    return MoveResult(moved=moved)


@router.delete("/photos/{photo_id}", status_code=204)
def delete_photo(photo_id: uuid.UUID, user: CurrentUser, container: ContainerDep) -> None:
    container.photos.delete(user.id, photo_id)


@router.post("/photos/{photo_id}/retry")
def retry_photo(photo_id: uuid.UUID, user: CurrentUser, container: ContainerDep) -> StudioPhoto:
    return _studio_photo(container.photos.retry(user.id, photo_id))


@router.get("/events/{event_id}/progress")
def event_progress(event_id: uuid.UUID, user: CurrentUser, container: ContainerDep) -> Progress:
    progress = container.photos.progress(user.id, event_id)
    return Progress(
        counts=StatusCounts(**{status.value: count for status, count in progress.counts.items()}),
        pending_jobs=progress.pending_jobs,
        oldest_pending_seconds=progress.oldest_pending_seconds,
    )
