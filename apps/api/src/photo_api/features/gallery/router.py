import uuid

from fastapi import APIRouter

from photo_api.features.gallery.schemas import Download, Photo
from photo_api.http.deps import ContainerDep, CurrentGuest
from photo_api.http.pagination import CountedPageOf, PageDep

router = APIRouter(prefix="/public/events/{slug}", tags=["gallery"])


@router.get("/photos")
def browse_photos(
    session: CurrentGuest, page: PageDep, container: ContainerDep, folder_id: uuid.UUID | None = None
) -> CountedPageOf[Photo]:
    found = container.gallery.browse(session, folder_id, page)
    return CountedPageOf[Photo](
        items=[Photo.model_validate(item) for item in found.items],
        next_cursor=found.next_cursor,
        total=found.total,
    )


@router.post("/photos/{photo_id}/download")
def download_photo(photo_id: uuid.UUID, session: CurrentGuest, container: ContainerDep) -> Download:
    return Download.model_validate(container.gallery.download(session, photo_id))
