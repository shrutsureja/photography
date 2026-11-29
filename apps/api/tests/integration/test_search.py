import uuid

import psycopg
import pytest
from harness import Guest, World, error_code, ok, person

from images import ASHA, BILAL, DIM, MIDDLE, Patch, picture, selfie
from photo_api.adapters.face.fake import MODEL_NAME, fake_embedding
from photo_api.features.photos.processing_repository import vector_literal


def _bulk_photos(
    database_url: str, event_id: str, folder_id: str, count: int, who: int, level: int = 0
) -> None:
    """Ready photos with one face each, written straight to the database."""
    vector = vector_literal(fake_embedding(who, level))
    photos = [(uuid.uuid4(), f"{uuid.uuid4().hex}{uuid.uuid4().hex}") for _ in range(count)]
    with psycopg.connect(database_url) as conn, conn.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO photos (id, event_id, folder_id, filename, sha256, content_type, status, width,
                                height, bytes_original)
            VALUES (%s, %s, %s, 'bulk.jpg', %s, 'image/jpeg', 'ready', 100, 100, 1)
            """,
            [(photo_id, event_id, folder_id, checksum) for photo_id, checksum in photos],
        )
        cursor.executemany(
            """
            INSERT INTO faces (id, event_id, photo_id, model, embedding, bbox, det_score)
            VALUES (gen_random_uuid(), %s, %s, %s, %s::halfvec(512), '{0,0,1,1}', 1)
            """,
            [(event_id, photo_id, MODEL_NAME, vector) for photo_id, _ in photos],
        )
        conn.execute("ANALYZE")


def test_someone_in_1500_photos_gets_all_1500(world: World) -> None:
    """The spike's HNSW index plus LIMIT returned 40 of 1,500."""
    studio = world.studio()
    event = studio.event()
    folder = studio.folder(event)
    _bulk_photos(world.database_url, event["id"], folder["id"], 1500, who=0)
    for other in range(1, 5):
        _bulk_photos(world.database_url, event["id"], folder["id"], 500, who=other)
    guest = Guest.arrive(world, event)

    found = ok(guest.post_selfie(selfie(ASHA)))
    paged = [photo["id"] for photo in guest.matches(found["search_id"])]

    assert found["match_count"] == 1500
    assert len(paged) == len(set(paged)) == 1500


def test_matches_are_best_distance_per_photo_closest_first(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    folder = studio.folder(event)
    twice = picture(Patch(ASHA, left=20, side=250, value=MIDDLE), Patch(ASHA, left=450, side=250), unique=1)
    group = picture(Patch(ASHA, left=20, side=250, value=MIDDLE), Patch(BILAL, left=450, side=250))
    (best, middle) = studio.upload(folder, twice, group)
    guest = Guest.arrive(world, event)

    matches = guest.matches(guest.search(selfie(ASHA)))

    assert [m["id"] for m in matches] == [best, middle]
    assert matches[0]["distance"] == pytest.approx(0.0, abs=1e-3)
    assert matches[1]["distance"] == pytest.approx(0.3, abs=1e-3)


def test_the_threshold_belongs_to_the_event_and_candidates_are_kept(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    studio.upload(studio.folder(event), person(ASHA, 1), person(ASHA, 2, value=DIM), person(BILAL, 3))
    guest = Guest.arrive(world, event)

    assert ok(guest.post_selfie(selfie(ASHA)))["match_count"] == 1
    with psycopg.connect(world.database_url) as conn:
        kept = conn.execute(
            "SELECT round(distance::numeric, 2)::float, shown FROM search_matches ORDER BY distance"
        ).fetchall()
    assert kept == [(0.0, True), (0.55, False)]

    studio.update(event, max_distance=0.6)

    assert ok(guest.post_selfie(selfie(ASHA)))["match_count"] == 2


def test_only_faces_of_the_current_model_are_compared(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    studio.upload(studio.folder(event), person(ASHA))
    with psycopg.connect(world.database_url) as conn:
        conn.execute("UPDATE faces SET model = 'another-model'")

    assert ok(Guest.arrive(world, event).post_selfie(selfie(ASHA)))["match_count"] == 0


def test_a_guest_with_no_match_gets_an_empty_result(world: World) -> None:
    event = world.studio().event()
    guest = Guest.arrive(world, event)

    result = ok(guest.post_selfie(selfie(ASHA)))

    assert result["match_count"] == 0
    assert guest.matches(result["search_id"]) == []
    assert guest.session()["last_search_id"] == result["search_id"]


@pytest.mark.parametrize(
    ("picture_bytes", "reason"),
    [
        (picture(), "no_face"),
        (picture(Patch(ASHA, left=20, side=300), Patch(BILAL, left=450, side=250)), "multiple_faces"),
        (picture(Patch(ASHA, side=60), size=(400, 300)), "face_too_small"),
        (b"this is not a picture", "unreadable"),
        (picture(Patch(ASHA))[:300], "unreadable"),
    ],
)
def test_rejections_are_told_apart_and_recorded(world: World, picture_bytes: bytes, reason: str) -> None:
    """The spike reported a picture it could not decode as one with no face."""
    event = world.studio().event()
    guest = Guest.arrive(world, event)

    assert error_code(guest.post_selfie(picture_bytes)) == (422, reason)

    assert guest.session()["last_search_id"] is None
    with psycopg.connect(world.database_url) as conn:
        searches = conn.execute("SELECT status FROM searches").fetchall()
        recorded = conn.execute(
            "SELECT properties->>'reason' FROM analytics_events WHERE name = 'selfie_rejected'"
        ).fetchall()
    assert searches == [(reason,)]
    assert recorded == [(reason,)]


def test_a_small_second_face_is_ignored(world: World) -> None:
    studio = world.studio()
    event = studio.event()
    studio.upload(studio.folder(event), person(ASHA))
    with_bystander = picture(Patch(ASHA, left=20, side=300), Patch(BILAL, left=450, side=200))

    assert ok(Guest.arrive(world, event).post_selfie(with_bystander))["match_count"] == 1


def test_a_search_without_consent_is_refused_and_recorded(world: World) -> None:
    event = world.studio().event()
    guest = Guest.arrive(world, event, consent=False)

    assert error_code(guest.post_selfie(selfie(ASHA))) == (422, "consent_required")
    outdated = guest.client.post(f"{guest.base}/consent", json={"consent_version": "1999-01-01"})
    assert error_code(outdated) == (422, "consent_outdated")
    version = ok(guest.client.get(guest.base))["consent_version"]
    assert ok(guest.client.post(f"{guest.base}/consent", json={"consent_version": version}))["consented"]
    ok(guest.post_selfie(selfie(ASHA)))


def test_an_engine_failure_is_not_reported_as_no_face(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    event = world.studio().event()
    guest = Guest.arrive(world, event)

    def broken(_image: object) -> None:
        raise RuntimeError("model exploded")

    monkeypatch.setattr(world.container.face_engine, "detect_and_embed", broken)

    assert error_code(guest.post_selfie(selfie(ASHA))) == (500, "internal_error")
    with psycopg.connect(world.database_url) as conn:
        assert conn.execute("SELECT count(*) FROM searches").fetchone() == (0,)
