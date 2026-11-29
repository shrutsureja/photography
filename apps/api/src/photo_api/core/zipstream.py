"""A ZIP written front to back, with no seeking, no disk and no compression.

Photos are already compressed, so files are stored as they are. Each file's size and CRC are known
beforehand and go in its header: some phone unzippers reject stored files that put them afterwards.
No ZIP64, so an archive must stay under 4 GB and 65,535 files.
"""

import struct
import zlib
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime

_LOCAL = struct.Struct("<IHHHHHIIIHH")
_CENTRAL = struct.Struct("<IHHHHHHIIIHHHHHII")
_END = struct.Struct("<IHHHHIIH")
_UTF8_NAMES = 0x0800
_VERSION = 20
# A regular file readable by everyone, as Unix tools expect it.
_UNIX_FILE = 0o100644 << 16
_MADE_BY_UNIX = (3 << 8) | _VERSION


class ZipMismatchError(Exception):
    """A file's bytes do not have the size or CRC that its header already promised."""


@dataclass(frozen=True)
class ZipEntry:
    name: str
    size: int
    crc32: int
    modified: datetime | None = None


def _dos_time(moment: datetime | None) -> tuple[int, int]:
    if moment is None or not 1980 <= moment.year <= 2107:
        return 0, (1 << 5) | 1  # 1 January 1980
    time = (moment.hour << 11) | (moment.minute << 5) | (moment.second // 2)
    date = ((moment.year - 1980) << 9) | (moment.month << 5) | moment.day
    return time, date


def entry_overhead(name: str) -> int:
    """Bytes an entry adds to the archive beyond the file itself."""
    return _LOCAL.size + _CENTRAL.size + 2 * len(name.encode())


def zip_size(entries: Iterable[ZipEntry]) -> int:
    return _END.size + sum(entry.size + entry_overhead(entry.name) for entry in entries)


def zip_stream(files: Iterable[tuple[ZipEntry, Iterable[bytes]]]) -> Iterator[bytes]:
    directory: list[bytes] = []
    offset = 0
    for entry, chunks in files:
        name = entry.name.encode()
        time, date = _dos_time(entry.modified)
        header = _LOCAL.pack(
            0x04034B50,
            _VERSION,
            _UTF8_NAMES,
            0,
            time,
            date,
            entry.crc32,
            entry.size,
            entry.size,
            len(name),
            0,
        )
        yield header + name
        size, crc = 0, 0
        for chunk in chunks:
            size += len(chunk)
            crc = zlib.crc32(chunk, crc)
            yield chunk
        if (size, crc) != (entry.size, entry.crc32):
            raise ZipMismatchError("a stored file differs from what was recorded")
        directory.append(
            _CENTRAL.pack(
                0x02014B50,
                _MADE_BY_UNIX,
                _VERSION,
                _UTF8_NAMES,
                0,
                time,
                date,
                entry.crc32,
                entry.size,
                entry.size,
                len(name),
                0,
                0,
                0,
                0,
                _UNIX_FILE,
                offset,
            )
            + name
        )
        offset += len(header) + len(name) + size
    central = b"".join(directory)
    end = _END.pack(0x06054B50, 0, 0, len(directory), len(directory), len(central), offset, 0)
    yield central + end
