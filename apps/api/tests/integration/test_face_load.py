"""The selfie queue is bounded, and the model loads when the API starts."""

import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from harness import Guest, World, error_code, person
from PIL import Image

from images import ASHA, selfie
from photo_api.core.ports import Face
from photo_api.http.face_gate import FaceGate
from support import CSRF_HEADERS


def test_a_full_queue_answers_busy_and_recovers(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    studio = world.studio()
    event = studio.event()
    studio.upload(studio.folder(event), person(ASHA))
    guest = Guest.arrive(world, event)
    world.app.state.face_gate = FaceGate(concurrency=1, max_waiting=0)
    engine = world.container.face_engine
    working = engine.detect_and_embed
    busy = threading.Event()
    release = threading.Event()

    def slow(image: Image.Image) -> list[Face]:
        busy.set()
        assert release.wait(timeout=20)
        return working(image)

    monkeypatch.setattr(engine, "detect_and_embed", slow)
    # One shared event loop, as in production.
    with TestClient(world.app, headers=CSRF_HEADERS, cookies=dict(guest.client.cookies)) as client:
        client_guest = Guest(client, guest.base)
        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(client_guest.post_selfie, selfie(ASHA))
            assert busy.wait(timeout=20)

            refused = client_guest.post_selfie(selfie(ASHA))

            release.set()
            assert first.result().status_code == 200
        assert error_code(refused) == (503, "busy")
        assert refused.headers["retry-after"] == "5"
        assert client_guest.post_selfie(selfie(ASHA)).status_code == 200


def test_the_api_loads_the_model_at_start(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    loaded = threading.Event()
    monkeypatch.setattr(world.container.face_engine, "load", loaded.set)

    with TestClient(world.app):
        assert loaded.wait(timeout=10)
