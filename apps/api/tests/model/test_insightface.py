"""The real model. Excluded by default; downloads about 300 MB on first run.

    uv run pytest -m model

Uses a sample picture that ships inside the insightface package.
"""

# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false

import math

import pytest
from PIL import Image

from photo_api.adapters.face.insightface import InsightFaceEngine
from photo_api.core.ports import EMBEDDING_SIZE, Face

pytestmark = pytest.mark.model


@pytest.fixture(scope="module")
def engine() -> InsightFaceEngine:
    built = InsightFaceEngine(model_name="buffalo_l", provider="cpu", max_image_side=2000, det_size=640)
    built.load()
    return built


@pytest.fixture(scope="module")
def group_photo() -> Image.Image:
    from insightface.data import get_image

    # insightface returns BGR, as OpenCV reads it.
    return Image.fromarray(get_image("t1")[:, :, ::-1])


def _closest(face: Face, others: list[Face]) -> float:
    return min(1 - sum(a * b for a, b in zip(face.embedding, o.embedding, strict=True)) for o in others)


def test_a_blank_picture_has_no_faces(engine: InsightFaceEngine) -> None:
    assert engine.detect_and_embed(Image.new("RGB", (640, 640), (128, 128, 128))) == []


def test_faces_are_found_and_normalised(engine: InsightFaceEngine, group_photo: Image.Image) -> None:
    found = engine.detect_and_embed(group_photo)

    assert len(found) >= 5
    for face in found:
        x1, y1, x2, y2 = face.bbox
        assert 0 <= x1 < x2 <= group_photo.width + 1
        assert 0 <= y1 < y2 <= group_photo.height + 1
        assert len(face.embedding) == EMBEDDING_SIZE
        assert math.isclose(sum(v * v for v in face.embedding), 1.0, rel_tol=1e-3)


def test_a_resized_copy_matches_the_same_people(engine: InsightFaceEngine, group_photo: Image.Image) -> None:
    original = engine.detect_and_embed(group_photo)
    smaller = group_photo.resize((group_photo.width * 3 // 4, group_photo.height * 3 // 4))

    for face in engine.detect_and_embed(smaller):
        assert _closest(face, original) < 0.2
