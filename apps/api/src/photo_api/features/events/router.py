import uuid

from fastapi import APIRouter

from photo_api.features.events.models import EventChanges, EventRecord, EventStatus
from photo_api.features.events.schemas import (
    CoverChoice,
    Event,
    EventCreate,
    EventUpdate,
    Folder,
    FolderCreate,
    FolderUpdate,
    UnlockCode,
)
from photo_api.features.events.service import EventsService
from photo_api.http.deps import ContainerDep, CurrentUser
from photo_api.http.pagination import PageDep, PageOf

router = APIRouter(tags=["events"])


def _event(record: EventRecord, events: EventsService) -> Event:
    return Event(
        id=record.id,
        name=record.name,
        event_date=record.event_date,
        slug=record.slug,
        share_url=events.share_url(record.slug),
        status=EventStatus(record.status),
        browse_public=record.browse_public,
        max_distance=round(record.max_distance, 4),
        theme=record.theme,
        has_unlock_code=record.has_unlock_code,
        cover_photo_id=record.cover_photo_id,
        photo_count=record.photo_count,
        created_at=record.created_at,
    )


@router.get("/events")
def list_events(user: CurrentUser, page: PageDep, container: ContainerDep) -> PageOf[Event]:
    found = container.events.list_owned(user.id, page)
    return PageOf[Event](
        items=[_event(item, container.events) for item in found.items], next_cursor=found.next_cursor
    )


@router.post("/events", status_code=201)
def create_event(body: EventCreate, user: CurrentUser, container: ContainerDep) -> Event:
    return _event(container.events.create(user.id, body.name, body.event_date), container.events)


@router.get("/events/{event_id}")
def get_event(event_id: uuid.UUID, user: CurrentUser, container: ContainerDep) -> Event:
    return _event(container.events.owned(user.id, event_id), container.events)


@router.patch("/events/{event_id}")
def update_event(event_id: uuid.UUID, body: EventUpdate, user: CurrentUser, container: ContainerDep) -> Event:
    changes = EventChanges(**body.model_dump())
    return _event(container.events.update(user.id, event_id, changes), container.events)


@router.post("/events/{event_id}/unlock-code")
def rotate_unlock_code(event_id: uuid.UUID, user: CurrentUser, container: ContainerDep) -> UnlockCode:
    return UnlockCode(code=container.events.rotate_unlock_code(user.id, event_id))


@router.put("/events/{event_id}/cover")
def set_cover(event_id: uuid.UUID, body: CoverChoice, user: CurrentUser, container: ContainerDep) -> Event:
    return _event(container.events.set_cover(user.id, event_id, body.photo_id), container.events)


@router.get("/events/{event_id}/folders")
def list_folders(
    event_id: uuid.UUID, user: CurrentUser, page: PageDep, container: ContainerDep
) -> PageOf[Folder]:
    found = container.events.list_folders(user.id, event_id, page)
    return PageOf[Folder](
        items=[Folder.model_validate(item) for item in found.items], next_cursor=found.next_cursor
    )


@router.post("/events/{event_id}/folders", status_code=201)
def create_folder(
    event_id: uuid.UUID, body: FolderCreate, user: CurrentUser, container: ContainerDep
) -> Folder:
    created = container.events.create_folder(user.id, event_id, body.name, body.visibility)
    return Folder.model_validate(created)


@router.patch("/folders/{folder_id}")
def update_folder(
    folder_id: uuid.UUID, body: FolderUpdate, user: CurrentUser, container: ContainerDep
) -> Folder:
    updated = container.events.update_folder(user.id, folder_id, body.name, body.visibility)
    return Folder.model_validate(updated)


@router.delete("/folders/{folder_id}", status_code=204)
def delete_folder(folder_id: uuid.UUID, user: CurrentUser, container: ContainerDep) -> None:
    container.events.delete_folder(user.id, folder_id)
