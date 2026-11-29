import io
import threading
import time
import uuid
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import psycopg
import pytest
from harness import Guest, Studio, World, ok, person
from PIL import Image

from images import ASHA, BILAL, Patch, picture, selfie
from photo_api.core.jobs import JobKind
from photo_api.core.ports import Face, StorageError
from photo_api.worker.models import ClaimedJob
from photo_api.worker.process_photo import PhotoProcessor
from photo_api.worker.timing import LEASE


@pytest.fixture
def studio(world: World) -> Studio:
    return world.studio()


@pytest.fixture
def db(world: World) -> Generator[psycopg.Connection[tuple[object, ...]]]:
    with psycopg.connect(world.database_url, autocommit=True) as conn:
        yield conn


def _expire_leases(db: psycopg.Connection[tuple[object, ...]]) -> None:
    db.execute("UPDATE jobs SET lease_until = now() - interval '1 second' WHERE status = 'running'")


def _run_retries(world: World, db: psycopg.Connection[tuple[object, ...]]) -> None:
    for _ in range(5):
        db.execute("UPDATE jobs SET run_after = now() WHERE status = 'queued'")
        world.process_all()


def _snapshot(world: World, db: psycopg.Connection[tuple[object, ...]]) -> tuple[object, ...]:
    faces = db.execute("SELECT id, photo_id, model, embedding::text, bbox FROM faces ORDER BY id").fetchall()
    photos = db.execute(
        """
        SELECT id, status, width, height, face_count, bytes_preview, bytes_thumb, ready_at, error
        FROM photos ORDER BY id
        """
    ).fetchall()
    objects = {key: stored.data for key, stored in world.storage.objects.items()}
    return faces, photos, objects


def _processor(world: World) -> PhotoProcessor:
    return world.container.processor


def _claim(world: World) -> ClaimedJob:
    job = world.container.jobs.claim(LEASE)
    assert job is not None
    return job


def test_processing_writes_variants_dimensions_faces_and_timings(
    world: World, studio: Studio, db: psycopg.Connection[tuple[object, ...]]
) -> None:
    event = studio.event()
    data = picture(
        Patch(ASHA, left=100, side=400),
        Patch(BILAL, left=900, side=400),
        size=(2400, 1200),
        orientation=6,
        taken="2026:12:01 19:15:30",
        gps=True,
    )

    (photo_id,) = studio.upload(studio.folder(event), data)

    photo = studio.photos(event)[photo_id]
    assert (photo["status"], photo["width"], photo["height"], photo["face_count"]) == ("ready", 1200, 2400, 2)
    assert photo["taken_at"] == "2026-12-01T13:45:30Z"
    prefix = f"events/{event['id']}/{photo_id}"
    assert sorted(world.storage.objects) == [f"{prefix}/{name}" for name in ("original", "preview", "thumb")]
    variants = (("preview", 2048, "JPEG", "image/jpeg"), ("thumb", 480, "WEBP", "image/webp"))
    for name, side, image_format, content_type in variants:
        stored = world.storage.objects[f"{prefix}/{name}"]
        copy = Image.open(io.BytesIO(stored.data))
        assert (copy.format, max(copy.size), stored.content_type) == (image_format, side, content_type)
        assert dict(copy.getexif()) == {}
    boxes = db.execute("SELECT bbox FROM faces").fetchall()
    assert all(0 <= value <= 1 for row in boxes for value in row[0])  # pyright: ignore
    recorded = db.execute("SELECT timings, ready_at >= uploaded_at FROM photos").fetchone()
    assert recorded is not None
    assert set(recorded[0]) == {"decode_s", "variants_s", "faces_s", "cpu_s"}  # pyright: ignore
    assert recorded[1] is True


def test_running_a_job_twice_changes_nothing(
    world: World, studio: Studio, db: psycopg.Connection[tuple[object, ...]]
) -> None:
    event = studio.event()
    (photo_id,) = studio.upload(studio.folder(event), person(ASHA), process=False)
    job = _claim(world)
    _processor(world).run(job)
    before = _snapshot(world, db)

    _processor(world).run(job)
    world.container.jobs.enqueue_processing(uuid.UUID(photo_id))
    assert world.process_all() == 1

    assert _snapshot(world, db) == before


def test_two_workers_never_process_one_job(
    world: World, studio: Studio, monkeypatch: pytest.MonkeyPatch
) -> None:
    event = studio.event()
    ids = studio.upload(studio.folder(event), *[person(ASHA, i) for i in range(1, 13)], process=False)
    seen: list[str] = []
    together = threading.Barrier(2, timeout=20)
    read = world.storage.get

    def recording_get(key: str) -> bytes:
        seen.append(key.split("/")[2])
        # Both workers hold a job at the same moment.
        together.wait()
        return read(key)

    monkeypatch.setattr(world.storage, "get", recording_get)

    with ThreadPoolExecutor(max_workers=2) as pool:
        counts = [future.result() for future in [pool.submit(world.process_all) for _ in range(2)]]

    assert sum(counts) == 12
    assert min(counts) > 0
    assert sorted(seen) == sorted(ids)


def test_a_claimed_job_is_not_claimed_again_while_leased(world: World, studio: Studio) -> None:
    event = studio.event()
    studio.upload(studio.folder(event), person(ASHA), process=False)

    _claim(world)

    assert world.container.jobs.claim(LEASE) is None


def test_a_crashed_workers_job_is_reclaimed(
    world: World, studio: Studio, db: psycopg.Connection[tuple[object, ...]]
) -> None:
    event = studio.event()
    (photo_id,) = studio.upload(studio.folder(event), person(ASHA), process=False)
    crashed = _claim(world)
    assert world.process_all() == 0

    _expire_leases(db)

    assert world.process_all() == 1
    assert studio.photos(event)[photo_id]["status"] == "ready"
    assert db.execute("SELECT status, attempts FROM jobs").fetchall() == [("done", crashed.attempts + 1)]


def test_a_worker_that_lost_its_lease_records_nothing(
    world: World, studio: Studio, db: psycopg.Connection[tuple[object, ...]]
) -> None:
    event = studio.event()
    studio.upload(studio.folder(event), person(ASHA), process=False)
    slow = _claim(world)
    _expire_leases(db)
    fast = _claim(world)

    _processor(world).run(slow)

    assert db.execute("SELECT status, attempts FROM jobs").fetchall() == [("running", fast.attempts)]
    assert db.execute("SELECT count(*) FROM faces").fetchone() == (0,)
    _processor(world).run(fast)
    assert db.execute("SELECT status FROM jobs").fetchall() == [("done",)]


def test_a_job_that_keeps_killing_the_worker_is_given_up(
    world: World, studio: Studio, db: psycopg.Connection[tuple[object, ...]]
) -> None:
    event = studio.event()
    (photo_id,) = studio.upload(studio.folder(event), person(ASHA), process=False)
    for _ in range(3):
        _claim(world)
        _expire_leases(db)

    world.process_all()

    photo = studio.photos(event)[photo_id]
    assert (photo["status"], photo["error"]) == ("failed", "processing_interrupted")


def test_three_attempts_then_failed_with_a_reason(
    world: World, studio: Studio, db: psycopg.Connection[tuple[object, ...]]
) -> None:
    event = studio.event()
    (photo_id,) = studio.upload(studio.folder(event), b"not really a jpeg", process=False)

    assert world.process_all() == 1
    assert studio.photos(event)[photo_id]["status"] == "uploaded"
    assert world.process_all() == 0, "the retry waits"
    _run_retries(world, db)

    photo = studio.photos(event)[photo_id]
    assert (photo["status"], photo["error"]) == ("failed", "unreadable")
    assert db.execute("SELECT status, attempts FROM jobs").fetchall() == [("failed", 3)]


def test_an_engine_failure_never_yields_a_ready_photo_without_faces(
    world: World, studio: Studio, db: psycopg.Connection[tuple[object, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    event = studio.event()
    engine = world.container.face_engine
    working = engine.detect_and_embed

    def broken(_image: Image.Image) -> list[Face]:
        raise RuntimeError("no model")

    monkeypatch.setattr(engine, "detect_and_embed", broken)
    (photo_id,) = studio.upload(studio.folder(event), person(ASHA))
    _run_retries(world, db)
    assert studio.photos(event)[photo_id]["error"] == "face_engine_error"

    monkeypatch.setattr(engine, "detect_and_embed", working)
    ok(studio.client.post(f"/api/v1/photos/{photo_id}/retry"))
    world.process_all()

    assert studio.photos(event)[photo_id]["face_count"] == 1


def test_a_storage_outage_is_retried(
    world: World, studio: Studio, db: psycopg.Connection[tuple[object, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    event = studio.event()
    read = world.storage.get

    def down(_key: str) -> bytes:
        raise StorageError("down")

    monkeypatch.setattr(world.storage, "get", down)
    (photo_id,) = studio.upload(studio.folder(event), person(ASHA))
    monkeypatch.setattr(world.storage, "get", read)

    _run_retries(world, db)

    assert studio.photos(event)[photo_id]["status"] == "ready"


def test_a_replaced_original_is_noticed(
    world: World, studio: Studio, db: psycopg.Connection[tuple[object, ...]]
) -> None:
    event = studio.event()
    (photo_id,) = studio.upload(studio.folder(event), person(ASHA), process=False)
    key = f"events/{event['id']}/{photo_id}/original"
    size = len(world.storage.objects[key].data)
    world.storage.put(key, bytes(size), content_type="image/jpeg")

    _run_retries(world, db)

    assert studio.photos(event)[photo_id]["error"] == "checksum_mismatch"
    retry = studio.client.post(f"/api/v1/photos/{photo_id}/retry")
    assert retry.json()["error"]["code"] == "reupload_required"


def test_a_photo_deleted_during_processing_leaves_nothing_behind(
    world: World, studio: Studio, monkeypatch: pytest.MonkeyPatch
) -> None:
    event = studio.event()
    (photo_id,) = studio.upload(studio.folder(event), person(ASHA), process=False)
    engine = world.container.face_engine
    working = engine.detect_and_embed

    def delete_meanwhile(image: Image.Image) -> list[Face]:
        ok(studio.client.delete(f"/api/v1/photos/{photo_id}"), 204)
        return working(image)

    monkeypatch.setattr(engine, "detect_and_embed", delete_meanwhile)

    world.process_all()

    assert world.storage.objects == {}
    assert studio.photos(event) == {}


def test_reindex_replaces_faces_while_photos_stay_visible(
    world: World, studio: Studio, db: psycopg.Connection[tuple[object, ...]]
) -> None:
    event = studio.event()
    (photo_id,) = studio.upload(studio.folder(event), person(ASHA))
    db.execute("UPDATE faces SET model = 'old-model'")
    db.execute("UPDATE photos SET face_model = 'old-model'")

    assert world.container.photos.reindex(event["slug"]) == 1
    assert studio.photos(event)[photo_id]["status"] == "ready"
    assert world.process_all() == 1

    guest = Guest.arrive(world, event)
    assert guest.matched_ids(selfie(ASHA)) == {photo_id}
    assert db.execute("SELECT count(*) FROM faces").fetchone() == (1,)


def test_a_purged_event_gets_no_new_faces(
    world: World, studio: Studio, db: psycopg.Connection[tuple[object, ...]]
) -> None:
    event = studio.event()
    folder = studio.folder(event)
    studio.upload(folder, person(ASHA, 1))
    guest = Guest.arrive(world, event)
    guest.search(selfie(ASHA))
    (waiting,) = studio.upload(folder, person(ASHA, 2), process=False)

    result = world.container.event_admin.purge(event["slug"])
    world.process_all()

    assert (result.faces, result.matches, result.guests) == (1, 1, 1)
    assert studio.photos(event)[waiting]["status"] == "ready"
    counts = db.execute(
        """
        SELECT (SELECT count(*) FROM faces), (SELECT count(*) FROM guests),
               (SELECT count(*) FROM search_matches),
               (SELECT count(*) FROM sessions WHERE kind = 'guest'),
               (SELECT count(*) FROM searches)
        """
    ).fetchone()
    assert counts == (0, 0, 0, 0, 1)
    assert guest.client.get(guest.base).status_code == 404
    assert world.container.photos.reindex(None) == 0


def test_the_loop_stops_when_asked_and_survives_errors(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    stop = threading.Event()
    calls: list[int] = []

    def flaky(_lease: timedelta, _kinds: object) -> None:
        calls.append(1)
        if len(calls) == 1:
            raise ConnectionError("database restarting")
        stop.set()

    monkeypatch.setattr(world.container.jobs, "claim", flaky)

    def no_pause(timeout: float | None = None) -> bool:
        return timeout is None

    monkeypatch.setattr(stop, "wait", no_pause)

    world.container.worker.run_forever(stop, [JobKind.PROCESS_PHOTO])

    assert len(calls) == 2


def test_a_purge_removes_a_search_saved_while_it_waits(
    world: World, studio: Studio, monkeypatch: pytest.MonkeyPatch
) -> None:
    event = studio.event()
    studio.upload(studio.folder(event), person(ASHA))
    guest = Guest.arrive(world, event)
    repository = world.container.search._repository  # pyright: ignore[reportPrivateUsage]
    saving = threading.Event()
    original = repository.add_matches

    def slow_add_matches(*args: object) -> None:
        original(*args)  # pyright: ignore[reportArgumentType]
        saving.set()
        # Long enough for the purge to reach the lock this transaction holds.
        time.sleep(0.5)

    monkeypatch.setattr(repository, "add_matches", slow_add_matches)
    with ThreadPoolExecutor(max_workers=1) as pool:
        search = pool.submit(guest.post_selfie, selfie(ASHA))
        assert saving.wait(timeout=10)
        world.container.event_admin.purge(event["slug"])
        assert search.result().status_code == 200

    with psycopg.connect(world.database_url) as conn:
        assert conn.execute("SELECT count(*) FROM search_matches").fetchone() == (0,)
