"""Selfies, embeddings and secrets stay where docs/features/face-search.md says."""

import logging
import tempfile
from pathlib import Path
from typing import NoReturn

import psycopg
import pytest
from harness import PASSWORD, Guest, World, error_code, ok, person

from images import ASHA, Patch, picture, selfie
from photo_api.adapters.face.fake import fake_embedding
from photo_api.logs import configure_logging

SOURCE = Path(__file__).resolve().parents[2] / "src"


def _large_selfie() -> bytes:
    """Over the 1 MB at which a web framework would move an upload to a temporary file."""
    data = picture(Patch(ASHA), image_format="PNG")
    return data + bytes(3 * 1024 * 1024)


def test_a_large_selfie_never_touches_the_disk(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    studio = world.studio()
    event = studio.event()
    studio.upload(studio.folder(event), person(ASHA))
    guest = Guest.arrive(world, event)

    def refuse(*_args: object, **_kwargs: object) -> NoReturn:
        raise AssertionError("the selfie was written to a temporary file")

    monkeypatch.setattr(tempfile.SpooledTemporaryFile, "rollover", refuse)
    monkeypatch.setattr(tempfile, "mkstemp", refuse)
    monkeypatch.setattr(tempfile, "TemporaryFile", refuse)
    objects_before = set(world.storage.objects)

    assert ok(guest.post_selfie(_large_selfie()))["match_count"] == 1
    assert set(world.storage.objects) == objects_before


def test_an_oversized_selfie_is_refused(world: World) -> None:
    event = world.studio().event()
    guest = Guest.arrive(world, event)

    assert guest.post_selfie(bytes(10 * 1024 * 1024 + 1)).status_code == 413
    assert guest.post_selfie(bytes(12 * 1024 * 1024)).status_code == 413


@pytest.mark.parametrize(
    ("content", "headers"),
    [
        (b"{}", {"Content-Type": "application/json"}),
        (b"nonsense", {"Content-Type": "multipart/form-data; boundary=x"}),
        (b"--x--\r\n", {"Content-Type": "multipart/form-data; boundary=x"}),
    ],
)
def test_a_malformed_upload_is_a_validation_error(
    world: World, content: bytes, headers: dict[str, str]
) -> None:
    guest = Guest.arrive(world, world.studio().event())

    response = guest.client.post(f"{guest.base}/searches", content=content, headers=headers)

    assert error_code(response) == (422, "validation_error")


def test_no_endpoint_describes_or_returns_a_selfie_or_embedding(world: World) -> None:
    schema = world.app.openapi()
    properties = {
        name
        for component in schema["components"]["schemas"].values()
        for name in component.get("properties", {})
    }

    assert not [n for n in properties if "embedding" in n or "selfie" in n or "bbox" in n]


def test_logs_and_responses_hold_no_personal_data(world: World, caplog: pytest.LogCaptureFixture) -> None:
    configure_logging("DEBUG")
    logging.getLogger().addHandler(caplog.handler)
    studio = world.studio()
    event = studio.event()
    folder = studio.folder(event, visibility="private")
    studio.upload(folder, person(ASHA))
    code = studio.unlock_code(event)
    guest = Guest.arrive(world, event, phone="9812345678", name="Meera Iyer")
    ok(guest.unlock(code))
    search = guest.post_selfie(selfie(ASHA))
    search_id = ok(search)["search_id"]
    results = guest.client.get(f"{guest.base}/searches/{search_id}/photos")
    photo_id = ok(results)["items"][0]["id"]
    download = guest.download(photo_id)
    ok(download)
    guest.post_selfie(b"broken")
    stats = studio.client.get(f"/api/v1/events/{event['id']}/stats")
    tokens = [*guest.client.cookies.values(), *studio.client.cookies.values()]

    logged = "\n".join(
        record.getMessage()
        for record in caplog.records
        # The test client's own logger prints the URLs it requests.
        if not record.name.startswith(("httpx", "httpcore"))
    )
    component = f"{fake_embedding(0)[0]:.8g}"
    secrets = ["9812345678", "Meera", event["slug"], "memory://", code, PASSWORD, component, *tokens]
    assert "photo_api.request" in {record.name for record in caplog.records}
    assert [s for s in secrets if s in logged] == []
    bodies = search.text + results.text + stats.text
    assert component[:8] not in bodies
    assert "9812345678" not in bodies + download.text
    logging.getLogger().removeHandler(caplog.handler)


def test_the_database_holds_no_selfie_and_no_search_embedding(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    studio.upload(studio.folder(event), person(ASHA))
    guest = Guest.arrive(world, event)
    guest.search(selfie(ASHA))

    with psycopg.connect(world.database_url) as conn:
        columns = conn.execute(
            """
            SELECT table_name || '.' || column_name FROM information_schema.columns
            WHERE table_schema = 'public' AND (udt_name IN ('halfvec', 'vector', 'bytea'))
            """
        ).fetchall()
        faces = conn.execute("SELECT count(*) FROM faces").fetchone()

    assert columns == [("faces.embedding",)]
    assert faces == (1,)


def test_erasing_removes_searches_matches_and_consent(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    (photo,) = studio.upload(studio.folder(event), person(ASHA))
    studio.update(event, browse_public=False)
    guest = Guest.arrive(world, event)
    search_id = guest.search(selfie(ASHA))
    ok(
        guest.client.post(f"{guest.base}/searches/{search_id}/feedback", json={"verdict": "missing_photos"}),
        204,
    )

    ok(guest.client.delete(f"{guest.base}/session/data"), 204)

    session = guest.session()
    assert (session["consented"], session["last_search_id"]) == (False, None)
    assert guest.client.get(f"{guest.base}/searches/{search_id}/photos").status_code == 404
    assert guest.download(photo).status_code == 404
    assert error_code(guest.post_selfie(selfie(ASHA))) == (422, "consent_required")
    with psycopg.connect(world.database_url) as conn:
        left = conn.execute(
            """
            SELECT (SELECT count(*) FROM searches WHERE status = 'completed'),
                   (SELECT count(*) FROM search_matches), (SELECT count(*) FROM match_feedback),
                   (SELECT count(*) FROM guests WHERE consent_version IS NOT NULL)
            """
        ).fetchone()
    assert left == (0, 0, 0, 0)


def test_source_never_creates_the_extension_at_run_time() -> None:
    """The spike ran CREATE EXTENSION on every connection. Only the migration may."""
    offenders = [p.name for p in SOURCE.rglob("*.py") if "create extension" in p.read_text().lower()]

    assert offenders == []


# Reachable without any session, by design.
PUBLIC_ROUTES = {
    ("get", "/api/v1/health"),
    ("get", "/api/v1/ready"),
    ("post", "/api/v1/auth/login"),
    ("post", "/api/v1/auth/logout"),
    ("get", "/api/v1/public/events/{slug}"),
    ("post", "/api/v1/public/events/{slug}/enter"),
    ("post", "/api/v1/public/events/{slug}/track"),
}


def test_every_other_route_needs_a_session(world: World) -> None:
    """The spike let anyone list the server's folders and start indexing them."""
    studio = world.studio()
    event = studio.event()
    anonymous = world.client()
    some_id = "00000000-0000-0000-0000-000000000000"
    checked = 0
    for path, operations in world.app.openapi()["paths"].items():
        for method in operations:
            if (method, path) in PUBLIC_ROUTES:
                continue
            url = path.replace("{slug}", event["slug"])
            for parameter in ("event_id", "folder_id", "photo_id", "search_id"):
                url = url.replace(f"{{{parameter}}}", some_id)
            response = anonymous.request(method.upper(), url, json={})
            assert response.status_code in (401, 422), (method, path, response.text)
            if response.status_code == 422:
                # Body validation may run first; with a valid body the session check still applies.
                assert "fields" in response.json()["error"]["details"], (method, path)
            checked += 1
    assert checked >= 20


@pytest.mark.parametrize(
    "path", ["/fs/list", "/index/start", "/index/status", "/search", "/stats", "/img/1", "/photo/1"]
)
def test_the_spikes_routes_are_gone(world: World, path: str) -> None:
    assert world.client().get(path).status_code == 404
