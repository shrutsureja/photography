#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx==0.29.0", "pillow==13.0.0", "psycopg[binary]==3.3.9"]
# ///
"""Many selfies at once against the real model, on the rehearsal stack: time, memory and `busy`.

    FACE_ENGINE=insightface testing/rehearsal.sh up
    testing/rehearsal.sh run uv run --script testing/selfie_burst.py

Uses the sample group photo that ships inside the insightface package (run `make setup-api` first).
"""

import argparse
import asyncio
import io
import secrets
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import psycopg
from PIL import Image

from lib.api import API_PREFIX, ROOT, Api, sign_in, upload, wait_until_processed, wait_until_ready
from lib.env import require, require_local_url
from lib.images import CAMERA_SIZE, JPEG, GeneratedImage
from lib.measure import Containers, Recorder, wait_for_health

SAMPLE = "apps/api/.venv/lib/python3.12/site-packages/insightface/data/images/t1.jpg"
# A 12 MP front camera held upright.
SELFIE_SIZE = (3024, 4032)
MODEL = "w600k_r50"
RETRY_ROUNDS = 12


def jpeg(image: Image.Image, name: str) -> GeneratedImage:
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=90)
    return GeneratedImage(name, JPEG, buffer.getvalue(), image.width, image.height, 1, 0)


def event_photo(group: Image.Image, name: str, index: int) -> GeneratedImage:
    """A 24 MP photo with the sample group in it, each one different."""
    canvas = Image.effect_noise(CAMERA_SIZE, 12).convert("RGB")
    width = 4200 + index % 7 * 200
    resized = group.resize((width, group.height * width // group.width), Image.Resampling.BICUBIC)
    canvas.paste(resized, (index % 5 * 100, index % 3 * 100))
    return jpeg(canvas, f"{name}.jpg")


def selfie(group: Image.Image, box: list[float]) -> bytes:
    """One person's face, filling a phone sized frame."""
    x1, y1, x2, y2 = (value * side for value, side in zip(box, group.size * 2, strict=True))
    half = (y2 - y1) * 0.9
    middle_x, middle_y = (x1 + x2) / 2, (y1 + y2) / 2
    cut = group.crop((round(middle_x - half * 0.75), round(middle_y - half), round(middle_x + half * 0.75), round(middle_y + half)))
    return jpeg(cut.resize(SELFIE_SIZE, Image.Resampling.BICUBIC), "selfie.jpg").data


def database() -> "psycopg.Connection[tuple[object, ...]]":
    return psycopg.connect(require_local_url("DATABASE_URL", require("DATABASE_URL")), autocommit=True)


def add_background_faces(event_id: str, count: int) -> None:
    """Faces that match nobody, so that each search scans a wedding's worth."""
    with database() as conn:
        row = conn.execute("SELECT count(*) FROM photos WHERE event_id = %s", (event_id,)).fetchone()
        assert row is not None
        conn.execute(
            """
            INSERT INTO faces (id, event_id, photo_id, model, embedding, bbox, det_score)
            SELECT gen_random_uuid(), p.event_id, p.id, %(model)s, v.embedding, '{0,0,0.01,0.01}', 0.5
            FROM photos p
            CROSS JOIN generate_series(1, %(each)s) AS copy
            CROSS JOIN LATERAL (
                SELECT ('[' || string_agg((random() - 0.5)::real::text, ',') || ']')::halfvec(512) AS embedding
                FROM generate_series(1, 512)
                WHERE copy > 0 AND p.id IS NOT NULL
            ) v
            WHERE p.event_id = %(event)s
            """,
            {"event": event_id, "model": MODEL, "each": count // int(str(row[0]))},
        )
        conn.execute("ANALYZE faces")


def guests(slug: str, consent: str, count: int, first: int) -> list[httpx.Cookies]:
    """Entered and consented beforehand: the burst is only the selfies."""
    cookies = []
    for number in range(first, first + count):
        guest = Api()
        entry = {"name": f"Burst {number}", "phone": f"92{number:08d}", "consent_version": consent}
        guest.call("POST", f"/public/events/{slug}/enter", json=entry)
        cookies.append(guest.cookies)
    return cookies


async def burst(slug: str, people: list[httpx.Cookies], selfies: list[bytes], record: Recorder) -> list[int]:
    """Everyone at the same moment; whoever hears `busy` waits as told and tries again."""
    base_url = require_local_url("API_PROXY_URL", require("API_PROXY_URL")) + API_PREFIX
    headers = {"X-Requested-With": "photo", "Origin": require("PUBLIC_BASE_URL")}
    matches: list[int] = []
    started = time.perf_counter()

    async def one(number: int, cookies: httpx.Cookies) -> None:
        files = {"selfie": ("selfie.jpg", selfies[number % len(selfies)], "image/jpeg")}
        async with httpx.AsyncClient(base_url=base_url, headers=headers, cookies=cookies, timeout=120) as http:
            for _ in range(RETRY_ROUNDS):
                asked = time.perf_counter()
                try:
                    response = await http.post(f"/public/events/{slug}/searches", files=files)
                except httpx.HTTPError as error:
                    record.error("selfie", type(error).__name__)
                    return
                if response.status_code != 503:
                    break
                record.add("answered busy", time.perf_counter() - asked)
                await asyncio.sleep(int(response.headers["retry-after"]))
            if not response.is_success:
                record.error("selfie", str(response.status_code))
                return
            record.add("accepted request", time.perf_counter() - asked)
            record.add("guest waited in all", time.perf_counter() - started)
            matches.append(response.json()["match_count"])

    await asyncio.gather(*(one(number, cookies) for number, cookies in enumerate(people)))
    return matches


def scenario(label: str, slug: str, people: list[httpx.Cookies], selfies: list[bytes], *, warm: bool) -> None:
    containers = Containers(("api", "worker"))
    containers.restart("api")
    wait_for_health(f"{require('API_PROXY_URL')}{API_PREFIX}/health")
    if warm:
        asyncio.run(burst(slug, people[:1], selfies, Recorder()))
    containers.start()
    record = Recorder()
    started = time.perf_counter()
    matches = asyncio.run(burst(slug, people, selfies, record))
    took = time.perf_counter() - started
    print(f"\n== {label}: {len(people)} selfies at once, all answered after {took:.1f}s")
    print(record.table())
    found = f"{min(matches)} to {max(matches)}" if matches else "none"
    print(f"{len(matches)} searches completed, matches per search {found}")
    print(containers.report())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--photos", type=int, default=40)
    parser.add_argument("--backlog", type=int, default=60, help="photos still processing in the last runs")
    parser.add_argument("--faces", type=int, default=30_000)
    args = parser.parse_args()

    group = Image.open(ROOT / SAMPLE).convert("RGB")
    studio = Api()
    wait_until_ready(studio)
    sign_in(studio)
    run = secrets.token_hex(3)
    event = studio.call("POST", "/events", json={"name": f"Burst {run}", "event_date": "2026-12-01"})
    body = {"name": "Ceremony", "visibility": "public"}
    folder = studio.call("POST", f"/events/{event['id']}/folders", json=body)["id"]

    [first] = upload(studio, folder, [jpeg(group, f"{run}-group.jpg")])
    with ThreadPoolExecutor(max_workers=4) as pool:
        images = list(pool.map(lambda i: event_photo(group, f"{run}-{i:03d}", i), range(args.photos + args.backlog)))
    print(f"processing {args.photos} photos of {len(images[0].data) / 1e6:.1f} MB with the real model")
    worker = Containers(("worker",))
    worker.restart("worker")
    worker.start()
    started = time.monotonic()
    ids = {ticket["photo_id"] for ticket in upload(studio, folder, images[: args.photos])}
    photos = wait_until_processed(studio, event["id"], ids | {first["photo_id"]}, timeout=1800)
    took = time.monotonic() - started
    found = sorted({photos[i]["face_count"] for i in ids})
    print(f"{len(ids)} photos searchable {took:.0f}s after the upload began, faces per photo {found}")
    print(worker.report())

    with database() as conn:
        boxes = conn.execute("SELECT bbox FROM faces WHERE photo_id = %s", (first["photo_id"],)).fetchall()
    selfies = [selfie(group, list(box)) for (box,) in boxes]
    add_background_faces(event["id"], args.faces)
    event = studio.call("PATCH", f"/events/{event['id']}", json={"status": "published"})
    slug = event["slug"]
    consent = Api().call("GET", f"/public/events/{slug}")["consent_version"]
    print(f"{len(selfies)} different selfies of {len(selfies[0]) / 1e6:.1f} MB each")

    scenario("just after a restart", slug, guests(slug, consent, 20, 0), selfies, warm=False)
    scenario("model warm", slug, guests(slug, consent, 20, 100), selfies, warm=True)
    scenario("more than the queue holds", slug, guests(slug, consent, 40, 200), selfies, warm=True)
    late = {ticket["photo_id"] for ticket in upload(studio, folder, images[args.photos :])}
    scenario("while photos are processing", slug, guests(slug, consent, 20, 300), selfies, warm=True)
    progress = studio.call("GET", f"/events/{event['id']}/progress")["counts"]
    print(f"photos when that run ended: {progress}")
    wait_until_processed(studio, event["id"], late, timeout=1800)
    stats = studio.call("GET", f"/events/{event['id']}/stats")
    print(f"\nserver side: selfie to face {stats['matching']['embed_ms']} ms, scan {stats['matching']['query_ms']} ms "
          f"over {stats['library']['faces']} faces")
    print(f"CPU seconds per photo: {stats['cost']['cpu_seconds_per_photo']}")


if __name__ == "__main__":
    main()
