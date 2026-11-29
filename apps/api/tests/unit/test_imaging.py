import io
import struct
import zlib
from datetime import UTC, datetime

import pytest
from PIL import Image, ImageCms, ImageOps

from images import ASHA, Patch, picture
from photo_api.core.imaging import (
    SELFIE_MAX_PIXELS,
    ImageTooLargeError,
    ImageUnreadableError,
    decode_image,
    encode_jpeg,
    encode_webp,
)


def _png_header(width: int, height: int) -> bytes:
    """A tiny file that claims to be enormous."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"\x00"))
        + chunk(b"IEND", b"")
    )


@pytest.mark.parametrize(("width", "height"), [(9_000, 9_000), (60_000, 60_000)])
def test_huge_images_are_refused_before_decoding(width: int, height: int) -> None:
    """The spike turned Pillow's pixel limit off."""
    data = _png_header(width, height)
    assert len(data) < 200

    with pytest.raises(ImageTooLargeError):
        decode_image(data, max_pixels=SELFIE_MAX_PIXELS)


@pytest.mark.parametrize(
    "data", [b"", b"not an image", picture()[:200], b"GIF89a\x01\x00\x01\x00\x00\x00\x00;"]
)
def test_broken_or_unsupported_files_are_unreadable(data: bytes) -> None:
    with pytest.raises(ImageUnreadableError):
        decode_image(data, max_pixels=SELFIE_MAX_PIXELS)


@pytest.mark.parametrize("size", [(6000, 4000), (4000, 6000)])
def test_large_jpegs_are_decoded_at_a_reduced_size(
    size: tuple[int, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Asking Pillow for a square left a 24 MP photo at full size, hundreds of megabytes at the peak."""
    loaded: list[tuple[int, int]] = []
    transpose = ImageOps.exif_transpose

    def spy(image: Image.Image) -> Image.Image:
        loaded.append(image.size)
        return transpose(image)

    monkeypatch.setattr(ImageOps, "exif_transpose", spy)

    decoded = decode_image(picture(size=size), max_pixels=SELFIE_MAX_PIXELS, max_side=2048)

    assert loaded == [(size[0] // 2, size[1] // 2)]
    assert max(decoded.image.size) == 2048
    assert (decoded.width, decoded.height) == size


def test_orientation_is_applied_and_original_size_reported() -> None:
    data = picture(size=(800, 600), orientation=6, taken="2026:12:01 18:30:00")

    decoded = decode_image(data, max_pixels=SELFIE_MAX_PIXELS, max_side=400)

    assert (decoded.width, decoded.height) == (600, 800)
    assert decoded.image.size == (300, 400)
    assert decoded.taken_at is not None
    assert decoded.taken_at.astimezone(UTC) == datetime(2026, 12, 1, 13, 0, tzinfo=UTC)


@pytest.mark.parametrize("taken", ["", "0000:00:00 00:00:00", "yesterday"])
def test_a_bad_capture_time_is_ignored(taken: str) -> None:
    assert decode_image(picture(taken=taken), max_pixels=SELFIE_MAX_PIXELS).taken_at is None


@pytest.mark.parametrize("mode", ["RGBA", "LA", "P", "L", "CMYK"])
def test_every_colour_mode_becomes_rgb(mode: str) -> None:
    buffer = io.BytesIO()
    Image.new(mode, (40, 30)).save(buffer, "JPEG" if mode == "CMYK" else "PNG")

    assert decode_image(buffer.getvalue(), max_pixels=SELFIE_MAX_PIXELS).image.mode == "RGB"


def test_an_embedded_profile_is_converted_and_dropped() -> None:
    buffer = io.BytesIO()
    srgb = ImageCms.createProfile("sRGB")  # pyright: ignore
    profile = ImageCms.ImageCmsProfile(srgb).tobytes()  # pyright: ignore[reportUnknownArgumentType]
    Image.new("RGB", (40, 30), (200, 10, 10)).save(buffer, "JPEG", icc_profile=profile)

    decoded = decode_image(buffer.getvalue(), max_pixels=SELFIE_MAX_PIXELS)
    copy = Image.open(io.BytesIO(encode_webp(decoded.image, max_side=20, quality=80)))

    assert copy.format == "WEBP"
    assert max(copy.size) == 20
    assert "icc_profile" not in copy.info


def test_variants_carry_no_metadata() -> None:
    data = picture(Patch(ASHA), taken="2026:12:01 18:30:00", orientation=3, gps=True)
    assert Image.open(io.BytesIO(data)).getexif()

    decoded = decode_image(data, max_pixels=SELFIE_MAX_PIXELS)
    copy = Image.open(io.BytesIO(encode_webp(decoded.image, max_side=480, quality=80)))

    assert dict(copy.getexif()) == {}
    assert not {"exif", "xmp", "icc_profile"} & set(copy.info)


def test_jpeg_previews_carry_no_metadata() -> None:
    data = picture(Patch(ASHA), taken="2026:12:01 18:30:00", orientation=3, gps=True)

    decoded = decode_image(data, max_pixels=SELFIE_MAX_PIXELS)
    copy = Image.open(io.BytesIO(encode_jpeg(decoded.image, max_side=400, quality=85)))

    assert (copy.format, max(copy.size)) == ("JPEG", 400)
    assert dict(copy.getexif()) == {}
    assert not {"exif", "xmp", "icc_profile"} & set(copy.info)
