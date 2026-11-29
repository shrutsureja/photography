"""A deterministic stand-in for tests and seed data. It finds coloured patches, not faces.

A "face" is a connected, strongly coloured region covering at least 2% of the image. Its hue, in 12
steps of 30 degrees, says who it is. Brightness gives controlled distances from a person's
full-brightness patch: bright (value >= 0.9) is 0, middle (>= 0.4) is 0.3, dim is 0.55.
White, grey and black are never faces.
"""

import math
import random
from collections import deque
from functools import lru_cache

from PIL import Image

from photo_api.core.ports import EMBEDDING_SIZE, Face

MODEL_NAME = "fake-patches"
_WORK_SIDE = 256
_MIN_AREA_SHARE = 0.02
_MIN_SATURATION = 128
_MIN_VALUE = 64
_HUE_STEPS = 12
_BRIGHT = 230
_MIDDLE = 102
# Cosine distance from the bright variant, by brightness level.
_LEVEL_DISTANCE = (0.0, 0.3, 0.55)


class FakeFaceEngine:
    @property
    def model_name(self) -> str:
        return MODEL_NAME

    def load(self) -> None:
        return None

    def detect_and_embed(self, image: Image.Image) -> list[Face]:
        small = image.convert("RGB")
        small.thumbnail((_WORK_SIDE, _WORK_SIDE), Image.Resampling.NEAREST)
        width, height = small.size
        raw = small.convert("HSV").tobytes()
        hues, saturations, values = raw[0::3], raw[1::3], raw[2::3]
        labels = [
            round(hue * _HUE_STEPS / 256) % _HUE_STEPS
            if saturation >= _MIN_SATURATION and value >= _MIN_VALUE
            else -1
            for hue, saturation, value in zip(hues, saturations, values, strict=True)
        ]
        seen = bytearray(width * height)
        faces: list[Face] = []
        for start, label in enumerate(labels):
            if label < 0 or seen[start]:
                continue
            region = _flood(labels, seen, start, width, height)
            if len(region) < _MIN_AREA_SHARE * width * height:
                continue
            columns = [index % width for index in region]
            rows = [index // width for index in region]
            scale_x, scale_y = image.width / width, image.height / height
            faces.append(
                Face(
                    bbox=(
                        min(columns) * scale_x,
                        min(rows) * scale_y,
                        (max(columns) + 1) * scale_x,
                        (max(rows) + 1) * scale_y,
                    ),
                    score=0.99,
                    embedding=fake_embedding(label, _level(sorted(values[i] for i in region))),
                )
            )
        return faces


def _flood(labels: list[int], seen: bytearray, start: int, width: int, height: int) -> list[int]:
    label = labels[start]
    seen[start] = 1
    queue = deque([start])
    region: list[int] = []
    while queue:
        index = queue.popleft()
        region.append(index)
        column, row = index % width, index // width
        neighbours = (
            index - 1 if column > 0 else -1,
            index + 1 if column < width - 1 else -1,
            index - width if row > 0 else -1,
            index + width if row < height - 1 else -1,
        )
        for neighbour in neighbours:
            if neighbour >= 0 and not seen[neighbour] and labels[neighbour] == label:
                seen[neighbour] = 1
                queue.append(neighbour)
    return region


def _level(sorted_values: list[int]) -> int:
    median = sorted_values[len(sorted_values) // 2]
    if median >= _BRIGHT:
        return 0
    return 1 if median >= _MIDDLE else 2


def _unit(vector: list[float]) -> list[float]:
    length = math.sqrt(sum(value * value for value in vector))
    return [value / length for value in vector]


def _seeded_direction(seed: str) -> list[float]:
    generator = random.Random(seed)
    return _unit([generator.gauss(0, 1) for _ in range(EMBEDDING_SIZE)])


@lru_cache
def fake_embedding(person: int, level: int = 0) -> tuple[float, ...]:
    """The vector for hue step `person` at a brightness level."""
    base = _seeded_direction(f"person-{person}")
    other = _seeded_direction(f"variation-{person}")
    overlap = sum(a * b for a, b in zip(base, other, strict=True))
    sideways = _unit([b - overlap * a for a, b in zip(base, other, strict=True)])
    cosine = 1.0 - _LEVEL_DISTANCE[level]
    sine = math.sqrt(max(0.0, 1.0 - cosine * cosine))
    return tuple(cosine * a + sine * b for a, b in zip(base, sideways, strict=True))
