"""Generated test images. A strongly coloured patch is a face to the fake engine (adapters/face/fake)."""

import colorsys
import io
from dataclasses import dataclass

from PIL import ExifTags, Image, ImageDraw

# Hue in degrees for people the tests talk about.
ASHA, BILAL, CHITRA, DEV = 0, 90, 180, 270
BRIGHT, MIDDLE, DIM = 1.0, 0.7, 0.32


@dataclass(frozen=True)
class Patch:
    person: int
    left: int = 100
    top: int = 100
    side: int = 300
    value: float = BRIGHT


def picture(
    *patches: Patch,
    size: tuple[int, int] = (800, 600),
    image_format: str = "JPEG",
    orientation: int | None = None,
    taken: str | None = None,
    gps: bool = False,
    unique: int = 0,
) -> bytes:
    image = Image.new("RGB", size, (128, 128, 128))
    draw = ImageDraw.Draw(image)
    for patch in patches:
        red, green, blue = colorsys.hsv_to_rgb(patch.person / 360, 1.0, patch.value)
        draw.rectangle(
            (patch.left, patch.top, patch.left + patch.side - 1, patch.top + patch.side - 1),
            fill=(round(red * 255), round(green * 255), round(blue * 255)),
        )
    if unique:
        # A white mark that changes the bytes, so two pictures of one person are not duplicates.
        draw.text((10, size[1] - 20), str(unique), fill=(255, 255, 255))
    buffer = io.BytesIO()
    exif = Image.Exif()
    if orientation is not None:
        exif[ExifTags.Base.Orientation] = orientation
    if taken is not None:
        exif.get_ifd(ExifTags.IFD.Exif)[ExifTags.Base.DateTimeOriginal] = taken
    if gps:
        exif.get_ifd(ExifTags.IFD.GPSInfo)[ExifTags.GPS.GPSLatitudeRef] = "N"
    image.save(buffer, image_format, exif=exif)
    return buffer.getvalue()


def selfie(person: int, *, value: float = BRIGHT) -> bytes:
    return picture(Patch(person, value=value))
