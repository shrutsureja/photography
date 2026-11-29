"""Safe decoding of untrusted image bytes, and the resized copies we serve."""

import io
import logging
import math
import struct
import zlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from PIL import ExifTags, Image, ImageCms, ImageOps

_log = logging.getLogger(__name__)

# Checked against the header before any pixel is decoded.
SELFIE_MAX_PIXELS = 64_000_000
PHOTO_MAX_PIXELS = 120_000_000
Image.MAX_IMAGE_PIXELS = PHOTO_MAX_PIXELS

_FORMATS = ("JPEG", "PNG", "WEBP")
# What Pillow raises for broken or hostile files.
_DECODE_ERRORS = (OSError, SyntaxError, ValueError, EOFError, struct.error, zlib.error)
# EXIF often has no offset. The cameras at the first events are set to Indian time.
_CAMERA_TIMEZONE = timezone(timedelta(hours=5, minutes=30))
_SIDEWAYS_ORIENTATIONS = frozenset({5, 6, 7, 8})
# Pillow's stubs leave the profile object untyped.
_SRGB = ImageCms.createProfile("sRGB")  # pyright: ignore


class ImageUnreadableError(Exception):
    """Not a JPEG, PNG or WebP we can decode. Different from an image with no face in it."""


class ImageTooLargeError(ImageUnreadableError):
    pass


@dataclass(frozen=True)
class DecodedImage:
    # Upright, sRGB, RGB mode, possibly smaller than the original.
    image: Image.Image
    # The original's size once upright.
    width: int
    height: int
    taken_at: datetime | None


def decode_image(data: bytes, *, max_pixels: int, max_side: int | None = None) -> DecodedImage:
    try:
        return _decode(data, max_pixels=max_pixels, max_side=max_side)
    except Image.DecompressionBombError as error:
        raise ImageTooLargeError("image has too many pixels") from error
    except _DECODE_ERRORS as error:
        raise ImageUnreadableError(type(error).__name__) from error


def _decode(data: bytes, *, max_pixels: int, max_side: int | None) -> DecodedImage:
    with Image.open(io.BytesIO(data), formats=_FORMATS) as source:
        width, height = source.size
        if width * height > max_pixels:
            raise ImageTooLargeError("image has too many pixels")
        orientation, taken_at = _read_exif(source)
        if max_side is not None and max_side < max(width, height):
            # JPEG only: decode at a reduced size, much faster and smaller for large files. Pillow keeps both
            # sides at least as large as asked, so ask for the shape this picture will end up with.
            scale = max_side / max(width, height)
            source.draft("RGB", (math.ceil(width * scale), math.ceil(height * scale)))
        source.load()
        upright = ImageOps.exif_transpose(source)
        image = _to_srgb(upright)
    if max_side is not None:
        image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    if orientation in _SIDEWAYS_ORIENTATIONS:
        width, height = height, width
    return DecodedImage(image=image, width=width, height=height, taken_at=taken_at)


def _read_exif(source: Image.Image) -> tuple[int, datetime | None]:
    """Orientation and capture time. Damaged metadata does not make a photo unreadable."""
    try:
        exif = source.getexif()
        orientation = exif.get(ExifTags.Base.Orientation, 1)
        details = exif.get_ifd(ExifTags.IFD.Exif)
        taken = details.get(ExifTags.Base.DateTimeOriginal)
        offset = details.get(ExifTags.Base.OffsetTimeOriginal)
    except _DECODE_ERRORS:
        _log.info("unreadable EXIF block ignored")
        return 1, None
    return orientation if isinstance(orientation, int) else 1, _parse_taken_at(taken, offset)


def _parse_taken_at(taken: object, offset: object) -> datetime | None:
    if not isinstance(taken, str):
        return None
    try:
        moment = datetime.strptime(taken.strip("\x00 "), "%Y:%m:%d %H:%M:%S")  # noqa: DTZ007
    except ValueError:
        return None
    zone = _CAMERA_TIMEZONE
    if isinstance(offset, str):
        try:
            parsed = datetime.strptime(offset.strip("\x00 "), "%z").tzinfo
        except ValueError:
            parsed = None
        if isinstance(parsed, timezone):
            zone = parsed
    return moment.replace(tzinfo=zone)


def _to_srgb(image: Image.Image) -> Image.Image:
    profile = image.info.get("icc_profile")
    if image.has_transparency_data:
        rgba = image.convert("RGBA")
        flat = Image.new("RGB", rgba.size, (255, 255, 255))
        flat.paste(rgba, mask=rgba.getchannel("A"))
        image = flat
    elif image.mode not in ("RGB", "CMYK", "L"):
        image = image.convert("RGB")
    if isinstance(profile, bytes) and profile:
        try:
            converted = ImageCms.profileToProfile(
                image,
                ImageCms.ImageCmsProfile(io.BytesIO(profile)),
                _SRGB,  # pyright: ignore[reportUnknownArgumentType]
                outputMode="RGB",
            )
            if converted is not None:
                return converted
        except (ImageCms.PyCMSError, OSError, ValueError):
            _log.info("unusable colour profile ignored")
    return image.convert("RGB")


def _resized(image: Image.Image, max_side: int) -> Image.Image:
    """A smaller copy with no metadata, so no GPS position or camera details."""
    resized = image.copy()
    resized.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    # A fresh image has an empty info dictionary, which Pillow would otherwise copy from.
    clean = Image.new("RGB", resized.size)
    clean.paste(resized)
    return clean


def encode_webp(image: Image.Image, *, max_side: int, quality: int) -> bytes:
    buffer = io.BytesIO()
    _resized(image, max_side).save(buffer, "WEBP", quality=quality, method=4)
    return buffer.getvalue()


def encode_jpeg(image: Image.Image, *, max_side: int, quality: int) -> bytes:
    buffer = io.BytesIO()
    _resized(image, max_side).save(buffer, "JPEG", quality=quality, optimize=True, progressive=True)
    return buffer.getvalue()
