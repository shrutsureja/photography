"""Drives the API the way the web app does, with a real database, fake storage and the fake engine."""

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any  # Any: decoded JSON, checked by what each test asserts
from urllib.parse import unquote, urlsplit

import httpx2
from fastapi import FastAPI
from fastapi.testclient import TestClient

from images import Patch, picture
from photo_api.adapters.storage.memory import MemoryStorage
from photo_api.container import Container
from support import CSRF_HEADERS

Json = Any

PASSWORD = "correct horse battery"


@dataclass
class FakeClock:
    moment: datetime = field(default_factory=lambda: datetime.now(UTC))

    def now(self) -> datetime:
        return self.moment

    def advance(self, **delta: float) -> None:
        self.moment += timedelta(**delta)


def ok(response: httpx2.Response, status: int = 200) -> Json:
    assert response.status_code == status, f"{response.status_code}: {response.text}"
    return None if status == 204 else response.json()


def error_code(response: httpx2.Response) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]


def pages(client: TestClient, url: str, limit: int = 100) -> list[Json]:
    items: list[Json] = []
    cursor: str | None = None
    while True:
        params: dict[str, str | int] = {"limit": limit}
        if cursor:
            params["cursor"] = cursor
        body = ok(client.get(url, params=params))
        assert len(body["items"]) <= limit
        items.extend(body["items"])
        cursor = body["next_cursor"]
        if cursor is None:
            return items


@dataclass
class World:
    app: FastAPI
    container: Container
    storage: MemoryStorage
    clock: FakeClock
    database_url: str

    def client(self) -> TestClient:
        """A new browser: its own cookies."""
        return TestClient(self.app, base_url="http://testserver", headers=CSRF_HEADERS)

    def studio(self, email: str = "photographer@example.com") -> "Studio":
        self.container.auth.create_user(email, PASSWORD)
        client = self.client()
        ok(client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD}))
        return Studio(self, client)

    def process_all(self) -> int:
        count = 0
        while self.container.worker.run_once():
            count += 1
        return count

    def put_from_url(self, url: str, data: bytes, headers: Mapping[str, str]) -> None:
        """What a browser's PUT to a presigned URL does."""
        key = unquote(urlsplit(url).path.lstrip("/"))
        self.storage.put(key, data, content_type=headers["Content-Type"])


def upload_entry(data: bytes, filename: str = "IMG_0001.jpg") -> dict[str, Json]:
    return {
        "filename": filename,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "content_type": "image/jpeg",
    }


@dataclass
class Studio:
    world: World
    client: TestClient

    def event(self, name: str = "Priya & Arjun", *, publish: bool = True) -> Json:
        event = ok(self.client.post("/api/v1/events", json={"name": name, "event_date": "2026-12-01"}), 201)
        return self.update(event, status="published") if publish else event

    def update(self, event: Json, **changes: Json) -> Json:
        return ok(self.client.patch(f"/api/v1/events/{event['id']}", json=changes))

    def folder(self, event: Json, name: str = "Ceremony", visibility: str = "public") -> Json:
        body = {"name": name, "visibility": visibility}
        return ok(self.client.post(f"/api/v1/events/{event['id']}/folders", json=body), 201)

    def register(self, folder: Json, *photos: bytes) -> list[Json]:
        files = [upload_entry(data, f"IMG_{i:04}.jpg") for i, data in enumerate(photos)]
        return ok(self.client.post(f"/api/v1/folders/{folder['id']}/uploads", json={"files": files}))

    def upload(self, folder: Json, *photos: bytes, process: bool = True) -> list[str]:
        tickets = self.register(folder, *photos)
        for ticket, data in zip(tickets, photos, strict=True):
            self.world.put_from_url(ticket["put_url"], data, ticket["headers"])
        ids = [ticket["photo_id"] for ticket in tickets]
        ok(self.client.post("/api/v1/uploads/complete", json={"photo_ids": ids}))
        if process:
            self.world.process_all()
        return ids

    def photos(self, event: Json) -> dict[str, Json]:
        found = pages(self.client, f"/api/v1/events/{event['id']}/photos")
        return {photo["id"]: photo for photo in found}

    def unlock_code(self, event: Json) -> str:
        return ok(self.client.post(f"/api/v1/events/{event['id']}/unlock-code"))["code"]

    def stats(self, event: Json) -> Json:
        return ok(self.client.get(f"/api/v1/events/{event['id']}/stats"))


@dataclass
class Guest:
    client: TestClient
    base: str

    @classmethod
    def arrive(
        cls,
        world: World,
        event: Json,
        *,
        phone: str = "9876543210",
        consent: bool = True,
        name: str = "Meera",
    ) -> "Guest":
        client = world.client()
        base = f"/api/v1/public/events/{event['slug']}"
        public = ok(client.get(base))
        body = {
            "name": name,
            "phone": phone,
            "consent_version": public["consent_version"] if consent else None,
        }
        ok(client.post(f"{base}/enter", json=body))
        return cls(client, base)

    def session(self) -> Json:
        return ok(self.client.get(f"{self.base}/session"))

    def post_selfie(self, data: bytes) -> httpx2.Response:
        files = {"selfie": ("selfie.jpg", data, "image/jpeg")}
        return self.client.post(f"{self.base}/searches", files=files)

    def search(self, data: bytes) -> str:
        return ok(self.post_selfie(data))["search_id"]

    def matches(self, search_id: str, limit: int = 100) -> list[Json]:
        return pages(self.client, f"{self.base}/searches/{search_id}/photos", limit)

    def matched_ids(self, data: bytes) -> set[str]:
        return {photo["id"] for photo in self.matches(self.search(data))}

    def browse_ids(self) -> set[str]:
        return {photo["id"] for photo in pages(self.client, f"{self.base}/photos")}

    def download(self, photo_id: str) -> httpx2.Response:
        return self.client.post(f"{self.base}/photos/{photo_id}/download")

    def unlock(self, code: str) -> httpx2.Response:
        return self.client.post(f"{self.base}/unlock", json={"code": code})


def person(who: int, unique: int = 0, **options: Json) -> bytes:
    """A photo of one person, as the fake engine sees them."""
    return picture(Patch(who, **options), unique=unique)
