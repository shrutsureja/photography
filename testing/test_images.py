#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow==13.0.0"]
# ///
"""The generated images must carry real EXIF orientations, or seed and smoke prove nothing."""

import io
import unittest

from PIL import ExifTags, Image, ImageOps

from lib.images import JPEG, PNG, SIZES, WEBP, blank_selfie, generate, marker_size, sample_set


def opened(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data))


class GeneratedImagesTest(unittest.TestCase):
    def test_every_orientation_turns_upright(self) -> None:
        width, height = 640, 480
        for orientation in range(1, 9):
            with self.subTest(orientation=orientation):
                image = generate("t", 0, (width, height), orientation=orientation)
                upright = ImageOps.exif_transpose(opened(image.data)).convert("RGB")
                self.assertEqual(upright.size, (width, height))
                inside = marker_size(width, height) // 2
                self.assertTrue(all(channel > 230 for channel in upright.getpixel((inside, inside))))
                opposite = upright.getpixel((width - 3, height - 3))
                self.assertFalse(all(channel > 230 for channel in opposite))

    def test_orientations_five_to_eight_store_swapped_sides(self) -> None:
        image = generate("t", 0, (640, 480), orientation=6)
        self.assertEqual(opened(image.data).size, (480, 640))

    def test_capture_time_is_embedded(self) -> None:
        exif = opened(generate("t", 0, (640, 480), sequence=61).data).getexif()
        taken = exif.get_ifd(ExifTags.IFD.Exif)[ExifTags.Base.DateTimeOriginal]
        self.assertEqual(taken, "2026:12:01 18:01:01")

    def test_same_inputs_give_the_same_bytes(self) -> None:
        self.assertEqual(generate("t", 1, (640, 480)).sha256, generate("t", 1, (640, 480)).sha256)

    def test_sample_set_is_varied_and_unique(self) -> None:
        images = sample_set(60)
        self.assertEqual(len({image.sha256 for image in images}), 60)
        self.assertEqual({image.content_type for image in images}, {JPEG, PNG, WEBP})
        self.assertEqual({image.orientation for image in images}, set(range(1, 9)))
        self.assertEqual({(image.width, image.height) for image in images}, set(SIZES))
        self.assertLess(max(len(image.data) for image in images), 10 * 1024 * 1024)
        self.assertEqual(len({image.person for image in images[-15:]}), 6)

    def test_blank_selfie_decodes(self) -> None:
        self.assertEqual(opened(blank_selfie()).size, (800, 800))


if __name__ == "__main__":
    unittest.main()
