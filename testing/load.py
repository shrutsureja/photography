#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx==0.29.0", "pillow==13.0.0", "psycopg[binary]==3.3.9"]
# ///
"""The busy hour of a wedding against the rehearsal stack, with the fake face engine.

Guests arrive over two minutes (enter, search, browse, download), twenty ZIPs are asked for at once, and the
worker processes newly uploaded photos throughout. Prints latencies, errors and container memory.

    testing/rehearsal.sh up && testing/rehearsal.sh run uv run --script testing/load.py
"""

import argparse
import asyncio
import random
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import httpx
import psycopg

from lib.api import API_PREFIX, ROOT, Api, ApiError, Json, sign_in, upload, wait_until_processed, wait_until_ready
from lib.env import require, require_local_url
from lib.images import CAMERA_SIZE, JPEG, PERSON_COLOURS, GeneratedImage, camera_photo, generate
from lib.measure import Containers, Recorder, wait_for_health

PERSONS = len(PERSON_COLOURS)
SELFIE_SIZE = (1536, 2048)
BATCH = 20
PARALLEL_UPLOADS = 4
THUMBNAILS = 12
BUSY_TRIES = 6


def person_of(index: int) -> int:
    """The couple are in four photos of ten; the rest share the others."""
    return 0 if index % 10 < 4 else 1 + index % (PERSONS - 1)


@dataclass(frozen=True)
class Event:
    id: str
    slug: str
    consent: str
    during_folder: str
    selfies: list[bytes]


@dataclass
class Visitor:
    """One phone: its own cookies."""

    http: httpx.AsyncClient
    bucket: httpx.AsyncClient
    record: Recorder
    base: str

    async def call(self, name: str, method: str, path: str, **kwargs: Json) -> Json:
        started = time.perf_counter()
        try:
            response = await self.http.request(method, self.base + path, **kwargs)
        except httpx.HTTPError as error:
            self.record.error(name, type(error).__name__)
            raise Abandoned from error
        if not response.is_success:
            self.record.error(name, f"{response.status_code} {response.json()['error']['code']}")
            raise Abandoned
        self.record.add(name, time.perf_counter() - started)
        return None if response.status_code == 204 else response.json()

    async def fetch(self, name: str, url: str) -> int:
        """Reads a bucket object and keeps none of it."""
        started, size = time.perf_counter(), 0
        try:
            async with self.bucket.stream("GET", url) as response:
                response.raise_for_status()
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
        except httpx.HTTPError as error:
            self.record.error(name, type(error).__name__)
            raise Abandoned from error
        self.record.add(name, time.perf_counter() - started)
        return size

    async def enter(self, event: Event, number: int) -> None:
        await self.call("event page", "GET", "")
        body = {"name": "link_opened", "properties": {"in_app": number % 2 == 0}}
        await self.call("track", "POST", "/track", json=body)
        entry = {"name": f"Load Guest {number}", "phone": f"91{number:08d}", "consent_version": event.consent}
        await self.call("enter", "POST", "/enter", json=entry)

    async def search(self, selfie: bytes) -> str:
        files = {"selfie": ("selfie.jpg", selfie, "image/jpeg")}
        started = time.perf_counter()
        for _ in range(BUSY_TRIES):
            try:
                response = await self.http.post(f"{self.base}/searches", files=files)
            except httpx.HTTPError as error:
                self.record.error("search", type(error).__name__)
                raise Abandoned from error
            if response.status_code != 503:
                break
            self.record.add("search answered busy", time.perf_counter() - started)
            await asyncio.sleep(int(response.headers.get("retry-after", "5")))
        if not response.is_success:
            self.record.error("search", f"{response.status_code} {response.json()['error']['code']}")
            raise Abandoned
        self.record.add("search (selfie to ids)", time.perf_counter() - started)
        return response.json()["search_id"]


class Abandoned(Exception):
    """The failure is recorded; this guest gives up."""


def visitor(record: Recorder, bucket: httpx.AsyncClient, slug: str) -> Visitor:
    base_url = require_local_url("API_PROXY_URL", require("API_PROXY_URL")) + API_PREFIX
    headers = {"X-Requested-With": "photo", "Origin": require("PUBLIC_BASE_URL")}
    http = httpx.AsyncClient(base_url=base_url, headers=headers, timeout=60)
    return Visitor(http, bucket, record, f"/public/events/{slug}")


async def browse_and_download(guest: Visitor, search_id: str, pause: random.Random) -> None:
    matches = await guest.call("my photos page", "GET", f"/searches/{search_id}/photos")
    shown = matches["items"][:THUMBNAILS]
    await asyncio.gather(*(guest.fetch("thumbnail (bucket)", photo["thumb_url"]) for photo in shown))
    await asyncio.sleep(pause.uniform(1, 5))
    page = await guest.call("all photos page", "GET", "/photos")
    await asyncio.gather(*(guest.fetch("thumbnail (bucket)", p["thumb_url"]) for p in page["items"][:THUMBNAILS]))
    if page["next_cursor"]:
        await guest.call("all photos page", "GET", "/photos", params={"cursor": page["next_cursor"]})
    await asyncio.sleep(pause.uniform(1, 5))
    if matches["items"]:
        chosen = pause.choice(matches["items"])
        await guest.fetch("preview (bucket)", chosen["preview_url"])
        link = await guest.call("download link", "POST", f"/photos/{chosen['id']}/download")
        await guest.fetch("original (bucket)", link["url"])


async def one_guest(guest: Visitor, event: Event, number: int, delay: float) -> bool:
    pause = random.Random(number)
    await asyncio.sleep(delay)
    try:
        await guest.enter(event, number)
        await asyncio.sleep(pause.uniform(1, 5))
        search_id = await guest.search(event.selfies[person_of(number)])
        await browse_and_download(guest, search_id, pause)
    except Abandoned:
        return False
    finally:
        await guest.http.aclose()
    return True


async def one_zip(guest: Visitor, search_id: str, quality: str, delay: float, timeout: float) -> bool:
    await asyncio.sleep(delay)
    started = time.perf_counter()
    body = {"scope": "matches", "search_id": search_id, "quality": quality}
    try:
        download = await guest.call("zip request", "POST", "/downloads", json=body)
        while download["status"] != "ready":
            if download["status"] in {"failed", "expired"} or time.perf_counter() - started > timeout:
                guest.record.error(f"zip {quality}", f"stuck or ended as {download['status']}")
                return False
            await asyncio.sleep(2)
            download = await guest.call("zip poll", "GET", f"/downloads/{download['id']}")
        guest.record.add(f"zip ready, {quality}", time.perf_counter() - started)
        for part in download["parts"]:
            if await guest.fetch(f"zip fetch, {quality}", part["url"]) != part["bytes"]:
                guest.record.error(f"zip {quality}", "short file")
                return False
    except Abandoned:
        return False
    finally:
        await guest.http.aclose()
    return True


def add_background_faces(event_id: str, count: int) -> None:
    """Faces that match nobody, so a search scans as many rows as at a real wedding."""
    with psycopg.connect(require_local_url("DATABASE_URL", require("DATABASE_URL"))) as conn:
        photos = conn.execute("SELECT count(*) FROM photos WHERE event_id = %s", (event_id,)).fetchone()
        assert photos is not None
        conn.execute(
            """
            INSERT INTO faces (id, event_id, photo_id, model, embedding, bbox, det_score)
            SELECT gen_random_uuid(), p.event_id, p.id, 'fake-patches', v.embedding, '{0,0,0.01,0.01}', 0.5
            FROM photos p
            CROSS JOIN generate_series(1, %(each)s) AS copy
            CROSS JOIN LATERAL (
                SELECT ('[' || string_agg((random() - 0.5)::real::text, ',') || ']')::halfvec(512) AS embedding
                FROM generate_series(1, 512)
                WHERE copy > 0 AND p.id IS NOT NULL
            ) v
            WHERE p.event_id = %(event)s
            """,
            {"event": event_id, "each": count // photos[0]},
        )
        conn.execute("ANALYZE faces")


def set_up(studio: Api, photos: int, faces: int) -> Event:
    run = secrets.token_hex(3)
    event = studio.call("POST", "/events", json={"name": f"Load {run}", "event_date": "2026-12-01"})
    folders = {}
    for name in ("Ceremony", "Reception"):
        body = {"name": name, "visibility": "public"}
        folders[name] = studio.call("POST", f"/events/{event['id']}/folders", json=body)["id"]
    print(f"setting up: {photos} camera sized photos")
    ids: set[str] = set()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for start in range(0, photos, BATCH):
            indexes = range(start, min(start + BATCH, photos))
            images = list(pool.map(lambda i: camera_photo(f"{run}-{i:04d}", person_of(i)), indexes))
            ids |= {ticket["photo_id"] for ticket in upload(studio, folders["Ceremony"], images)}
    started = time.monotonic()
    wait_until_processed(studio, event["id"], ids, timeout=1800)
    print(f"setting up: processing caught up {time.monotonic() - started:.0f}s after the last upload")
    add_background_faces(event["id"], faces)
    event = studio.call("PATCH", f"/events/{event['id']}", json={"status": "published", "browse_public": True})
    consent = Api().call("GET", f"/public/events/{event['slug']}")["consent_version"]
    selfies = [generate(f"{run}-selfie-{p}", p, SELFIE_SIZE, JPEG).data for p in range(PERSONS)]
    return Event(event["id"], event["slug"], consent, folders["Reception"], selfies)


def photos_to_upload(count: int) -> list[Path]:
    """Made beforehand, so that making them does not slow the machine down while we measure."""
    directory = ROOT / "testing/data/load"
    directory.mkdir(parents=True, exist_ok=True)
    run = secrets.token_hex(3)

    def write(index: int) -> Path:
        photo = camera_photo(f"{run}-late-{index:04d}", person_of(index))
        path = directory / f"late-{index:04d}.jpg"
        path.write_bytes(photo.data)
        return path

    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(write, range(count)))


def upload_during(studio: Api, folder_id: str, paths: list[Path], record: Recorder) -> set[str]:
    """The photographer's side, in small batches so processing starts at once."""
    sent: set[str] = set()
    for start in range(0, len(paths), PARALLEL_UPLOADS):
        chosen = paths[start : start + PARALLEL_UPLOADS]
        images = [_from_file(path) for path in chosen]
        started = time.perf_counter()
        try:
            sent |= {ticket["photo_id"] for ticket in upload(studio, folder_id, images)}
        except (ApiError, RuntimeError, httpx.HTTPError) as error:
            record.error("studio upload", type(error).__name__)
            continue
        record.add(f"upload of {PARALLEL_UPLOADS} originals", time.perf_counter() - started)
    return sent


def _from_file(path: Path) -> GeneratedImage:
    width, height = CAMERA_SIZE
    return GeneratedImage(path.name, JPEG, path.read_bytes(), width, height, 1, 0)


async def busy_hour(studio: Api, event: Event, paths: list[Path], args: argparse.Namespace) -> None:
    record = Recorder()
    limits = httpx.Limits(max_connections=200, max_keepalive_connections=50)
    async with httpx.AsyncClient(timeout=120, limits=limits) as bucket:
        zippers: list[tuple[Visitor, str, str]] = []
        for number in range(args.zips):
            guest = visitor(Recorder(), bucket, event.slug)
            await guest.enter(event, 10_000 + number)
            search_id = await guest.search(event.selfies[number % PERSONS])
            guest.record = record
            # One in four wants originals; not the couple's, whose share is far larger than a guest's.
            quality = "original" if number % 4 == 1 and number % PERSONS else "phone"
            zippers.append((guest, search_id, quality))

        containers = Containers()
        containers.restart("api", "worker", "zip-worker")
        wait_for_health(f"{require('API_PROXY_URL')}{API_PREFIX}/ready")
        containers.start()
        print(f"load: {args.guests} guests over {args.arrival}s, {args.zips} ZIPs at {args.zip_at}s, "
              f"{len(paths)} photos uploading and processing")
        started = time.monotonic()
        uploading = asyncio.create_task(asyncio.to_thread(upload_during, studio, event.during_folder, paths, record))
        guests = [
            one_guest(visitor(record, bucket, event.slug), event, n, n * args.arrival / args.guests)
            for n in range(args.guests)
        ]
        zips = [one_zip(g, s, q, args.zip_at, args.zip_timeout) for g, s, q in zippers]
        guest_results, zip_results = await asyncio.gather(asyncio.gather(*guests), asyncio.gather(*zips))
        served = time.monotonic() - started
        uploaded = await uploading
    progress_at_end = studio.call("GET", f"/events/{event.id}/progress")["counts"]
    wait_until_processed(studio, event.id, uploaded, timeout=1800)
    processed = time.monotonic() - started
    stats = studio.call("GET", f"/events/{event.id}/stats")

    print(record.table())
    print(containers.report())
    print(f"guests finished: {sum(guest_results)} of {args.guests}; ZIPs fetched: {sum(zip_results)} of {args.zips}")
    print(f"all guests and ZIPs done after {served:.0f}s, when photos stood at {progress_at_end}")
    print(f"{len(uploaded)} photos uploaded under load were all searchable after {processed:.0f}s "
          f"({len(uploaded) / processed * 60:.0f} a minute)")
    print(f"server side search: {stats['matching']['search_ms']}, query {stats['matching']['query_ms']}")
    print(f"faces scanned per search: {stats['library']['faces']}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--photos", type=int, default=300, help="in the event before guests arrive")
    parser.add_argument("--faces", type=int, default=30_000, help="extra faces that match nobody")
    parser.add_argument("--during", type=int, default=200, help="uploaded and processed during the load")
    parser.add_argument("--guests", type=int, default=200)
    parser.add_argument("--arrival", type=float, default=120)
    parser.add_argument("--zips", type=int, default=20)
    parser.add_argument("--zip-at", type=float, default=30)
    parser.add_argument("--zip-timeout", type=float, default=900)
    args = parser.parse_args()

    studio = Api()
    wait_until_ready(studio)
    sign_in(studio)
    event = set_up(studio, args.photos, args.faces)
    paths = photos_to_upload(args.during)
    asyncio.run(busy_hour(studio, event, paths, args))


if __name__ == "__main__":
    main()
