import io
import zipfile
import zlib
from datetime import UTC, datetime

import pytest

from photo_api.core.zipstream import ZipEntry, ZipMismatchError, zip_size, zip_stream


def _entry(name: str, data: bytes, modified: datetime | None = None) -> ZipEntry:
    return ZipEntry(name, len(data), zlib.crc32(data), modified)


def test_the_archive_reads_back_with_names_times_and_exact_size() -> None:
    files = {"IMG_1.jpg": b"a" * 70_000, "फ़ोटो 2.jpg": b"", "IMG_3.jpg": bytes(range(256)) * 10}
    taken = datetime(2026, 12, 1, 18, 30, 12, tzinfo=UTC)
    entries = [_entry(name, data, taken) for name, data in files.items()]

    archive = b"".join(
        zip_stream(
            (entry, [files[entry.name][i : i + 4096] for i in range(0, entry.size, 4096)])
            for entry in entries
        )
    )

    assert len(archive) == zip_size(entries)
    with zipfile.ZipFile(io.BytesIO(archive)) as opened:
        assert opened.testzip() is None
        assert {info.filename: opened.read(info) for info in opened.infolist()} == files
        first = opened.infolist()[0]
        assert first.date_time == (2026, 12, 1, 18, 30, 12)
        assert first.compress_type == zipfile.ZIP_STORED
        # No data descriptor: sizes are in the local header.
        assert first.flag_bits & 0x08 == 0


@pytest.mark.parametrize("actual", [b"abcd!", b"abc", b"abcX"])
def test_a_file_that_differs_from_its_header_is_refused(actual: bytes) -> None:
    with pytest.raises(ZipMismatchError):
        list(zip_stream([(_entry("a.jpg", b"abcd"), [actual])]))
