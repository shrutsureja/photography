"""A thin HTTP client for docs/architecture/api-contract.md, shared by seed and smoke."""

import os
import re
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any  # response shapes are only checked by how the scripts use them

import httpx

from lib.env import require, require_local_url
from lib.images import GeneratedImage

Json = Any  # Any: decoded JSON from the API
ROOT = Path(__file__).resolve().parents[2]
API_PREFIX = "/api/v1"
PAGE_LIMIT = 100
REGISTER_BATCH = 100
SECRET_PATH = re.compile(r"(/public/events/)[^/?]+")
FINISHED = frozenset({"ready", "failed"})


class ApiError(Exception):
    def __init__(self, method: str, path: str, response: httpx.Response) -> None:
        # Slugs are share tokens: keep them out of error output.
        safe_path = SECRET_PATH.sub(r"\1-", path)
        super().__init__(f"{method} {safe_path} -> {response.status_code} {response.text[:300]}")
        self.status = response.status_code


class Api:
    """One cookie jar, so one instance is one signed-in photographer or one guest."""

    def __init__(self) -> None:
        base = require_local_url("API_PROXY_URL", require("API_PROXY_URL"))
        self.origin = require("PUBLIC_BASE_URL")
        self._http = httpx.Client(
            base_url=base + API_PREFIX,
            timeout=60,
            headers={"X-Requested-With": "photo", "Origin": self.origin},
        )

    @property
    def cookies(self) -> httpx.Cookies:
        return self._http.cookies

    def send(self, method: str, path: str, **kwargs: Json) -> httpx.Response:
        return self._http.request(method, path, **kwargs)

    def call(self, method: str, path: str, **kwargs: Json) -> Json:
        response = self.send(method, path, **kwargs)
        if not response.is_success:
            raise ApiError(method, path, response)
        return None if response.status_code == 204 else response.json()

    def items(self, path: str, limit: int = PAGE_LIMIT, **params: str) -> Iterator[Json]:
        cursor: str | None = None
        while True:
            query: dict[str, str | int] = {"limit": limit, **params}
            if cursor:
                query["cursor"] = cursor
            page = self.call("GET", path, params=query)
            yield from page["items"]
            cursor = page["next_cursor"]
            if not cursor:
                return

    def search(self, slug: str, selfie: bytes) -> httpx.Response:
        files = {"selfie": ("selfie.jpg", selfie, "image/jpeg")}
        return self.send("POST", f"/public/events/{slug}/searches", files=files)


def wait_until_ready(api: Api) -> None:
    try:
        api.call("GET", "/ready")
    except httpx.ConnectError:
        sys.exit("The API is not reachable. Start 'make api' and 'make worker' first.")


def sign_in(api: Api) -> None:
    """Log in as the local photographer, creating the account with the CLI the first time."""
    email, password = require("SEED_EMAIL"), require("SEED_PASSWORD")
    credentials = {"email": email, "password": password}
    response = api.send("POST", "/auth/login", json=credentials)
    if response.is_success:
        return
    if response.status_code not in {400, 401, 404}:
        raise ApiError("POST", "/auth/login", response)
    command = ["uv", "--directory", str(ROOT / "apps/api"), "run", "photo", "user", "create"]
    # The CLI never takes a password as an argument. VIRTUAL_ENV is this script's, not the API's.
    environment = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}
    arguments = [*command, "--email", email, "--password-stdin"]
    subprocess.run(arguments, input=f"{password}\n", text=True, env=environment, check=True)
    api.call("POST", "/auth/login", json=credentials)


def upload(api: Api, folder_id: str, images: list[GeneratedImage]) -> list[dict[str, Json]]:
    """Register, PUT straight to the bucket, then complete. Returns the registrations in order."""
    registrations: list[dict[str, Json]] = []
    for start in range(0, len(images), REGISTER_BATCH):
        batch = images[start : start + REGISTER_BATCH]
        files = [
            {
                "filename": image.filename,
                "bytes": len(image.data),
                "sha256": image.sha256,
                "content_type": image.content_type,
            }
            for image in batch
        ]
        answers = api.call("POST", f"/folders/{folder_id}/uploads", json={"files": files})
        uploaded: list[str] = []
        for image, answer in zip(batch, answers, strict=True):
            if answer["action"] == "duplicate":
                continue
            put = httpx.put(answer["put_url"], content=image.data, headers=answer["headers"], timeout=60)
            if put.status_code != 200:
                raise RuntimeError(f"upload of {image.filename} to the bucket returned {put.status_code}")
            uploaded.append(answer["photo_id"])
        if uploaded:
            api.call("POST", "/uploads/complete", json={"photo_ids": uploaded})
        registrations.extend(answers)
    return registrations


def wait_for_zip(guest: Api, slug: str, download_id: str, timeout: float = 180) -> Json:
    """Polls the way the web app does, until the ZIP is ready."""
    deadline = time.monotonic() + timeout
    while True:
        download = guest.call("GET", f"/public/events/{slug}/downloads/{download_id}")
        if download["status"] == "ready":
            return download
        if download["status"] in {"failed", "expired"}:
            raise RuntimeError(f"the ZIP is {download['status']}")
        if time.monotonic() > deadline:
            raise RuntimeError(f"the ZIP is still {download['status']}. Is 'make zip-worker' running?")
        time.sleep(1)


def wait_until_processed(api: Api, event_id: str, photo_ids: set[str], timeout: float = 600) -> dict[str, Json]:
    deadline = time.monotonic() + timeout
    while True:
        photos = {photo["id"]: photo for photo in api.items(f"/events/{event_id}/photos")}
        waiting = [i for i in photo_ids if photos.get(i, {}).get("status") not in FINISHED]
        failed = [photos[i] for i in photo_ids if photos.get(i, {}).get("status") == "failed"]
        if failed:
            raise RuntimeError(f"{len(failed)} photos failed, first error: {failed[0]['error']}")
        if not waiting:
            return photos
        if time.monotonic() > deadline:
            raise RuntimeError(f"{len(waiting)} photos still unprocessed. Is 'make worker' running?")
        time.sleep(1)
