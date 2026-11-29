"""Error shape, CSRF, body limit and the import rule, on an app with no database."""

import json
import logging
import subprocess
import sys

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from photo_api.adapters.storage.memory import MemoryStorage
from photo_api.container import build_container
from photo_api.logs import JsonFormatter
from photo_api.main import create_app
from support import CSRF_HEADERS as HEADERS
from support import ORIGIN, make_settings


class Secretive(BaseModel):
    password: int


@pytest.fixture
def app() -> FastAPI:
    app = create_app(build_container(make_settings(), storage=MemoryStorage()))

    @app.post("/api/v1/echo/{slug}")
    def echo(slug: str, body: Secretive) -> None:
        raise RuntimeError(f"leaky {slug} {body.password}")

    return app


def test_health(app: FastAPI) -> None:
    response = TestClient(app).get("/api/v1/health")

    assert response.json() == {"status": "ok"}


def test_unknown_path_uses_error_shape(app: FastAPI) -> None:
    response = TestClient(app).get("/api/v1/nope")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Origin": ORIGIN},
        {"X-Requested-With": "photo"},
        {"X-Requested-With": "photo", "Origin": "https://evil.example"},
    ],
)
def test_state_changing_request_needs_header_and_origin(app: FastAPI, headers: dict[str, str]) -> None:
    response = TestClient(app).post("/api/v1/echo/abc", json={"password": 1}, headers=headers)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_failed"


def test_validation_error_does_not_echo_input(app: FastAPI) -> None:
    response = TestClient(app).post("/api/v1/echo/abc", json={"password": "hunter2"}, headers=HEADERS)

    assert response.status_code == 422
    assert response.json()["error"]["details"]["fields"][0]["field"] == "body.password"
    assert "hunter2" not in response.text


def test_unexpected_error_logs_no_message_or_path(app: FastAPI, caplog: pytest.LogCaptureFixture) -> None:
    caplog.handler.setFormatter(JsonFormatter())
    with caplog.at_level(logging.INFO):
        response = TestClient(app).post("/api/v1/echo/sharetoken", json={"password": 4321}, headers=HEADERS)

    assert response.status_code == 500
    request_id = response.headers["x-request-id"]
    assert response.json()["error"] == {
        "code": "internal_error",
        "message": "Something went wrong.",
        "details": {},
        "request_id": request_id,
    }
    ours = [json.loads(line) for line in caplog.text.splitlines() if '"logger": "photo_api' in line]
    assert {line["request_id"] for line in ours} == {request_id}
    request = next(line for line in ours if line["message"] == "request")
    assert (request["route"], request["status"], request["method"]) == ("/api/v1/echo/{slug}", 500, "POST")
    assert request["duration_ms"] >= 0
    text = json.dumps(ours)
    assert "RuntimeError" in text
    assert "sharetoken" not in text
    # The call stack quotes our source line, never the values in it.
    assert "leaky sharetoken" not in text
    assert "4321" not in text


def test_large_body_is_rejected(app: FastAPI) -> None:
    response = TestClient(app).post("/api/v1/echo/abc", content=b"x" * 1_000_001, headers=HEADERS)

    assert response.status_code == 413


def test_large_chunked_body_is_rejected(app: FastAPI) -> None:
    chunks = (b"x" * 400_000 for _ in range(3))

    response = TestClient(app).post("/api/v1/echo/abc", content=chunks, headers=HEADERS)

    assert response.status_code == 413


def test_importing_the_api_loads_no_face_libraries() -> None:
    code = (
        "import sys, photo_api.main;"
        "bad=[m for m in ('insightface','onnxruntime','cv2') if m in sys.modules];"
        "sys.exit(','.join(bad) if bad else 0)"
    )

    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)

    assert result.returncode == 0, result.stderr
