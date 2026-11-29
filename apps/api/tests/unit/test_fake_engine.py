import math

from images import ASHA, BILAL, DIM, MIDDLE, Patch, picture
from photo_api.adapters.face.fake import FakeFaceEngine
from photo_api.core.imaging import SELFIE_MAX_PIXELS, decode_image
from photo_api.core.ports import EMBEDDING_SIZE, Face


def faces(data: bytes) -> list[Face]:
    image = decode_image(data, max_pixels=SELFIE_MAX_PIXELS).image
    return FakeFaceEngine().detect_and_embed(image)


def distance(a: Face, b: Face) -> float:
    return 1 - sum(x * y for x, y in zip(a.embedding, b.embedding, strict=True))


def test_one_face_per_patch_with_its_box() -> None:
    found = faces(picture(Patch(ASHA, left=40, top=50, side=200), Patch(BILAL, left=400, top=100, side=300)))

    assert len(found) == 2
    widths = sorted(round(face.bbox[2] - face.bbox[0], -1) for face in found)
    assert widths == [200, 300]
    for face in found:
        assert len(face.embedding) == EMBEDDING_SIZE
        assert math.isclose(sum(v * v for v in face.embedding), 1.0, rel_tol=1e-6)


def test_plain_grey_and_tiny_specks_are_not_faces() -> None:
    assert faces(picture()) == []
    assert faces(picture(Patch(ASHA, side=30))) == []


def test_identity_follows_hue_and_survives_formats_and_position() -> None:
    first = faces(picture(Patch(ASHA)))[0]
    moved = faces(picture(Patch(ASHA, left=350, top=250, side=200), image_format="WEBP"))[0]
    other = faces(picture(Patch(BILAL)))[0]

    assert distance(first, moved) < 1e-6
    assert distance(first, other) > 0.8


def test_brightness_gives_known_distances() -> None:
    bright = faces(picture(Patch(ASHA)))[0]

    assert math.isclose(distance(bright, faces(picture(Patch(ASHA, value=MIDDLE)))[0]), 0.3, abs_tol=1e-6)
    assert math.isclose(distance(bright, faces(picture(Patch(ASHA, value=DIM)))[0]), 0.55, abs_tol=1e-6)
