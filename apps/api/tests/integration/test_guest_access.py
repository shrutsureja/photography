"""What a guest must never reach. Every endpoint that returns a photo is checked."""

from dataclasses import dataclass

import psycopg
import pytest
from harness import Guest, Json, Studio, World, error_code, ok, pages, person

from images import ASHA, BILAL, selfie


@dataclass
class Wedding:
    studio: Studio
    event: Json
    public: Json
    private: Json
    open_photo: str
    secret_photo: str
    other_person: str


@pytest.fixture
def wedding(world: World) -> Wedding:
    studio = world.studio()
    event = studio.event()
    public = studio.folder(event, "Ceremony", "public")
    private = studio.folder(event, "Family", "private")
    open_photo, other_person = studio.upload(public, person(ASHA, 1), person(BILAL, 2))
    (secret_photo,) = studio.upload(private, person(ASHA, 3))
    return Wedding(studio, event, public, private, open_photo, secret_photo, other_person)


def test_private_photos_are_never_listed_searched_or_downloaded(world: World, wedding: Wedding) -> None:
    guest = Guest.arrive(world, wedding.event)

    assert guest.matched_ids(selfie(ASHA)) == {wedding.open_photo}
    assert guest.browse_ids() == {wedding.open_photo, wedding.other_person}
    assert error_code(guest.download(wedding.secret_photo)) == (404, "not_found")
    folder = guest.client.get(f"{guest.base}/photos", params={"folder_id": wedding.private["id"]})
    assert folder.status_code == 404
    assert ok(guest.client.get(guest.base))["photo_count"] == 2
    with psycopg.connect(world.database_url) as conn:
        stored = conn.execute(
            "SELECT count(*) FROM search_matches WHERE photo_id = %s", (wedding.secret_photo,)
        ).fetchone()
    assert stored == (0,)


def test_unlocking_opens_private_folders_to_that_session_only(world: World, wedding: Wedding) -> None:
    code = wedding.studio.unlock_code(wedding.event)
    couple = Guest.arrive(world, wedding.event, phone="9000000001")
    stranger = Guest.arrive(world, wedding.event, phone="9000000002")

    assert ok(couple.unlock(f" {code[:4].lower()}-{code[4:]} "))["unlocked"] is True

    assert couple.matched_ids(selfie(ASHA)) == {wedding.open_photo, wedding.secret_photo}
    assert wedding.secret_photo in couple.browse_ids()
    ok(couple.download(wedding.secret_photo))
    assert wedding.secret_photo not in stranger.browse_ids()
    assert stranger.download(wedding.secret_photo).status_code == 404


def test_rotating_the_code_ends_unlocks_including_old_search_results(world: World, wedding: Wedding) -> None:
    code = wedding.studio.unlock_code(wedding.event)
    guest = Guest.arrive(world, wedding.event)
    ok(guest.unlock(code))
    search_id = guest.search(selfie(ASHA))
    assert wedding.secret_photo in {photo["id"] for photo in guest.matches(search_id)}

    new_code = wedding.studio.unlock_code(wedding.event)

    assert guest.session()["unlocked"] is False
    assert {photo["id"] for photo in guest.matches(search_id)} == {wedding.open_photo}
    assert guest.download(wedding.secret_photo).status_code == 404
    assert wedding.secret_photo not in guest.browse_ids()
    assert error_code(guest.unlock(code)) == (422, "invalid_code")
    ok(guest.unlock(new_code))


def test_a_known_phone_number_inherits_nothing(world: World, wedding: Wedding) -> None:
    code = wedding.studio.unlock_code(wedding.event)
    wedding.studio.update(wedding.event, browse_public=False)
    owner = Guest.arrive(world, wedding.event, phone="9876543210", name="Meera")
    ok(owner.unlock(code))
    search_id = owner.search(selfie(ASHA))

    intruder = Guest.arrive(world, wedding.event, phone="+91 98765-43210", name="Someone", consent=False)

    session = intruder.session()
    assert session == {
        "guest_name": "Someone",
        "consented": False,
        "unlocked": False,
        "event_slug": wedding.event["slug"],
        "last_search_id": None,
    }
    assert intruder.client.get(f"{intruder.base}/searches/{search_id}/photos").status_code == 404
    assert intruder.download(wedding.open_photo).status_code == 404
    assert intruder.download(wedding.secret_photo).status_code == 404
    assert error_code(intruder.post_selfie(selfie(ASHA))) == (422, "consent_required")
    assert owner.session()["guest_name"] == "Meera"
    with psycopg.connect(world.database_url) as conn:
        assert conn.execute("SELECT count(*), min(phone) FROM guests").fetchone() == (1, "+919876543210")


def test_one_session_cannot_use_anothers_search(world: World, wedding: Wedding) -> None:
    owner = Guest.arrive(world, wedding.event, phone="9000000001")
    other = Guest.arrive(world, wedding.event, phone="9000000002")
    search_id = owner.search(selfie(ASHA))
    url = f"{other.base}/searches/{search_id}"

    assert other.client.get(f"{url}/photos").status_code == 404
    feedback = {"verdict": "not_me", "photo_id": wedding.open_photo}
    assert other.client.post(f"{url}/feedback", json=feedback).status_code == 404
    assert other.client.post(f"{url}/feedback", json={"verdict": "missing_photos"}).status_code == 404


def test_another_events_photos_are_out_of_reach(world: World, wedding: Wedding) -> None:
    other_studio = world.studio("other@example.com")
    other_event = other_studio.event("Another wedding")
    other_folder = other_studio.folder(other_event)
    (foreign,) = other_studio.upload(other_folder, person(ASHA, 50))
    other_guest = Guest.arrive(world, other_event)
    foreign_search = other_guest.search(selfie(ASHA))
    guest = Guest.arrive(world, wedding.event)

    assert foreign not in guest.matched_ids(selfie(ASHA))
    assert foreign not in guest.browse_ids()
    assert guest.download(foreign).status_code == 404
    listing = guest.client.get(f"{guest.base}/photos", params={"folder_id": other_folder["id"]})
    assert listing.status_code == 404
    assert guest.client.get(f"{guest.base}/searches/{foreign_search}/photos").status_code == 404
    # Event A's cookie means nothing on event B's paths.
    elsewhere = f"/api/v1/public/events/{other_event['slug']}"
    assert guest.client.get(f"{elsewhere}/session").status_code == 401
    assert guest.client.get(f"{elsewhere}/photos").status_code == 401
    assert guest.client.post(f"{elsewhere}/photos/{foreign}/download").status_code == 401
    unlock = guest.unlock(other_studio.unlock_code(other_event))
    assert unlock.status_code == 422


def test_an_unlock_does_not_carry_to_another_event(world: World, wedding: Wedding) -> None:
    code = wedding.studio.unlock_code(wedding.event)
    other_event = wedding.studio.event("Reception")
    guest = Guest.arrive(world, other_event)

    assert error_code(guest.unlock(code)) == (422, "invalid_code")


def test_every_guest_path_of_a_draft_event_is_404(world: World, wedding: Wedding) -> None:
    guest = Guest.arrive(world, wedding.event)
    search_id = guest.search(selfie(ASHA))
    wedding.studio.update(wedding.event, status="draft")
    base = guest.base
    photo = wedding.open_photo
    requests = [
        guest.client.get(base),
        guest.client.post(
            f"{base}/enter", json={"name": "A", "phone": "9000000000", "consent_version": None}
        ),
        guest.client.get(f"{base}/session"),
        guest.client.post(f"{base}/consent", json={"consent_version": "2026-11-29"}),
        guest.unlock("ABCDEFGH"),
        guest.post_selfie(selfie(ASHA)),
        guest.client.get(f"{base}/searches/{search_id}/photos"),
        guest.client.post(f"{base}/searches/{search_id}/feedback", json={"verdict": "missing_photos"}),
        guest.client.get(f"{base}/photos"),
        guest.download(photo),
        guest.client.delete(f"{base}/session/data"),
        guest.client.post(f"{base}/track", json={"name": "link_opened", "properties": {"in_app": True}}),
    ]

    assert [response.status_code for response in requests] == [404] * len(requests)


def test_with_browsing_off_only_own_matches_are_viewable(world: World, wedding: Wedding) -> None:
    wedding.studio.update(wedding.event, browse_public=False)
    guest = Guest.arrive(world, wedding.event)

    assert guest.client.get(f"{guest.base}/photos").status_code == 404
    assert guest.download(wedding.open_photo).status_code == 404, "no search yet"

    search_id = guest.search(selfie(ASHA))

    assert {photo["id"] for photo in guest.matches(search_id)} == {wedding.open_photo}
    ok(guest.download(wedding.open_photo))
    assert guest.download(wedding.other_person).status_code == 404
    assert guest.client.get(f"{guest.base}/photos").status_code == 404

    feedback = {"verdict": "not_me", "photo_id": wedding.open_photo}
    ok(guest.client.post(f"{guest.base}/searches/{search_id}/feedback", json=feedback), 204)

    assert guest.matches(search_id) == []
    assert guest.download(wedding.open_photo).status_code == 404
    again = ok(guest.post_selfie(selfie(ASHA)))
    assert again["match_count"] == 0, "the count agrees with the pages"
    assert guest.matches(again["search_id"]) == [], "a rejected photo stays hidden in later searches"


def test_candidates_beyond_the_threshold_are_not_viewable(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    studio.update(event, browse_public=False)
    (near, far) = studio.upload(studio.folder(event), person(ASHA, 1), person(ASHA, 2, value=0.32))
    guest = Guest.arrive(world, event)

    assert guest.matched_ids(selfie(ASHA)) == {near}
    assert guest.download(far).status_code == 404


def test_a_folder_made_private_disappears_at_once(world: World, wedding: Wedding) -> None:
    guest = Guest.arrive(world, wedding.event)
    search_id = guest.search(selfie(ASHA))

    ok(wedding.studio.client.patch(f"/api/v1/folders/{wedding.public['id']}", json={"visibility": "private"}))

    assert guest.matches(search_id) == []
    assert guest.browse_ids() == set()
    assert guest.download(wedding.open_photo).status_code == 404
    feedback = {"verdict": "not_me", "photo_id": wedding.open_photo}
    assert guest.client.post(f"{guest.base}/searches/{search_id}/feedback", json=feedback).status_code == 404


def test_unprocessed_photos_are_invisible(world: World, wedding: Wedding) -> None:
    (waiting,) = wedding.studio.upload(wedding.public, person(ASHA, 90), process=False)
    guest = Guest.arrive(world, wedding.event)

    assert waiting not in guest.browse_ids()
    assert guest.download(waiting).status_code == 404


def test_unlock_attempts_are_limited_per_session(world: World, wedding: Wedding) -> None:
    code = wedding.studio.unlock_code(wedding.event)
    guest = Guest.arrive(world, wedding.event)
    for _ in range(5):
        assert guest.unlock("WRONGCOD").status_code == 422

    assert error_code(guest.unlock(code)) == (429, "rate_limited")

    world.clock.advance(minutes=16)
    ok(guest.unlock(code))


def test_unlock_failures_are_limited_per_event(world: World, wedding: Wedding) -> None:
    code = wedding.studio.unlock_code(wedding.event)
    for index in range(20):
        guesser = Guest.arrive(world, wedding.event, phone=f"90000001{index:02}")
        for _ in range(5):
            assert guesser.unlock("WRONGCOD").status_code == 422

    assert Guest.arrive(world, wedding.event).unlock(code).status_code == 429


def test_expired_sessions_are_refused(world: World, wedding: Wedding) -> None:
    guest = Guest.arrive(world, wedding.event)

    world.clock.advance(days=91)

    assert guest.client.get(f"{guest.base}/session").status_code == 401


def test_a_studio_session_is_not_a_guest_session_and_vice_versa(world: World, wedding: Wedding) -> None:
    guest = Guest.arrive(world, wedding.event)
    guest_token = next(v for k, v in guest.client.cookies.items() if k.startswith("photo_guest_"))
    studio_token = wedding.studio.client.cookies["photo_session"]

    forged = world.client()
    forged.cookies.set("photo_session", guest_token)
    assert forged.get("/api/v1/auth/me").status_code == 401
    forged = world.client()
    forged.cookies.set(f"photo_guest_{wedding.event['id'].replace('-', '')}", studio_token)
    assert forged.get(f"{guest.base}/session").status_code == 401


def test_matches_page_through_everything(world: World, wedding: Wedding) -> None:
    more = wedding.studio.upload(wedding.public, *[person(ASHA, i) for i in range(10, 15)])
    guest = Guest.arrive(world, wedding.event)
    search_id = guest.search(selfie(ASHA))

    paged = [photo["id"] for photo in guest.matches(search_id, limit=2)]

    assert sorted(paged) == sorted([wedding.open_photo, *more])
    browsed = [photo["id"] for photo in pages(guest.client, f"{guest.base}/photos", limit=3)]
    assert sorted(browsed) == sorted([wedding.open_photo, wedding.other_person, *more])


def _totals(guest: Guest, path: str, limit: int) -> tuple[set[int], int]:
    """Every page's `total`, and how many items came back in all."""
    totals: set[int] = set()
    seen = 0
    cursor: str | None = None
    while True:
        params: dict[str, str | int] = {"limit": limit}
        if cursor:
            params["cursor"] = cursor
        body = ok(guest.client.get(f"{guest.base}{path}", params=params))
        totals.add(body["total"])
        seen += len(body["items"])
        cursor = body["next_cursor"]
        if cursor is None:
            return totals, seen


def test_page_totals_follow_what_the_session_may_see(world: World, wedding: Wedding) -> None:
    guest = Guest.arrive(world, wedding.event)
    search_id = guest.search(selfie(ASHA))

    assert _totals(guest, "/photos", 1) == ({2}, 2)
    assert _totals(guest, f"/searches/{search_id}/photos", 1) == ({1}, 1)

    code = wedding.studio.unlock_code(wedding.event)
    ok(guest.unlock(code))

    assert _totals(guest, "/photos", 1) == ({3}, 3)
    # A search made before unlocking does not gain private photos; a new one does.
    assert _totals(guest, f"/searches/{search_id}/photos", 1) == ({1}, 1)
    assert _totals(guest, f"/searches/{guest.search(selfie(ASHA))}/photos", 1) == ({2}, 2)
    in_private = ok(guest.client.get(f"{guest.base}/photos", params={"folder_id": wedding.private["id"]}))
    assert in_private["total"] == 1
