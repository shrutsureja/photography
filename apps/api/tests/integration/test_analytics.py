import psycopg
import pytest
from harness import Guest, Json, World, error_code, ok, person

from images import ASHA, BILAL, DEV, picture, selfie


def _track(guest: Guest, name: str, properties: dict[str, Json]) -> int:
    body = {"name": name, "properties": properties}
    return guest.client.post(f"{guest.base}/track", json=body).status_code


def test_statistics_for_a_scripted_evening(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    public = studio.folder(event, "Ceremony", "public")
    private = studio.folder(event, "Family", "private")
    a, _b = studio.upload(public, person(ASHA, 1), person(BILAL, 2))
    studio.upload(private, person(ASHA, 3))
    studio.upload(public, person(ASHA, 4), process=False)
    code = studio.unlock_code(event)

    onlooker = world.client()
    base = f"/api/v1/public/events/{event['slug']}"
    ok(onlooker.get(base))
    opened = {"name": "link_opened", "properties": {"in_app": True}}
    ok(onlooker.post(f"{base}/track", json=opened), 204)
    ok(onlooker.post(f"{base}/track", json=opened), 204)

    happy = Guest.arrive(world, event, phone="9000000001")
    assert _track(happy, "link_opened", {"in_app": False}) == 204
    assert _track(happy, "selfie_opened", {"source": "camera"}) == 204
    search_id = happy.search(selfie(ASHA))
    ok(happy.download(a))
    assert _track(happy, "photo_viewed", {"scope": "own"}) == 204
    feedback = {"verdict": "not_me", "photo_id": a}
    for _ in range(2):
        ok(happy.client.post(f"{happy.base}/searches/{search_id}/feedback", json=feedback), 204)
    ok(
        happy.client.post(f"{happy.base}/searches/{search_id}/feedback", json={"verdict": "missing_photos"}),
        204,
    )
    ok(happy.download(a))
    happy.unlock("WRONGCOD")
    ok(happy.unlock(code))

    unlucky = Guest.arrive(world, event, phone="9000000002")
    unlucky.post_selfie(picture())
    unlucky.search(selfie(DEV))
    Guest.arrive(world, event, phone="9000000003", consent=False).post_selfie(selfie(ASHA))

    stats = studio.stats(event)

    assert stats["funnel"] == {
        "opened": 2,
        "entered": 3,
        "consented": 2,
        "searched": 2,
        "matched": 1,
        "downloaded": 1,
    }
    matching = stats["matching"]
    assert matching["searches"] == 2
    assert matching["zero_match"] == {"numerator": 1, "denominator": 2}
    assert matching["rejected"] == {"numerator": 1, "denominator": 3}
    assert matching["rejections"] == {
        "no_face": 1,
        "multiple_faces": 0,
        "face_too_small": 0,
        "unreadable": 0,
        "consent_required": 1,
    }
    assert matching["not_me"] == {"numerator": 1, "denominator": 1}
    assert matching["missing_photos_reports"] == 1
    for timing in ("search_ms", "embed_ms", "query_ms"):
        assert matching[timing]["p50"] <= matching[timing]["p95"]
    library = stats["library"]
    assert {(row["status"], row["visibility"]): row["count"] for row in library["photos"]} == {
        ("ready", "public"): 2,
        ("ready", "private"): 1,
        ("uploaded", "public"): 1,
    }
    assert library["faces"] == 3
    assert library["faces_per_photo"] == {"numerator": 3, "denominator": 3}
    cost = stats["cost"]
    originals = {key: obj for key, obj in world.storage.objects.items() if key.endswith("original")}
    assert cost["bytes_original"] == sum(len(o.data) for o in originals.values())
    assert cost["bytes_preview"] > 0
    assert cost["bytes_per_photo"]["denominator"] == 3
    assert cost["faces_table_bytes_per_row"]["denominator"] == 3
    assert cost["cpu_seconds_per_photo"]["denominator"] == 3
    assert cost["upload_to_searchable_seconds"]["p50"] >= 0
    assert cost["downloads"] == 2
    size = next(len(o.data) for key, o in originals.items() if a in key)
    assert cost["download_bytes"] == 2 * size
    with psycopg.connect(world.database_url) as conn:
        names = dict(conn.execute("SELECT name, count(*) FROM analytics_events GROUP BY name").fetchall())
        scopes = conn.execute(
            """
            SELECT properties->>'scope' FROM analytics_events
            WHERE name = 'download_requested' ORDER BY created_at
            """
        ).fetchall()
    assert (names["unlock_failed"], names["unlock_succeeded"], names["match_rejected"]) == (1, 1, 1)
    # The second download came after "not me", so it was no longer one of the guest's own.
    assert scopes == [("own",), ("all",)]


def test_an_empty_event_has_empty_statistics(world: World) -> None:
    studio = world.studio()

    stats = studio.stats(studio.event())

    assert stats["matching"]["zero_match"] == {"numerator": 0, "denominator": 0}
    assert stats["matching"]["search_ms"] == {"p50": None, "p95": None}
    assert stats["library"]["photos"] == []


@pytest.mark.parametrize(
    "body",
    [
        {"name": "download_requested", "properties": {"bytes": 1}},
        {"name": "search_completed", "properties": {}},
        {"name": "link_opened", "properties": {"in_app": True, "phone": "9812345678"}},
        {"name": "link_opened", "properties": {"in_app": "yes"}},
        {"name": "selfie_opened", "properties": {"source": "somewhere"}},
        {"name": "photo_viewed", "properties": {}},
    ],
)
def test_only_allow_listed_browser_events_are_accepted(world: World, body: dict[str, Json]) -> None:
    event = world.studio().event()

    response = world.client().post(f"/api/v1/public/events/{event['slug']}/track", json=body)

    assert error_code(response) == (422, "validation_error")
    assert "9812345678" not in response.text


def test_the_visitor_cookie_joins_the_steps(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    guest = Guest.arrive(world, event)
    _track(guest, "link_opened", {"in_app": False})
    guest.client.cookies.set("photo_visitor", "not-a-uuid")
    other = world.client()
    ok(other.get(f"/api/v1/public/events/{event['slug']}"))

    with psycopg.connect(world.database_url) as conn:
        distinct = conn.execute("SELECT count(DISTINCT visitor_id) FROM analytics_events").fetchone()

    assert distinct == (1,)
