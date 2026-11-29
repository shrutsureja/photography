#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx==0.29.0", "pillow==13.0.0"]
# ///
"""Walk the whole product over HTTP and check the access rules on the way.

login -> upload -> processing -> guest entry -> search -> download -> ZIP -> statistics

Needs `make api`, `make worker` and `make zip-worker` with FACE_ENGINE=fake. Creates a new event every run.
"""

import io
import secrets
import zipfile

import httpx
from PIL import Image

from lib.api import Api, Json, sign_in, upload, wait_for_zip, wait_until_processed, wait_until_ready
from lib.images import PNG, WEBP, GeneratedImage, generate

ONLY_PRIVATE_PERSON = 5
PHONE_SIDE = 2048


def check(condition: bool, label: str) -> None:
    if not condition:
        raise SystemExit(f"FAIL {label}")
    print(f"ok   {label}")


def ids(photos: list[Json]) -> set[str]:
    return {photo["id"] for photo in photos}


def new_guest(slug: str, number: int, consent_version: Json) -> Api:
    guest = Api()
    entry = {"name": f"Smoke Guest {number}", "phone": f"900001{number:04d}", "consent_version": consent_version}
    guest.call("POST", f"/public/events/{slug}/enter", json=entry)
    return guest


def search(guest: Api, slug: str, selfie: GeneratedImage) -> tuple[str, set[str]]:
    response = guest.search(slug, selfie.data)
    if not response.is_success:
        raise SystemExit(f"FAIL selfie search returned {response.status_code} {response.text[:200]}")
    search_id = response.json()["search_id"]
    matches = list(guest.items(f"/public/events/{slug}/searches/{search_id}/photos"))
    check(response.json()["match_count"] == len(matches), "match_count equals the number of paged matches")
    return search_id, ids(matches)


def zip_entries(download: Json) -> dict[str, bytes]:
    """Every file of every part, with each ZIP's own checksums verified."""
    entries: dict[str, bytes] = {}
    for part in download["parts"]:
        response = httpx.get(part["url"], timeout=60)
        check(response.status_code == 200 and len(response.content) == part["bytes"], "a ZIP part downloads whole")
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            check(archive.testzip() is None, "the ZIP checksums are right")
            check(len(archive.namelist()) == part["photo_count"], "a part holds the photos it says it holds")
            entries.update({name: archive.read(name) for name in archive.namelist()})
    return entries


def check_zips(guest: Api, stranger: Api, slug: str, search_id: str, expected: list[GeneratedImage]) -> str:
    """Phone and original ZIPs of a search's matches. Returns one download's id."""
    base = f"/public/events/{slug}/downloads"
    wanted = {"scope": "matches", "search_id": search_id}
    refused = stranger.send("POST", base, json=wanted)
    check(refused.status_code == 404, "another guest cannot ask for a ZIP of this search")

    phone = guest.call("POST", base, json=wanted)
    check(phone["quality"] == "phone", "a ZIP is phone size unless asked otherwise")
    entries = zip_entries(wait_for_zip(guest, slug, phone["id"]))
    check(
        set(entries) == {f"{image.filename.rsplit('.', 1)[0]}.jpg" for image in expected},
        "the phone ZIP holds exactly the matched photos, as JPEG",
    )
    for image in expected:
        with Image.open(io.BytesIO(entries[f"{image.filename.rsplit('.', 1)[0]}.jpg"])) as preview:
            check(
                preview.format == "JPEG"
                and max(preview.size) <= PHONE_SIDE
                and (preview.width > preview.height) == (image.width > image.height),
                "a phone ZIP entry is an upright preview",
            )

    original = guest.call("POST", base, json={**wanted, "quality": "original"})
    check(original["id"] != phone["id"], "original size is a separate download")
    entries = zip_entries(wait_for_zip(guest, slug, original["id"]))
    check(
        entries == {image.filename: image.data for image in expected},
        "the original ZIP holds the uploaded bytes under their file names",
    )
    check(guest.call("POST", base, json=wanted)["id"] == phone["id"], "asking again reuses the ready ZIP")
    check(stranger.send("GET", f"{base}/{phone['id']}").status_code == 404, "another guest cannot read this ZIP")
    check(Api().send("GET", f"{base}/{phone['id']}").status_code == 401, "a ZIP needs guest entry")
    return phone["id"]


def main() -> None:
    studio = Api()
    wait_until_ready(studio)
    check(studio.send("GET", "/events").status_code == 401, "studio endpoints need a login")
    sign_in(studio)
    check(studio.call("GET", "/auth/me")["email"] != "", "photographer is logged in")

    run = secrets.token_hex(4)
    event = studio.call("POST", "/events", json={"name": f"Smoke {run}", "event_date": "2026-12-01"})
    event_id, slug = event["id"], event["slug"]
    base = f"/public/events/{slug}"
    check(Api().send("GET", base).status_code == 404, "a draft event is invisible to guests")
    # A valid body, so that only the origin can be the reason for refusing it.
    new_event = {"name": "Forged", "event_date": "2026-12-01"}
    forged = studio.send("POST", "/events", headers={"Origin": "http://evil.example.com"}, json=new_event)
    check(400 <= forged.status_code < 500, "a request from another origin is refused")

    folders = {}
    for name, visibility in (("Public", "public"), ("Private", "private")):
        body = {"name": name, "visibility": visibility}
        folders[visibility] = studio.call("POST", f"/events/{event_id}/folders", json=body)["id"]

    public_images = [
        generate(f"{run}-a1", 0, (1600, 1200), sequence=1),
        generate(f"{run}-a2", 0, (1600, 1200), orientation=6, sequence=2),
        generate(f"{run}-b1", 1, (1200, 1600), content_type=PNG, sequence=3),
        generate(f"{run}-b2", 1, (1600, 900), content_type=WEBP, sequence=4),
    ]
    private_images = [
        generate(f"{run}-p1", ONLY_PRIVATE_PERSON, (1600, 1200), sequence=5),
        generate(f"{run}-p2", ONLY_PRIVATE_PERSON, (1200, 1600), orientation=8, sequence=6),
    ]

    first = public_images[0]
    registration = {
        "filename": first.filename,
        "bytes": len(first.data),
        "sha256": first.sha256,
        "content_type": first.content_type,
    }
    pending = studio.call("POST", f"/folders/{folders['public']}/uploads", json={"files": [registration]})[0]
    check(pending["action"] == "upload", "a new file is registered for upload")
    preflight = httpx.options(
        pending["put_url"],
        headers={
            "Origin": studio.origin,
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": ",".join(name.lower() for name in pending["headers"]),
        },
    )
    check(preflight.is_success, "the bucket accepts the browser preflight for the upload headers")

    public_registrations = upload(studio, folders["public"], public_images)
    check(public_registrations[0]["action"] == "resume", "a registered but unsent file resumes")
    private_registrations = upload(studio, folders["private"], private_images)
    public_ids = [r["photo_id"] for r in public_registrations]
    private_ids = [r["photo_id"] for r in private_registrations]
    photos = wait_until_processed(studio, event_id, set(public_ids + private_ids), timeout=180)
    check(all(photos[i]["status"] == "ready" for i in public_ids + private_ids), "all photos are processed")
    check(
        all(
            (photos[i]["width"] > photos[i]["height"]) == (image.width > image.height)
            for i, image in zip(public_ids + private_ids, public_images + private_images, strict=True)
        ),
        "EXIF orientation is applied to the reported dimensions",
    )
    check(
        {r["action"] for r in upload(studio, folders["public"], public_images)} == {"duplicate"},
        "uploading the same files again reports duplicates",
    )
    paged = [photo["id"] for photo in studio.items(f"/events/{event_id}/photos", limit=2)]
    check(sorted(paged) == sorted(public_ids + private_ids), "cursor pages return every photo exactly once")
    thumb = httpx.get(photos[public_ids[0]]["thumb_url"])
    check(thumb.status_code == 200 and thumb.content[8:12] == b"WEBP", "the thumbnail URL serves WebP")
    studio.call("GET", f"/events/{event_id}/progress")

    studio.call("PATCH", f"/events/{event_id}", json={"status": "published", "browse_public": True})
    public = Api().call("GET", base)
    consent = public["consent_version"]

    visitor = Api()
    check(visitor.send("GET", f"{base}/photos").status_code in {401, 404}, "photos need guest entry")
    visitor.call("POST", f"{base}/track", json={"name": "link_opened", "properties": {"in_app": False}})
    visitor.call(
        "POST", f"{base}/enter", json={"name": "Smoke Guest 1", "phone": "9000010001", "consent_version": None}
    )
    refused = visitor.search(slug, first.data)
    check(
        refused.status_code == 422 and "consent_required" in refused.text,
        "search without consent is rejected as consent_required",
    )
    session = visitor.call("POST", f"{base}/consent", json={"consent_version": consent})
    check(session["consented"] is True and session["unlocked"] is False, "consent is recorded on the session")

    search_id, matches = search(visitor, slug, first)
    check(public_ids[0] in matches, "the selfie finds its public photo")
    check(not matches & set(private_ids), "matches never include private photos before unlock")
    _, hidden = search(visitor, slug, private_images[0])
    check(not hidden & set(private_ids), "a selfie of a private photo reveals nothing before unlock")
    browsed = ids(list(visitor.items(f"{base}/photos")))
    check(browsed == set(public_ids), "browsing shows exactly the public photos")

    link = visitor.call("POST", f"{base}/photos/{public_ids[0]}/download")
    original = httpx.get(link["url"])
    check(original.status_code == 200 and original.content == first.data, "download returns the original bytes")
    check("attachment" in original.headers.get("content-disposition", ""), "download is sent as an attachment")
    blocked = visitor.send("POST", f"{base}/photos/{private_ids[0]}/download")
    check(blocked.status_code == 404, "a private photo cannot be downloaded before unlock")

    stranger = new_guest(slug, 2, consent)
    other = stranger.send("GET", f"{base}/searches/{search_id}/photos")
    check(other.status_code == 404, "another guest cannot read this search")

    matched = [image for image, photo_id in zip(public_images, public_ids, strict=True) if photo_id in matches]
    zip_id = check_zips(visitor, stranger, slug, search_id, matched)
    mixed = {"photo_ids": [public_ids[0], private_ids[0]]}
    sneaked = visitor.send("POST", f"{base}/downloads", json=mixed)
    check(sneaked.status_code == 404, "a ZIP cannot include a private photo before unlock")

    feedback = {"photo_id": public_ids[0], "verdict": "not_me"}
    visitor.call("POST", f"{base}/searches/{search_id}/feedback", json=feedback)
    remaining = ids(list(visitor.items(f"{base}/searches/{search_id}/photos")))
    check(public_ids[0] not in remaining, "'not me' hides the photo from this guest")

    studio.call("PATCH", f"/events/{event_id}", json={"browse_public": False})
    closed = stranger.send("GET", f"{base}/photos")
    check(closed.status_code == 404, "browsing off hides the all-photos list")
    unmatched = stranger.send("POST", f"{base}/photos/{public_ids[2]}/download")
    check(unmatched.status_code == 404, "browsing off hides photos outside this guest's matches")
    studio.call("PATCH", f"/events/{event_id}", json={"browse_public": True})

    code = studio.call("POST", f"/events/{event_id}/unlock-code")["code"]
    wrong = visitor.send("POST", f"{base}/unlock", json={"code": "0" * len(code)})
    check(400 <= wrong.status_code < 500, "a wrong unlock code is refused")
    check(visitor.call("POST", f"{base}/unlock", json={"code": code})["unlocked"] is True, "the code unlocks")
    _, unlocked_matches = search(visitor, slug, private_images[0])
    check(private_ids[0] in unlocked_matches, "an unlocked guest finds private photos")
    check(
        ids(list(visitor.items(f"{base}/photos"))) == set(public_ids + private_ids),
        "an unlocked guest browses everything",
    )
    visitor.call("POST", f"{base}/photos/{private_ids[0]}/download")
    unlocked_zip = visitor.call("POST", f"{base}/downloads", json={**mixed, "quality": "original"})
    entries = zip_entries(wait_for_zip(visitor, slug, unlocked_zip["id"]))
    check(
        entries == {image.filename: image.data for image in (public_images[0], private_images[0])},
        "an unlocked guest can zip private photos",
    )
    studio.call("POST", f"/events/{event_id}/unlock-code")
    rotated = visitor.send("POST", f"{base}/photos/{private_ids[0]}/download")
    check(rotated.status_code == 404, "a new code ends existing unlocks")
    ended = visitor.call("GET", f"{base}/downloads/{unlocked_zip['id']}")
    check(ended["status"] == "expired" and ended["parts"] == [], "a new code ends a ZIP with private photos")

    visitor.call("DELETE", f"{base}/session/data")
    erased = visitor.send("GET", f"{base}/searches/{search_id}/photos")
    check(erased.status_code in {401, 404}, "erasing session data removes the searches")
    check(visitor.call("GET", f"{base}/downloads/{zip_id}")["status"] == "expired", "erasing ends the ZIPs")

    stats = studio.call("GET", f"/events/{event_id}/stats")
    check({"funnel", "matching", "library", "cost"} <= stats.keys(), "statistics return all four sections")
    print("smoke: passed")


if __name__ == "__main__":
    main()
