"""Generated stand-ins for event photos: no real people, nothing downloaded.

Each "person" is one background colour, with small shapes so that every file is unique. The same
inputs give the same bytes, so seeding twice is reported by the API as duplicates.
"""

import functools
import hashlib
import io
import random
from dataclasses import dataclass

from PIL import ExifTags, Image, ImageDraw

# Hues sit in the middle of the fake engine's 30 degree steps, so compression cannot split a person.
PERSON_COLOURS: tuple[tuple[int, int, int], ...] = (
    (196, 48, 48),  # 0 degrees
    (48, 140, 48),  # 120
    (44, 112, 180),  # 210
    (200, 112, 24),  # 30
    (150, 48, 150),  # 300
    (24, 150, 150),  # 180
)
SIZES: tuple[tuple[int, int], ...] = (
    (4000, 3000),
    (3000, 4000),
    (1920, 1280),
    (1280, 1920),
    (2048, 2048),
    (6000, 4000),
    (4800, 1600),
    (640, 480),
)
JPEG, PNG, WEBP = "image/jpeg", "image/png", "image/webp"
EXTENSIONS = {JPEG: "jpg", PNG: "png", WEBP: "webp"}
PIL_FORMATS = {JPEG: "JPEG", PNG: "PNG", WEBP: "WEBP"}
MARKER_COLOUR = (255, 255, 255)
TAKEN_AT = "2026:12:01 18:{minute:02d}:{second:02d}"

# How to store upright pixels so that applying the EXIF orientation turns them upright again.
STORED_FROM_UPRIGHT: dict[int, Image.Transpose] = {
    2: Image.Transpose.FLIP_LEFT_RIGHT,
    3: Image.Transpose.ROTATE_180,
    4: Image.Transpose.FLIP_TOP_BOTTOM,
    5: Image.Transpose.TRANSPOSE,
    6: Image.Transpose.ROTATE_90,
    7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_270,
}


@dataclass(frozen=True)
class GeneratedImage:
    filename: str
    content_type: str
    data: bytes
    width: int  # upright, after the EXIF orientation is applied
    height: int
    orientation: int
    person: int

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.data).hexdigest()


def marker_size(width: int, height: int) -> int:
    """Side of the white square in the upright top-left corner."""
    return max(min(width, height) // 12, 8)


def generate(
    name: str,
    person: int,
    size: tuple[int, int],
    content_type: str = JPEG,
    orientation: int = 1,
    sequence: int = 0,
) -> GeneratedImage:
    width, height = size
    # Not for secrets: a repeatable layout, so the same name always produces the same file.
    layout = random.Random(f"{name}:{person}:{sequence}")
    colour = PERSON_COLOURS[person]
    upright = Image.new("RGB", size, colour)
    draw = ImageDraw.Draw(upright)
    radius = max(min(size) // 20, 4)
    for _ in range(12):
        x, y = layout.randrange(width), layout.randrange(height)
        # The same amount on every channel keeps the hue, which is what identifies a person.
        lift = layout.randrange(20, 55)
        tint = tuple(min(channel + lift, 255) for channel in colour)
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=tint)
    side = marker_size(width, height)
    draw.rectangle((0, 0, side, side), fill=MARKER_COLOUR)
    draw.text((side + 8, 8), name, fill=MARKER_COLOUR, font_size=max(side // 2, 10))

    buffer = io.BytesIO()
    if content_type == JPEG:
        transpose = STORED_FROM_UPRIGHT.get(orientation)
        stored = upright if transpose is None else upright.transpose(transpose)
        exif = Image.Exif()
        exif[ExifTags.Base.Orientation] = orientation
        exif.get_ifd(ExifTags.IFD.Exif)[ExifTags.Base.DateTimeOriginal] = TAKEN_AT.format(
            minute=sequence // 60 % 60, second=sequence % 60
        )
        stored.save(buffer, "JPEG", quality=85, exif=exif)
    else:
        orientation = 1
        upright.save(buffer, PIL_FORMATS[content_type])

    return GeneratedImage(
        filename=f"{name}.{EXTENSIONS[content_type]}",
        content_type=content_type,
        data=buffer.getvalue(),
        width=width,
        height=height,
        orientation=orientation,
        person=person,
    )


def sample_set(count: int) -> list[GeneratedImage]:
    """Varied sizes, all eight EXIF orientations, mostly JPEG with some PNG and WebP."""
    images = []
    for index in range(count):
        content_type = {7: PNG, 9: WEBP}.get(index % 10, JPEG)
        images.append(
            generate(
                name=f"seed-{index:03d}",
                person=index % len(PERSON_COLOURS),
                size=SIZES[index % len(SIZES)],
                content_type=content_type,
                orientation=index % 8 + 1 if index % 3 else 1,
                sequence=index,
            )
        )
    return images


def blank_selfie() -> bytes:
    """A flat grey picture with nothing in it, to exercise the rejection path."""
    buffer = io.BytesIO()
    Image.new("RGB", (800, 800), (128, 128, 128)).save(buffer, "JPEG")
    return buffer.getvalue()


# Camera sized. Grey noise keeps a JPEG near the 8-12 MB of a real 24 MP photo; being grey, it is no face
# to the fake engine.
CAMERA_SIZE = (6000, 4000)
_NOISE_SIGMA = 12
_JPEG_QUALITY = 90


@functools.cache
def _noise(size: tuple[int, int]) -> Image.Image:
    return Image.effect_noise(size, _NOISE_SIGMA).convert("RGB")


def camera_photo(name: str, person: int, size: tuple[int, int] = CAMERA_SIZE) -> GeneratedImage:
    """A large, unique photo of one person: a patch of their colour on noise."""
    width, height = size
    upright = _noise(size).copy()
    draw = ImageDraw.Draw(upright)
    side = min(size) // 3
    left = random.Random(name).randrange(width - side)
    draw.rectangle((left, side, left + side, 2 * side), fill=PERSON_COLOURS[person])
    # Large, so the text survives compression and no two files are the same.
    draw.text((40, 40), name, fill=MARKER_COLOUR, font_size=side // 4)
    buffer = io.BytesIO()
    upright.save(buffer, "JPEG", quality=_JPEG_QUALITY)
    return GeneratedImage(f"{name}.jpg", JPEG, buffer.getvalue(), width, height, 1, person)
