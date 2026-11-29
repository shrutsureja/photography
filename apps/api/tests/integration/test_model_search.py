"""A face crop through the whole search path with the real model: upload, process, consent, search, page.

    uv run pytest -m model

Uses the group photo that ships inside the insightface package.
"""

# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false

import io
from collections.abc import Generator

import pytest
from harness import FakeClock, Guest, World, ok
from PIL import Image, ImageEnhance

from photo_api.adapters.face.insightface import InsightFaceEngine
from photo_api.adapters.storage.memory import MemoryStorage
from photo_api.container import build_container
from photo_api.core.ports import Face
from photo_api.main import create_app
from support import make_settings

pytestmark = pytest.mark.model


@pytest.fixture(scope="module")
def engine() -> InsightFaceEngine:
    built = InsightFaceEngine(model_name="buffalo_l", provider="cpu", max_image_side=2000, det_size=640)
    built.load()
    return built


@pytest.fixture
def model_world(database_url: str, engine: InsightFaceEngine) -> Generator[World]:
    storage = MemoryStorage()
    clock = FakeClock()
    container = build_container(
        make_settings(database_url=database_url), clock=clock, storage=storage, face_engine=engine
    )
    yield World(create_app(container), container, storage, clock, database_url)
    container.close()


def _crop(image: Image.Image, face: Face, *, margin: float, side: int) -> Image.Image:
    """The face with `margin` of its size around it, scaled so its long side is `side`."""
    x1, y1, x2, y2 = face.bbox
    pad_x, pad_y = (x2 - x1) * margin, (y2 - y1) * margin
    box = (
        max(0, round(x1 - pad_x)),
        max(0, round(y1 - pad_y)),
        min(image.width, round(x2 + pad_x)),
        min(image.height, round(y2 + pad_y)),
    )
    cut = image.crop(box)
    scale = side / max(cut.size)
    return cut.resize((round(cut.width * scale), round(cut.height * scale)), Image.Resampling.BICUBIC)


def _jpeg(image: Image.Image, quality: int = 92) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=quality)
    return buffer.getvalue()


def test_a_face_crop_finds_exactly_that_persons_photos(model_world: World, engine: InsightFaceEngine) -> None:
    from insightface.data import get_image

    sample = get_image("t1")
    assert sample is not None
    # insightface returns BGR, as OpenCV reads it.
    group = Image.fromarray(sample[:, :, ::-1])
    faces = sorted(engine.detect_and_embed(group), key=lambda face: face.bbox[0])
    assert len(faces) == 6

    studio = model_world.studio()
    event = studio.event()
    public = studio.folder(event)
    private = studio.folder(event, "Family", "private")
    (group_id,) = studio.upload(public, _jpeg(group))
    portraits = [_jpeg(_crop(group, face, margin=0.45, side=900)) for face in faces]
    *open_portraits, hidden_id = [
        *studio.upload(public, *portraits[:-1]),
        *studio.upload(private, portraits[-1]),
    ]
    photos = studio.photos(event)
    assert photos[group_id]["face_count"] == 6
    assert [photos[i]["face_count"] for i in [*open_portraits, hidden_id]] == [1] * 6

    guest = Guest.arrive(model_world, event)
    portrait_ids = [*open_portraits, None]  # the last person's own portrait is private
    for face, portrait_id in zip(faces, portrait_ids, strict=True):
        # Not the uploaded pixels: tighter, smaller, brighter and more compressed, like a phone selfie.
        selfie = ImageEnhance.Brightness(_crop(group, face, margin=0.3, side=480)).enhance(1.15)
        found = ok(guest.post_selfie(_jpeg(selfie, quality=70)))

        expected = {group_id} if portrait_id is None else {group_id, portrait_id}
        matches = guest.matches(found["search_id"])
        assert {match["id"] for match in matches} == expected
        assert found["match_count"] == len(expected)

    unlocked = studio.unlock_code(event)
    ok(guest.unlock(unlocked))
    again = _jpeg(_crop(group, faces[-1], margin=0.3, side=480))
    assert guest.matched_ids(again) == {group_id, hidden_id}
