import io
import uuid
import zipfile
from collections.abc import Generator
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

import psycopg
import pytest
from harness import Guest, Json, Studio, World, error_code, ok, person

from images import ASHA, BILAL, selfie
from photo_api.core.jobs import JobKind
from photo_api.core.ports import StorageError
from photo_api.features.downloads.models import Part
from photo_api.worker.timing import LEASE


@dataclass
class Party:
    studio: Studio
    event: Json
    public: Json
    private: Json
    mine: list[str]
    other: str
    secret: str
    originals: dict[str, bytes]


@pytest.fixture
def party(world: World) -> Party:
    studio = world.studio()
    event = studio.event()
    public = studio.folder(event, "Ceremony", "public")
    private = studio.folder(event, "Family", "private")
    pictures = [person(ASHA, 1), person(ASHA, 2), person(BILAL, 3), person(ASHA, 4)]
    mine_a, mine_b, other = studio.upload(public, *pictures[:3])
    (secret,) = studio.upload(private, pictures[3])
    originals = dict(zip([mine_a, mine_b, other, secret], pictures, strict=True))
    return Party(studio, event, public, private, [mine_a, mine_b], other, secret, originals)


@pytest.fixture
def db(world: World) -> Generator[psycopg.Connection[tuple[object, ...]]]:
    with psycopg.connect(world.database_url, autocommit=True) as conn:
        yield conn


def _ask(guest: Guest, **body: Json) -> Json:
    return ok(guest.client.post(f"{guest.base}/downloads", json=body))


def _poll(guest: Guest, download: Json) -> Json:
    return ok(guest.client.get(f"{guest.base}/downloads/{download['id']}"))


def _matches(guest: Guest, quality: str = "phone") -> Json:
    return _ask(guest, scope="matches", search_id=guest.search(selfie(ASHA)), quality=quality)


def _key(url: str) -> str:
    return unquote(urlsplit(url).path.lstrip("/"))


def _unzip(world: World, download: Json) -> list[dict[str, bytes]]:
    found: list[dict[str, bytes]] = []
    for part in download["parts"]:
        data = world.storage.get(_key(part["url"]))
        assert len(data) == part["bytes"]
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            assert archive.testzip() is None
            found.append({name: archive.read(name) for name in archive.namelist()})
        assert len(found[-1]) == part["photo_count"]
    return found


def _zip_keys(world: World) -> list[str]:
    return [key for key in world.storage.objects if "/downloads/" in key]


def _retry_all(world: World, db: psycopg.Connection[tuple[object, ...]]) -> None:
    for _ in range(5):
        db.execute("UPDATE jobs SET run_after = now() WHERE status = 'queued'")
        world.process_all()


def test_all_my_photos_at_phone_size(world: World, party: Party) -> None:
    guest = Guest.arrive(world, party.event)

    asked = _matches(guest)

    assert (asked["status"], asked["queue_position"], asked["photo_count"]) == ("queued", 1, 2)
    assert asked["parts"] == []
    world.process_all()
    ready = _poll(guest, asked)
    assert (ready["status"], ready["percent"], ready["queue_position"]) == ("ready", None, None)
    (files,) = _unzip(world, ready)
    previews = {
        world.storage.objects[f"events/{party.event['id']}/{photo}/preview"].data for photo in party.mine
    }
    assert set(files.values()) == previews
    assert sorted(files) == ["IMG_0000.jpg", "IMG_0001.jpg"]
    assert ready["bytes"] == sum(part["bytes"] for part in ready["parts"])
    assert world.storage.uploads == {}
    stats = party.studio.stats(party.event)
    assert (stats["cost"]["zip_requests"], stats["cost"]["zips_ready"]) == (1, 1)
    assert stats["cost"]["zip_bytes"] > 0
    assert stats["funnel"]["downloaded"] == 1


def test_originals_of_chosen_photos_are_byte_for_byte(world: World, party: Party) -> None:
    guest = Guest.arrive(world, party.event)

    asked = _ask(guest, photo_ids=[party.other, party.mine[0]], quality="original")
    world.process_all()

    (files,) = _unzip(world, _poll(guest, asked))
    assert sorted(files.values()) == sorted([party.originals[party.other], party.originals[party.mine[0]]])
    # Two photos share a file name (each folder upload numbers from zero): both survive.
    both = _ask(Guest.arrive(world, party.event), photo_ids=party.mine, quality="original")
    assert both["photo_count"] == 2


def test_a_large_set_is_split_into_complete_zip_files(world: World, party: Party) -> None:
    world.container.zip_builder.file_limit = 1
    guest = Guest.arrive(world, party.event)

    asked = _ask(guest, photo_ids=[*party.mine, party.other])
    world.process_all()

    ready = _poll(guest, asked)
    files = _unzip(world, ready)
    assert [part["part"] for part in ready["parts"]] == [1, 2, 3]
    assert sum(len(f) for f in files) == 3
    assert len({body for part in files for body in part.values()}) == 3


def test_only_the_asking_session_sees_a_download(world: World, party: Party) -> None:
    owner = Guest.arrive(world, party.event, phone="9000000001")
    same_phone = Guest.arrive(world, party.event, phone="9000000001")
    asked = _matches(owner)
    world.process_all()
    url = f"/downloads/{asked['id']}"

    assert same_phone.client.get(f"{same_phone.base}{url}").status_code == 404
    elsewhere = party.studio.event("Another")
    stranger = Guest.arrive(world, elsewhere)
    assert stranger.client.get(f"{stranger.base}{url}").status_code == 404
    assert world.client().get(f"{owner.base}{url}").status_code == 401


def test_only_viewable_photos_can_be_asked_for(world: World, party: Party) -> None:
    guest = Guest.arrive(world, party.event)
    other_guests_search = Guest.arrive(world, party.event).search(selfie(ASHA))
    foreign_event = party.studio.event("Another")
    (foreign,) = party.studio.upload(party.studio.folder(foreign_event), person(ASHA, 9))
    url = f"{guest.base}/downloads"

    for body in (
        {"photo_ids": [party.secret]},
        {"photo_ids": [party.mine[0], party.secret]},
        {"photo_ids": [foreign]},
        {"photo_ids": [str(uuid.uuid4())]},
        {"scope": "matches", "search_id": other_guests_search},
    ):
        assert guest.client.post(url, json=body).status_code == 404, body
    party.studio.update(party.event, browse_public=False)
    assert guest.client.post(url, json={"photo_ids": [party.other]}).status_code == 404
    guest.search(selfie(ASHA))
    assert _ask(guest, photo_ids=[party.mine[0]])["status"] == "queued"


@pytest.mark.parametrize("when", ["queued", "ready"])
@pytest.mark.parametrize("change", ["private folder", "new code", "deleted photo", "not me"])
def test_losing_access_ends_the_download(world: World, party: Party, change: str, when: str) -> None:
    code = party.studio.unlock_code(party.event)
    party.studio.update(party.event, browse_public=False)
    guest = Guest.arrive(world, party.event)
    if change == "new code":
        # The private photo is only reachable through the unlock being rotated away.
        ok(guest.unlock(code))
    search_id = guest.search(selfie(ASHA))
    asked = _ask(guest, scope="matches", search_id=search_id)
    assert asked["photo_count"] == (3 if change == "new code" else 2)
    if when == "ready":
        world.process_all()
        assert _poll(guest, asked)["status"] == "ready"

    if change == "private folder":
        folder = f"/api/v1/folders/{party.public['id']}"
        ok(party.studio.client.patch(folder, json={"visibility": "private"}))
    elif change == "new code":
        party.studio.unlock_code(party.event)
    elif change == "deleted photo":
        ok(party.studio.client.delete(f"/api/v1/photos/{party.mine[0]}"), 204)
    else:
        feedback = {"verdict": "not_me", "photo_id": party.mine[0]}
        ok(guest.client.post(f"{guest.base}/searches/{search_id}/feedback", json=feedback), 204)
    if when == "queued":
        world.process_all()

    ended = _poll(guest, asked)
    assert (ended["status"], ended["parts"]) == ("expired", [])
    assert _zip_keys(world) == []
    assert world.storage.uploads == {}


def test_access_lost_while_building_ends_it(
    world: World, party: Party, monkeypatch: pytest.MonkeyPatch
) -> None:
    guest = Guest.arrive(world, party.event)
    asked = _matches(guest)
    complete = world.storage.complete_multipart

    def hide_then_finish(key: str, upload_id: str, tags: list[str]) -> None:
        folder = f"/api/v1/folders/{party.public['id']}"
        ok(party.studio.client.patch(folder, json={"visibility": "private"}))
        complete(key, upload_id, tags)

    monkeypatch.setattr(world.storage, "complete_multipart", hide_then_finish)

    world.process_all()

    assert _poll(guest, asked)["status"] == "expired"
    assert _zip_keys(world) == []


def test_asking_again_reuses_it_and_one_build_runs_per_session(world: World, party: Party) -> None:
    guest = Guest.arrive(world, party.event)
    first = _ask(guest, photo_ids=party.mine)

    assert _ask(guest, photo_ids=party.mine[::-1])["id"] == first["id"]
    busy = guest.client.post(f"{guest.base}/downloads", json={"photo_ids": [party.other]})
    assert error_code(busy) == (409, "download_in_progress")
    assert busy.json()["error"]["details"] == {"id": first["id"]}
    different = guest.client.post(
        f"{guest.base}/downloads", json={"photo_ids": party.mine, "quality": "original"}
    )
    assert different.status_code == 409

    world.process_all()

    assert _ask(guest, photo_ids=party.mine)["id"] == first["id"]
    assert _ask(guest, photo_ids=[party.other])["id"] != first["id"]
    with psycopg.connect(world.database_url) as conn:
        assert conn.execute("SELECT count(*) FROM jobs WHERE kind = 'build_zip'").fetchone() == (2,)


def test_small_builds_go_first(world: World, party: Party) -> None:
    big = Guest.arrive(world, party.event, phone="9000000001")
    small = Guest.arrive(world, party.event, phone="9000000002")
    first = _ask(big, photo_ids=[*party.mine, party.other], quality="original")
    second = _ask(small, photo_ids=[party.other])

    assert second["queue_position"] == 1
    assert _poll(big, first)["queue_position"] == 2
    assert world.container.worker.run_once([JobKind.BUILD_ZIP])
    assert _poll(small, second)["status"] == "ready"
    assert _poll(big, first)["status"] == "queued"


def test_zip_jobs_do_not_wait_behind_photo_processing(world: World, party: Party) -> None:
    guest = Guest.arrive(world, party.event)
    party.studio.upload(party.public, person(ASHA, 77), process=False)
    asked = _ask(guest, photo_ids=party.mine)

    assert world.container.worker.run_once([JobKind.BUILD_ZIP])

    assert _poll(guest, asked)["status"] == "ready"
    lanes = world.container.worker.lanes([JobKind.PROCESS_PHOTO, JobKind.BUILD_ZIP])
    assert (lanes.count(JobKind.PROCESS_PHOTO), lanes.count(JobKind.BUILD_ZIP)) == (1, 3)


def test_limits(world: World, party: Party, db: psycopg.Connection[tuple[object, ...]]) -> None:
    guest = Guest.arrive(world, party.event)
    url = f"{guest.base}/downloads"
    bodies: tuple[dict[str, Json], ...] = (
        {},
        {"photo_ids": []},
        {"photo_ids": [str(uuid.uuid4()) for _ in range(501)]},
        {"scope": "matches"},
        {"photo_ids": party.mine, "scope": "matches", "search_id": str(uuid.uuid4())},
        {"photo_ids": party.mine, "quality": "huge"},
    )
    for body in bodies:
        assert guest.client.post(url, json=body).status_code == 422, body
    nobody = guest.search(selfie(180))
    empty = guest.client.post(url, json={"scope": "matches", "search_id": nobody})
    assert error_code(empty) == (422, "nothing_to_download")

    db.execute("UPDATE photos SET bytes_original = 3000000000")

    large = guest.client.post(url, json={"photo_ids": party.mine, "quality": "original"})
    assert error_code(large) == (422, "download_too_large")
    assert _ask(guest, photo_ids=party.mine)["status"] == "queued"


def test_a_storage_failure_is_retried_without_leftovers(
    world: World,
    party: Party,
    db: psycopg.Connection[tuple[object, ...]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guest = Guest.arrive(world, party.event)
    asked = _matches(guest)
    working = world.storage.upload_part

    def down(*_args: object) -> str:
        raise StorageError("down")

    monkeypatch.setattr(world.storage, "upload_part", down)
    world.process_all()
    assert _poll(guest, asked)["status"] == "queued"
    assert world.storage.uploads == {}

    monkeypatch.setattr(world.storage, "upload_part", working)
    _retry_all(world, db)

    assert len(_unzip(world, _poll(guest, asked))[0]) == 2
    assert len(_zip_keys(world)) == 1


def test_three_failures_then_failed_and_a_new_request_starts_over(
    world: World, party: Party, db: psycopg.Connection[tuple[object, ...]]
) -> None:
    guest = Guest.arrive(world, party.event)
    # The stored preview no longer matches what was recorded.
    key = f"events/{party.event['id']}/{party.mine[0]}/preview"
    world.storage.put(key, b"different", content_type="image/jpeg")
    asked = _matches(guest)

    _retry_all(world, db)

    assert _poll(guest, asked)["status"] == "failed"
    assert _zip_keys(world) == []
    assert world.storage.uploads == {}
    again = _ask(guest, photo_ids=party.mine)
    assert again["id"] != asked["id"]


def test_a_crashed_build_aborts_its_upload_and_starts_again(
    world: World, party: Party, db: psycopg.Connection[tuple[object, ...]]
) -> None:
    guest = Guest.arrive(world, party.event)
    asked = _matches(guest)
    # A worker claims the job, writes part of a file and dies.
    job = world.container.jobs.claim(LEASE, [JobKind.BUILD_ZIP])
    assert job is not None
    key = f"events/{party.event['id']}/downloads/{asked['id']}/half"
    upload_id = world.storage.create_multipart(key, content_type="application/zip")
    world.storage.upload_part(key, upload_id, 1, b"half a zip")
    repository = world.container.zip_builder._downloads  # pyright: ignore[reportPrivateUsage]
    repository.start_build(uuid.UUID(asked["id"]))
    repository.set_parts(uuid.UUID(asked["id"]), [Part(key, upload_id, 0, 2)])
    assert _poll(guest, asked)["status"] == "building"
    assert world.process_all() == 0

    db.execute("UPDATE jobs SET lease_until = now() - interval '1 second' WHERE status = 'running'")
    assert world.process_all() == 1

    assert upload_id not in world.storage.uploads
    assert len(_unzip(world, _poll(guest, asked))[0]) == 2
    assert len(_zip_keys(world)) == 1


def test_downloads_expire_after_48_hours(world: World, party: Party) -> None:
    guest = Guest.arrive(world, party.event)
    asked = _matches(guest)
    world.process_all()
    world.clock.advance(hours=47)
    assert world.container.downloads.clean_up() == 0
    assert _poll(guest, asked)["status"] == "ready"

    world.clock.advance(hours=2)
    world.container.downloads.clean_up()

    assert _zip_keys(world) == []
    assert _poll(guest, asked)["status"] == "expired"


@pytest.mark.parametrize("how", ["erase", "purge"])
def test_erasing_or_purging_removes_the_files(world: World, party: Party, how: str) -> None:
    guest = Guest.arrive(world, party.event)
    asked = _matches(guest)
    world.process_all()
    assert _zip_keys(world)

    if how == "erase":
        ok(guest.client.delete(f"{guest.base}/session/data"), 204)
        assert _poll(guest, asked)["status"] == "expired"
    else:
        world.container.event_admin.purge(party.event["slug"])
    world.container.downloads.clean_up()

    assert _zip_keys(world) == []
