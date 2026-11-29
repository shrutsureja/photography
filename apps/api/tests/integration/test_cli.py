import io
import json
import re
import sys
import threading
from pathlib import Path

import pytest
from harness import Guest, Studio, World, ok, person

from images import ASHA, BILAL, selfie
from photo_api import cli
from photo_api.adapters.face.fake import FakeFaceEngine
from photo_api.container import Container, build_container
from photo_api.core.ports import StorageError
from photo_api.settings import Settings
from photo_api.worker.loop import Worker

CONTRACT = Path(__file__).resolve().parents[4] / "docs" / "architecture" / "api-contract.md"


@pytest.fixture(autouse=True)
def environment(world: World, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The CLI builds its own container from the environment; only the bucket is swapped."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", world.database_url)
    monkeypatch.setenv("STORAGE_BUCKET", "photos")
    monkeypatch.setenv("FACE_ENGINE", "fake")

    def with_memory_storage(settings: Settings) -> Container:
        return build_container(settings, storage=world.storage)

    monkeypatch.setattr(cli, "build_container", with_memory_storage)


@pytest.fixture
def studio(world: World) -> Studio:
    return world.studio()


@pytest.fixture
def photo_directory(tmp_path: Path) -> Path:
    root = tmp_path / "card"
    (root / "day2").mkdir(parents=True)
    (root / ".trash").mkdir()
    (root / "a.jpg").write_bytes(person(ASHA, 1))
    (root / "day2" / "B.JPEG").write_bytes(person(BILAL, 2))
    (root / "day2" / "copy of a.jpg").write_bytes(person(ASHA, 1))
    (root / ".trash" / "deleted.jpg").write_bytes(person(ASHA, 3))
    (root / "notes.txt").write_text("not a photo")
    (root / "empty.png").write_bytes(b"")
    with (root / "huge.jpg").open("wb") as handle:
        handle.truncate(61 * 1024 * 1024)
    return root


def _ingest(event_slug: str, folder: str, directory: Path) -> int:
    return cli.main(["ingest", "--event", event_slug, "--folder", folder, str(directory)])


def test_ingest_uploads_a_directory_and_can_be_repeated(
    world: World, studio: Studio, photo_directory: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    event = studio.event()
    studio.folder(event, "Ceremony")

    assert _ingest(event["slug"], "Ceremony", photo_directory) == 0
    first = capsys.readouterr().out
    assert _ingest(event["slug"], "Ceremony", photo_directory) == 0
    second = capsys.readouterr().out
    world.process_all()

    assert "done: 5 found, 2 uploaded, 1 already there, 2 skipped, 0 failed" in first
    assert "done: 5 found, 0 uploaded, 3 already there, 2 skipped, 0 failed" in second
    photos = studio.photos(event)
    assert sorted(p["filename"] for p in photos.values()) == ["B.JPEG", "a.jpg"]
    assert {p["status"] for p in photos.values()} == {"ready"}
    assert len(Guest.arrive(world, event).matched_ids(selfie(ASHA))) == 1


def test_ingest_continues_after_an_interrupted_upload(
    world: World,
    studio: Studio,
    photo_directory: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    event = studio.event()
    studio.folder(event, "Ceremony")
    working = world.storage.put

    def down(*_args: object, **_kwargs: object) -> None:
        raise StorageError("network")

    monkeypatch.setattr(world.storage, "put", down)
    assert _ingest(event["slug"], "Ceremony", photo_directory) == 1
    monkeypatch.setattr(world.storage, "put", working)

    assert _ingest(event["slug"], "Ceremony", photo_directory) == 0

    assert "2 uploaded" in capsys.readouterr().out
    assert len(studio.photos(event)) == 2


def test_ingest_needs_a_real_folder_and_directory(
    studio: Studio, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    event = studio.event()
    studio.folder(event, "Ceremony")

    assert _ingest(event["slug"], "Nope", tmp_path) == 1
    assert _ingest(event["slug"], "Ceremony", tmp_path / "missing") == 1

    errors = capsys.readouterr().err
    assert "has a folder with that name" in errors
    assert "is not a directory" in errors


def test_purge_asks_first(
    studio: Studio, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    event = studio.event()
    studio.upload(studio.folder(event), person(ASHA))

    monkeypatch.setattr(sys, "stdin", io.StringIO("something else\n"))
    assert cli.main(["event", "purge", event["slug"]]) == 1
    monkeypatch.setattr(sys, "stdin", io.StringIO(f"{event['slug']}\n"))
    assert cli.main(["event", "purge", event["slug"]]) == 0
    assert cli.main(["event", "list"]) == 0

    out = capsys.readouterr().out
    assert "nothing deleted" in out
    assert "deleted 1 faces, 0 matches and 0 guests" in out
    assert "1 photos, 0 faces" in out
    assert ok(studio.client.get(f"/api/v1/events/{event['id']}"))["status"] == "draft"


def test_reindex_queues_ready_photos(studio: Studio, capsys: pytest.CaptureFixture[str]) -> None:
    event = studio.event()
    studio.upload(studio.folder(event), person(ASHA))

    assert cli.main(["reindex", "--event", "mistyped"]) == 1
    assert cli.main(["reindex", "--event", event["slug"]]) == 0

    assert "queued 1 photos" in capsys.readouterr().out


def test_worker_loads_the_model_then_runs(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def return_at_once(_worker: Worker, _stop: threading.Event, _kinds: object) -> None:
        return None

    monkeypatch.setattr(Worker, "run_forever", return_at_once)

    assert cli.main(["worker"]) == 0

    out = capsys.readouterr().out
    assert '"message": "face model fake-patches loaded"' in out
    assert '"message": "worker ready for process_photo and build_zip"' in out


def test_openapi_needs_no_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("DATABASE_URL")
    monkeypatch.delenv("STORAGE_BUCKET")
    out = tmp_path / "openapi.json"

    assert cli.main(["openapi", "--out", str(out)]) == 0
    capsys.readouterr()
    assert cli.main(["openapi"]) == 0

    schema = json.loads(capsys.readouterr().out)
    assert schema == json.loads(out.read_text())
    upload = schema["paths"]["/api/v1/public/events/{slug}/searches"]["post"]["requestBody"]
    assert "multipart/form-data" in upload["content"]


def test_the_generated_routes_are_exactly_the_contract(capsys: pytest.CaptureFixture[str]) -> None:
    documented: set[tuple[str, str]] = {("GET", "/health"), ("GET", "/ready")}
    for line in CONTRACT.read_text().splitlines():
        row = re.match(r"^\| ([A-Z]+) `(/[^`]+)` \|", line)
        if row:
            documented.add((row.group(1), re.sub(r"\{[^}]+\}", "{}", row.group(2))))

    assert cli.main(["openapi"]) == 0
    schema = json.loads(capsys.readouterr().out)
    generated = {
        (method.upper(), re.sub(r"\{[^}]+\}", "{}", path.removeprefix("/api/v1")))
        for path, operations in schema["paths"].items()
        for method in operations
    }

    assert generated == documented


def test_a_zip_only_worker_does_not_load_the_face_model(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    taken: list[object] = []

    def record(_worker: Worker, _stop: threading.Event, kinds: object) -> None:
        taken.append(kinds)

    def refuse(_engine: FakeFaceEngine) -> None:
        raise AssertionError("loaded")

    monkeypatch.setattr(Worker, "run_forever", record)
    monkeypatch.setattr(FakeFaceEngine, "load", refuse)

    assert cli.main(["worker", "--kinds", "build_zip"]) == 0
    with pytest.raises(SystemExit):
        cli.main(["worker", "--kinds", "build_video"])

    assert taken == [["build_zip"]]
    assert "worker ready for build_zip" in capsys.readouterr().out
