import psycopg
from harness import World, error_code, ok, person, upload_entry

from images import ASHA, BILAL


def test_register_then_resume_then_duplicate(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    folder = studio.folder(event)
    data = person(ASHA)

    (first,) = studio.register(folder, data)
    (second,) = studio.register(folder, data)

    assert (first["action"], second["action"]) == ("upload", "resume")
    assert first["photo_id"] == second["photo_id"]
    assert second["headers"] == {"Content-Type": "image/jpeg"}
    assert "IMG_" not in first["put_url"]
    assert f"events/{event['id']}/{first['photo_id']}/original" in first["put_url"]

    world.put_from_url(second["put_url"], data, second["headers"])
    complete = {"photo_ids": [second["photo_id"]]}
    done = ok(studio.client.post("/api/v1/uploads/complete", json=complete))
    again = ok(studio.client.post("/api/v1/uploads/complete", json=complete))
    (third,) = studio.register(studio.folder(event, "Other"), data)

    assert done == again == [{"photo_id": first["photo_id"], "status": "uploaded"}]
    assert third == {"photo_id": first["photo_id"], "action": "duplicate", "put_url": None, "headers": {}}
    with psycopg.connect(world.database_url) as conn:
        assert conn.execute("SELECT count(*) FROM jobs").fetchone() == (1,)


def test_a_file_listed_twice_in_one_batch_is_registered_once(world: World) -> None:
    studio = world.studio()
    folder = studio.folder(studio.event())
    data = person(ASHA)

    first, second, third = studio.register(folder, data, person(BILAL), data)

    assert [t["action"] for t in (first, second, third)] == ["upload", "upload", "duplicate"]
    assert first["photo_id"] == third["photo_id"]


def test_complete_without_an_object_leaves_it_pending(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    (ticket,) = studio.register(studio.folder(event), person(ASHA))

    result = ok(studio.client.post("/api/v1/uploads/complete", json={"photo_ids": [ticket["photo_id"]]}))

    assert result[0]["status"] == "pending_upload"
    assert ok(studio.client.get(f"/api/v1/events/{event['id']}"))["photo_count"] == 0


def test_a_wrong_size_fails_and_can_be_sent_again(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    folder = studio.folder(event)
    data = person(ASHA)
    (ticket,) = studio.register(folder, data)
    world.put_from_url(ticket["put_url"], data + b"extra", ticket["headers"])
    body = {"photo_ids": [ticket["photo_id"]]}

    assert ok(studio.client.post("/api/v1/uploads/complete", json=body))[0]["status"] == "failed"

    assert world.storage.objects == {}
    assert studio.photos(event)[ticket["photo_id"]]["error"] == "size_mismatch"
    retry = studio.client.post(f"/api/v1/photos/{ticket['photo_id']}/retry")
    assert error_code(retry) == (409, "reupload_required")
    studio.upload(folder, data)
    assert studio.photos(event)[ticket["photo_id"]]["status"] == "ready"


def test_one_unknown_id_fails_the_whole_complete(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    data = person(ASHA)
    (ticket,) = studio.register(studio.folder(event), data)
    world.put_from_url(ticket["put_url"], data, ticket["headers"])
    unknown = "00000000-0000-0000-0000-000000000000"

    response = studio.client.post(
        "/api/v1/uploads/complete", json={"photo_ids": [ticket["photo_id"], unknown]}
    )

    assert response.status_code == 404
    assert studio.photos(event)[ticket["photo_id"]]["status"] == "pending_upload"


def test_limits_on_a_registration(world: World) -> None:
    studio = world.studio()
    folder = studio.folder(studio.event())
    url = f"/api/v1/folders/{folder['id']}/uploads"
    good = upload_entry(b"x")
    bad = [
        {"bytes": 60 * 1024 * 1024 + 1},
        {"bytes": 0},
        {"sha256": "ABC"},
        {"content_type": "image/heic"},
        {"filename": ""},
        {"filename": "a\u0000b.jpg"},
    ]

    for change in bad:
        assert studio.client.post(url, json={"files": [good | change]}).status_code == 422, change
    assert studio.client.post(url, json={"files": []}).status_code == 422
    assert studio.client.post(url, json={"files": [good] * 101}).status_code == 422


def test_listing_filters_and_hides_details_until_ready(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    first, second = studio.folder(event, "One"), studio.folder(event, "Two")
    (ready,) = studio.upload(first, person(ASHA))
    (waiting,) = studio.upload(second, person(BILAL), process=False)
    url = f"/api/v1/events/{event['id']}/photos"

    listed = studio.photos(event)

    assert listed[waiting]["width"] is None
    assert listed[waiting]["thumb_url"] is None
    assert listed[ready]["thumb_url"]
    assert listed[ready]["filename"] == "IMG_0000.jpg"
    by_folder = ok(studio.client.get(url, params={"folder_id": second["id"]}))["items"]
    assert [p["id"] for p in by_folder] == [waiting]
    by_status = ok(studio.client.get(url, params={"status": "ready"}))["items"]
    assert [p["id"] for p in by_status] == [ready]
    progress = ok(studio.client.get(f"/api/v1/events/{event['id']}/progress"))
    assert progress["counts"] == {
        "pending_upload": 0,
        "uploaded": 1,
        "processing": 0,
        "ready": 1,
        "failed": 0,
    }
    assert progress["pending_jobs"] == 1
    assert progress["oldest_pending_seconds"] >= 0


def test_image_urls_repeat_within_the_hour(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    (photo,) = studio.upload(studio.folder(event), person(ASHA))
    world.clock.moment = world.clock.moment.replace(minute=1)

    first = studio.photos(event)[photo]["thumb_url"]
    world.clock.advance(minutes=50)
    same = studio.photos(event)[photo]["thumb_url"]
    world.clock.advance(minutes=20)

    assert first == same
    assert studio.photos(event)[photo]["thumb_url"] != first


def test_deleting_a_photo_removes_objects_faces_and_matches(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    (photo,) = studio.upload(studio.folder(event), person(ASHA))

    ok(studio.client.delete(f"/api/v1/photos/{photo}"), 204)

    assert world.storage.objects == {}
    with psycopg.connect(world.database_url) as conn:
        assert conn.execute("SELECT count(*) FROM faces").fetchone() == (0,)


def test_retry_is_only_for_failed_photos(world: World) -> None:
    studio = world.studio()
    (photo,) = studio.upload(studio.folder(studio.event()), person(ASHA))

    assert error_code(studio.client.post(f"/api/v1/photos/{photo}/retry")) == (409, "not_failed")
