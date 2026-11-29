#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx==0.29.0", "pillow==13.0.0"]
# ///
"""Sample data over HTTP: a photographer, a published event, two folders, photos and guest activity.

Needs `make api` and `make worker`. Safe to run again: existing photos are reported as duplicates.
"""

from dataclasses import dataclass

from lib.api import Api, Json, sign_in, upload, wait_until_processed, wait_until_ready
from lib.images import GeneratedImage, blank_selfie, sample_set

EVENT_NAME = "Seed Wedding"
EVENT_DATE = "2026-12-01"
PHOTO_COUNT = 60
PRIVATE_COUNT = 15


@dataclass(frozen=True)
class Guest:
    """How far one visitor gets, so that every funnel step and statistic has something in it."""

    number: int
    enters: bool = True
    consents: bool = True
    searches: bool = True
    downloads: int = 0
    rejects_one: bool = False
    reports_missing: bool = False
    sends_blank: bool = False
    unlocks: bool = False
    wrong_code: bool = False


GUESTS = (
    Guest(1, downloads=3),
    Guest(2, downloads=1, rejects_one=True),
    Guest(3, downloads=2, unlocks=True),
    Guest(4, reports_missing=True),
    Guest(5, sends_blank=True, searches=False),
    Guest(6, wrong_code=True),
    Guest(7, consents=False, searches=False),
    Guest(8, searches=False),
    Guest(9, enters=False),
)


def find_or_create_event(api: Api) -> Json:
    for event in api.items("/events"):
        if event["name"] == EVENT_NAME:
            return event
    return api.call("POST", "/events", json={"name": EVENT_NAME, "event_date": EVENT_DATE})


def find_or_create_folder(api: Api, event_id: str, name: str, visibility: str) -> Json:
    for folder in api.items(f"/events/{event_id}/folders"):
        if folder["name"] == name:
            return folder
    body = {"name": name, "visibility": visibility}
    return api.call("POST", f"/events/{event_id}/folders", json=body)


def track(guest: Api, slug: str, name: str, properties: dict[str, Json]) -> None:
    body = {"name": name, "properties": properties}
    guest.call("POST", f"/public/events/{slug}/track", json=body)


def visit(profile: Guest, slug: str, selfies: list[GeneratedImage], code: str) -> None:
    api = Api()
    base = f"/public/events/{slug}"
    public = api.call("GET", base)
    track(api, slug, "link_opened", {"in_app": profile.number % 2 == 0})
    if not profile.enters:
        return
    entry = {
        "name": f"Seed Guest {profile.number}",
        # Made-up numbers; nothing is ever sent to them.
        "phone": f"900000{profile.number:04d}",
        "consent_version": public["consent_version"] if profile.consents else None,
    }
    api.call("POST", f"{base}/enter", json=entry)
    if profile.sends_blank:
        track(api, slug, "selfie_opened", {"source": "file"})
        status = api.search(slug, blank_selfie()).status_code
        if status != 422:
            print(f"note: a blank selfie returned {status}, expected a 422 rejection")
    if profile.wrong_code:
        api.send("POST", f"{base}/unlock", json={"code": "WRONGCOD" if code != "WRONGCOD" else "WRONGCDE"})
    if profile.unlocks:
        api.call("POST", f"{base}/unlock", json={"code": code})
    if not profile.searches:
        return

    track(api, slug, "selfie_opened", {"source": "camera"})
    response = api.search(slug, selfies[profile.number % len(selfies)].data)
    response.raise_for_status()
    search_id = response.json()["search_id"]
    matches = list(api.items(f"{base}/searches/{search_id}/photos"))
    if matches:
        track(api, slug, "photo_viewed", {"scope": "own"})
    for photo in matches[: profile.downloads]:
        api.call("POST", f"{base}/photos/{photo['id']}/download")
    feedback = f"{base}/searches/{search_id}/feedback"
    if profile.rejects_one and matches:
        api.call("POST", feedback, json={"photo_id": matches[-1]["id"], "verdict": "not_me"})
    if profile.reports_missing:
        api.call("POST", feedback, json={"verdict": "missing_photos"})


def main() -> None:
    studio = Api()
    wait_until_ready(studio)
    sign_in(studio)

    event = find_or_create_event(studio)
    event_id = event["id"]
    public_folder = find_or_create_folder(studio, event_id, "Ceremony", "public")
    private_folder = find_or_create_folder(studio, event_id, "Family", "private")

    print(f"generating {PHOTO_COUNT} images")
    images = sample_set(PHOTO_COUNT)
    public_images = images[:-PRIVATE_COUNT]
    registrations = upload(studio, public_folder["id"], public_images)
    registrations += upload(studio, private_folder["id"], images[-PRIVATE_COUNT:])
    duplicates = sum(r["action"] == "duplicate" for r in registrations)
    print(f"uploaded {len(registrations) - duplicates}, already there {duplicates}; waiting for processing")
    wait_until_processed(studio, event_id, {r["photo_id"] for r in registrations})

    changes = {"status": "published", "browse_public": True}
    event = studio.call("PATCH", f"/events/{event_id}", json=changes)
    code = studio.call("POST", f"/events/{event_id}/unlock-code")["code"]

    selfies = [image for image in public_images if image.content_type == "image/jpeg" and image.orientation == 1]
    for profile in GUESTS:
        visit(profile, event["slug"], selfies, code)

    print(f"seeded '{EVENT_NAME}': {len(images)} photos, {len(GUESTS)} visitors")
    print(f"guest link:  {event['share_url']}")
    print(f"unlock code: {code}")
    print("studio login: SEED_EMAIL and SEED_PASSWORD in testing/local.env")


if __name__ == "__main__":
    main()
