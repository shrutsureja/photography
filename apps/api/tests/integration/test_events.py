import re

from harness import Json, Studio, World, error_code, ok, pages, person

from images import ASHA


def test_an_event_starts_as_a_draft_with_an_unguessable_link(world: World) -> None:
    studio = world.studio()

    event = studio.event("Priya & Arjun: the Wedding!", publish=False)
    twin = studio.event("Priya & Arjun: the Wedding!", publish=False)
    hindi = studio.event("शादी", publish=False)

    assert event["status"] == "draft"
    assert re.fullmatch(r"priya-arjun-the-wedding-[a-z2-9]{8}", event["slug"])
    assert twin["slug"] != event["slug"]
    assert hindi["slug"].startswith("event-")
    assert event["share_url"] == f"http://localhost:3000/e/{event['slug']}"
    assert (event["browse_public"], event["max_distance"], event["has_unlock_code"]) == (True, 0.5, False)


def test_events_update_and_list(world: World) -> None:
    studio = world.studio()
    events = [studio.event(f"Event {i}", publish=False) for i in range(3)]

    changed = studio.update(events[0], name="Renamed", browse_public=False, max_distance=0.45)

    assert (changed["name"], changed["browse_public"], changed["max_distance"]) == ("Renamed", False, 0.45)
    assert changed["slug"] == events[0]["slug"]
    listed = pages(studio.client, "/api/v1/events", limit=2)
    assert [e["id"] for e in listed] == [e["id"] for e in events]
    studio.unlock_code(events[0])
    assert ok(studio.client.get(f"/api/v1/events/{events[0]['id']}"))["has_unlock_code"] is True


def test_bad_values_are_refused(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    url = f"/api/v1/events/{event['id']}"

    for change in ({"max_distance": 0.9}, {"status": "archived"}, {"name": "  "}, {"slug": "mine"}):
        assert studio.client.patch(url, json=change).status_code == 422, change
    assert error_code(studio.client.get("/api/v1/events", params={"cursor": "abc"})) == (
        422,
        "invalid_cursor",
    )
    assert studio.client.get("/api/v1/events", params={"limit": 201}).status_code == 422


def test_folders_default_to_private_and_have_unique_names(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    url = f"/api/v1/events/{event['id']}/folders"

    first = ok(studio.client.post(url, json={"name": "Haldi"}), 201)
    second = studio.folder(event, "Reception")

    assert first["visibility"] == "private"
    assert error_code(studio.client.post(url, json={"name": "Haldi"})) == (409, "conflict")
    renamed = studio.client.patch(f"/api/v1/folders/{second['id']}", json={"name": "Haldi"})
    assert renamed.status_code == 409
    assert [f["id"] for f in pages(studio.client, url, limit=1)] == [first["id"], second["id"]]


def test_only_an_empty_folder_is_deleted(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    folder = studio.folder(event)
    (photo,) = studio.upload(folder, person(ASHA))
    url = f"/api/v1/folders/{folder['id']}"

    assert error_code(studio.client.delete(url)) == (409, "folder_not_empty")
    assert ok(studio.client.get(f"/api/v1/events/{event['id']}"))["photo_count"] == 1

    ok(studio.client.delete(f"/api/v1/photos/{photo}"), 204)
    ok(studio.client.delete(url), 204)
    assert studio.client.delete(url).status_code == 404


def test_another_photographer_sees_nothing(world: World) -> None:
    owner = world.studio()
    event = owner.event()
    folder = owner.folder(event)
    (photo,) = owner.upload(folder, person(ASHA))
    intruder: Studio = world.studio("intruder@example.com")
    event_url = f"/api/v1/events/{event['id']}"
    folder_url = f"/api/v1/folders/{folder['id']}"
    new_file: Json = {"filename": "a.jpg", "bytes": 1, "sha256": "0" * 64, "content_type": "image/jpeg"}
    client = intruder.client
    responses = [
        client.get(event_url),
        client.patch(event_url, json={"status": "draft"}),
        client.post(f"{event_url}/unlock-code"),
        client.get(f"{event_url}/folders"),
        client.post(f"{event_url}/folders", json={"name": "Mine"}),
        client.get(f"{event_url}/photos"),
        client.get(f"{event_url}/progress"),
        client.get(f"{event_url}/stats"),
        client.patch(folder_url, json={"visibility": "private"}),
        client.delete(folder_url),
        client.post(f"{folder_url}/uploads", json={"files": [new_file]}),
        client.post("/api/v1/uploads/complete", json={"photo_ids": [photo]}),
        client.delete(f"/api/v1/photos/{photo}"),
        client.post(f"/api/v1/photos/{photo}/retry"),
    ]

    assert [r.status_code for r in responses] == [404] * len(responses)
    assert pages(client, "/api/v1/events") == []
    assert owner.photos(event)[photo]["status"] == "ready"


def test_a_theme_is_one_of_the_presets_and_reaches_guests(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    public = f"/api/v1/public/events/{event['slug']}"

    assert event["theme"] == "classic"
    assert studio.update(event, theme="evening")["theme"] == "evening"
    assert ok(world.client().get(public))["theme"] == "evening"
    unknown = studio.client.patch(f"/api/v1/events/{event['id']}", json={"theme": "neon"})
    assert unknown.status_code == 422
