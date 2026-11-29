"""Twenty guests ask for a ZIP at once: three build at a time, in bounded memory, and nothing is lost."""

import threading
import time
import tracemalloc
import uuid
import zipfile
import zlib
from pathlib import Path

import psycopg
from disk_storage import DiskStorage
from harness import Guest, World, ok

from photo_api.container import build_container
from photo_api.core.jobs import JobKind
from photo_api.features.downloads.models import DownloadStatus
from photo_api.main import create_app
from support import make_settings

MEGABYTE = 1024 * 1024
GUESTS = 20
PHOTOS = 20
# 50 MB per ZIP, so holding a whole one for each of three builds would break the bound.
PHOTO_BYTES = 5 * MEGABYTE // 2
BUILDS = 3


def _ready_photos(database_url: str, storage: DiskStorage, event_id: str, folder_id: str) -> list[str]:
    ids: list[str] = []
    with psycopg.connect(database_url) as conn:
        for number in range(PHOTOS):
            photo_id = uuid.uuid4()
            data = bytes([number]) * PHOTO_BYTES
            storage.put(f"events/{event_id}/{photo_id}/preview", data, content_type="image/jpeg")
            conn.execute(
                """
                INSERT INTO photos (id, event_id, folder_id, filename, sha256, content_type, status, width,
                                    height, bytes_original, bytes_preview, crc_original, crc_preview)
                VALUES (%s, %s, %s, %s, %s, 'image/jpeg', 'ready', 10, 10, %s, %s, 0, %s)
                """,
                (
                    photo_id,
                    event_id,
                    folder_id,
                    f"IMG_{number:04}.jpg",
                    uuid.uuid4().hex * 2,
                    PHOTO_BYTES,
                    PHOTO_BYTES,
                    zlib.crc32(data),
                ),
            )
            ids.append(str(photo_id))
    return ids


def test_twenty_requests_at_once(world: World, tmp_path: Path) -> None:
    storage = DiskStorage(tmp_path)
    container = build_container(
        make_settings(database_url=world.database_url, zip_concurrency=BUILDS), storage=storage
    )
    app_world = World(create_app(container), container, world.storage, world.clock, world.database_url)
    studio = app_world.studio()
    event = studio.event()
    photos = _ready_photos(world.database_url, storage, event["id"], studio.folder(event)["id"])
    guests = [Guest.arrive(app_world, event, phone=f"90000000{i:02}") for i in range(GUESTS)]
    finished: list[list[str]] = []
    problems: list[str] = []
    sizes: list[int] = []

    def check(_key: str, path: Path) -> None:
        with zipfile.ZipFile(path) as archive:
            bad = archive.testzip()
            if bad is not None:
                problems.append(bad)
            finished.append(archive.namelist())
        sizes.append(path.stat().st_size)
        path.unlink()

    storage.on_complete = check
    asked = [ok(guest.client.post(f"{guest.base}/downloads", json={"photo_ids": photos})) for guest in guests]
    assert sorted(a["queue_position"] for a in asked) == list(range(1, GUESTS + 1))

    stop = threading.Event()
    tracemalloc.start()
    try:
        runner = threading.Thread(target=container.worker.run_forever, args=(stop, [JobKind.BUILD_ZIP]))
        baseline = tracemalloc.get_traced_memory()[0]
        tracemalloc.reset_peak()
        runner.start()
        deadline = time.monotonic() + 120
        while len(finished) < GUESTS and time.monotonic() < deadline:
            stop.wait(0.2)
        stop.set()
        runner.join(timeout=60)
        peak = tracemalloc.get_traced_memory()[1] - baseline
    finally:
        tracemalloc.stop()

    statuses = [
        ok(guest.client.get(f"{guest.base}/downloads/{a['id']}"))["status"]
        for guest, a in zip(guests, asked, strict=True)
    ]
    assert statuses == [DownloadStatus.READY] * GUESTS
    assert problems == []
    expected = [f"IMG_{number:04}.jpg" for number in range(PHOTOS)]
    assert [sorted(names) for names in finished] == [expected] * GUESTS
    assert min(sizes) > PHOTOS * PHOTO_BYTES
    # The target is 32 MB for each build running.
    assert peak < BUILDS * 32 * MEGABYTE, f"peak {peak / MEGABYTE:.0f} MB"
    # R2 requires every piece but the last to be the same size.
    for pieces in storage.part_sizes.values():
        assert set(pieces[:-1]) == {8 * MEGABYTE}
    print(f"peak memory for {BUILDS} builds: {peak / MEGABYTE:.0f} MB")
    container.close()
