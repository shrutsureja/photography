"""Moving photos between folders and the cover photo: what would expose a private photo."""

from dataclasses import dataclass

import pytest
from harness import Guest, Json, Studio, World, error_code, ok, person

from images import ASHA, BILAL, selfie


@dataclass
class Setup:
    studio: Studio
    event: Json
    public: Json
    private: Json
    shown: str
    hidden: str


@pytest.fixture
def setup(world: World) -> Setup:
    studio = world.studio()
    event = studio.event()
    public = studio.folder(event, "Ceremony", "public")
    private = studio.folder(event, "Family", "private")
    (shown,) = studio.upload(public, person(ASHA, 1))
    (hidden,) = studio.upload(private, person(ASHA, 2))
    return Setup(studio, event, public, private, shown, hidden)


def _move(studio: Studio, event: Json, ids: list[str], folder: Json, **extra: Json) -> Json:
    body = {"photo_ids": ids, "folder_id": folder["id"], **extra}
    return studio.client.post(f"/api/v1/events/{event['id']}/photos/move", json=body)


def _folder_of(s: Setup, photo_id: str) -> str:
    return s.studio.photos(s.event)[photo_id]["folder_id"]


def _cover(studio: Studio, event: Json, photo_id: str | None) -> Json:
    return studio.client.put(f"/api/v1/events/{event['id']}/cover", json={"photo_id": photo_id})


def _landing(world: World, event: Json) -> Json:
    return ok(world.client().get(f"/api/v1/public/events/{event['slug']}"))


def test_private_to_public_needs_confirmation(setup: Setup) -> None:
    refused = _move(setup.studio, setup.event, [setup.hidden], setup.public)
    assert error_code(refused) == (409, "confirmation_required")
    assert refused.json()["error"]["details"] == {"becoming_public": 1}
    assert _folder_of(setup, setup.hidden) == setup.private["id"]

    confirmed = _move(setup.studio, setup.event, [setup.hidden], setup.public, confirm_public=True)
    assert ok(confirmed) == {"moved": 1}
    assert _folder_of(setup, setup.hidden) == setup.public["id"]
    # Photos already there are not counted, and public to public never asks.
    assert ok(_move(setup.studio, setup.event, [setup.hidden, setup.shown], setup.public)) == {"moved": 0}


def test_a_photo_made_private_vanishes_everywhere_at_once(world: World, setup: Setup) -> None:
    guest = Guest.arrive(world, setup.event)
    search_id = guest.search(selfie(ASHA))
    assert {p["id"] for p in guest.matches(search_id)} == {setup.shown}
    body = {"scope": "matches", "search_id": search_id}
    queued = ok(guest.client.post(f"{guest.base}/downloads", json=body))
    assert guest.browse_ids() == {setup.shown}
    assert guest.download(setup.shown).status_code == 200

    ok(_move(setup.studio, setup.event, [setup.shown], setup.private))

    assert guest.browse_ids() == set()
    assert guest.matches(search_id) == []
    assert guest.download(setup.shown).status_code == 404
    world.process_all()
    ended = ok(guest.client.get(f"{guest.base}/downloads/{queued['id']}"))
    assert (ended["status"], ended["parts"]) == ("expired", [])
    assert world.storage.uploads == {}
    # Searching again does not bring it back.
    assert guest.matches(guest.search(selfie(ASHA))) == []


def test_a_move_never_crosses_events_or_owners(world: World, setup: Setup) -> None:
    other_event = setup.studio.event("Other wedding")
    other_folder = setup.studio.folder(other_event, "Elsewhere", "public")
    (foreign,) = setup.studio.upload(other_folder, person(BILAL, 3))
    stranger = world.studio("stranger@example.com")
    strangers_event = stranger.event("Not yours")
    strangers_folder = stranger.folder(strangers_event, "Theirs")

    cases = [
        ([foreign], setup.public),  # photo of another event
        ([setup.shown, foreign], setup.private),  # one bad id fails the whole request
        ([setup.shown], other_folder),  # folder of another event
        ([setup.shown], strangers_folder),  # folder of someone else
    ]
    for ids, folder in cases:
        moved = _move(setup.studio, setup.event, ids, folder, confirm_public=True)
        assert error_code(moved) == (404, "not_found")
    assert error_code(_move(stranger, setup.event, [setup.shown], setup.private))[0] == 404

    assert _folder_of(setup, setup.shown) == setup.public["id"]
    other_photos = setup.studio.photos(other_event)
    assert [photo["folder_id"] for photo in other_photos.values()] == [other_folder["id"]]


def test_move_limits(setup: Setup) -> None:
    too_many = [setup.shown] * 101
    assert error_code(_move(setup.studio, setup.event, too_many, setup.private))[0] == 422
    assert error_code(_move(setup.studio, setup.event, [], setup.private))[0] == 422


def test_cover_is_shown_only_while_public(world: World, setup: Setup) -> None:
    assert _landing(world, setup.event)["cover_url"] is None
    event = ok(_cover(setup.studio, setup.event, setup.shown))
    assert event["cover_photo_id"] == setup.shown
    assert _landing(world, setup.event)["cover_url"]

    folder = f"/api/v1/folders/{setup.public['id']}"
    ok(setup.studio.client.patch(folder, json={"visibility": "private"}))
    assert _landing(world, setup.event)["cover_url"] is None
    ok(setup.studio.client.patch(folder, json={"visibility": "public"}))
    assert _landing(world, setup.event)["cover_url"]

    ok(_move(setup.studio, setup.event, [setup.shown], setup.private))
    assert _landing(world, setup.event)["cover_url"] is None
    ok(_move(setup.studio, setup.event, [setup.shown], setup.public, confirm_public=True))
    assert _landing(world, setup.event)["cover_url"]

    assert ok(_cover(setup.studio, setup.event, None))["cover_photo_id"] is None
    assert _landing(world, setup.event)["cover_url"] is None


def test_a_private_photo_can_be_chosen_but_is_not_shown(world: World, setup: Setup) -> None:
    ok(_cover(setup.studio, setup.event, setup.hidden))
    assert _landing(world, setup.event)["cover_url"] is None


def test_a_deleted_cover_clears(world: World, setup: Setup) -> None:
    ok(_cover(setup.studio, setup.event, setup.shown))
    ok(setup.studio.client.delete(f"/api/v1/photos/{setup.shown}"), 204)
    assert _landing(world, setup.event)["cover_url"] is None
    assert ok(setup.studio.client.get(f"/api/v1/events/{setup.event['id']}"))["cover_photo_id"] is None


def test_cover_must_be_a_ready_photo_of_this_event(world: World, setup: Setup) -> None:
    pending = setup.studio.upload(setup.public, person(BILAL, 3), process=False)[0]
    assert error_code(_cover(setup.studio, setup.event, pending)) == (409, "photo_not_ready")

    other_event = setup.studio.event("Other wedding")
    other_folder = setup.studio.folder(other_event, "Elsewhere", "public")
    (foreign,) = setup.studio.upload(other_folder, person(BILAL, 4))
    assert error_code(_cover(setup.studio, setup.event, foreign))[0] == 404
    stranger = world.studio("stranger@example.com")
    assert error_code(_cover(stranger, setup.event, setup.shown))[0] == 404
    assert _landing(world, setup.event)["cover_url"] is None
