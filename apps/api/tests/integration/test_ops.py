import json
import logging

import pytest
from harness import Guest, World, ok, person

from images import ASHA, selfie
from photo_api.logs import JsonFormatter


def test_status_reports_queues_failures_and_search_times(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    folder = studio.folder(event)
    studio.upload(folder, person(ASHA, 1))
    Guest.arrive(world, event).search(selfie(ASHA))
    studio.upload(folder, person(ASHA, 2), process=False)

    status = ok(studio.client.get("/api/v1/ops/status"))

    assert status["queues"] == [
        {"kind": "process_photo", "queued": 1, "running": 0},
        {"kind": "build_zip", "queued": 0, "running": 0},
    ]
    assert status["oldest_job_age_seconds"] >= 0
    assert status["failures_last_hour"] == 0
    assert status["memory_bytes"] > 1_000_000
    assert status["disk_free_bytes"] > 0
    assert status["search_ms"]["p50"] <= status["search_ms"]["p95"]
    assert world.client().get("/api/v1/ops/status").status_code == 401


def test_log_lines_carry_the_event_and_job(world: World, caplog: pytest.LogCaptureFixture) -> None:
    caplog.handler.setFormatter(JsonFormatter())
    studio = world.studio()
    event = studio.event()
    with caplog.at_level(logging.INFO):
        studio.upload(studio.folder(event), person(ASHA))
        Guest.arrive(world, event)
        lines = [json.loads(line) for line in caplog.text.splitlines() if '"logger": "photo_api' in line]

    job = next(line for line in lines if line["message"] == "job handled")
    assert job["kind"] == "process_photo"
    assert job["job_id"]
    assert job["event_id"] == event["id"]
    guest = next(line for line in lines if line.get("route", "").endswith("/enter"))
    assert guest["event_id"] == event["id"]
    assert event["slug"] not in json.dumps(lines)
