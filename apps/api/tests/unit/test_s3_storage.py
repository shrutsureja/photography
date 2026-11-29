"""URL signing and configuration, which need no network."""

from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from botocore import auth as botocore_auth

from photo_api.adapters.storage.s3_compatible import S3CompatibleStorage, content_disposition
from photo_api.container import build_storage
from support import make_settings

NOON = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
SIX_HOURS = timedelta(hours=6)


def storage(**overrides: object) -> S3CompatibleStorage:
    built = build_storage(
        make_settings(
            storage_bucket="wedding",
            storage_access_key_id="AKIAEXAMPLE",
            storage_secret_access_key="not-a-real-secret",
            **overrides,
        )
    )
    assert isinstance(built, S3CompatibleStorage)
    return built


AWS = {"storage_region": "ap-south-1"}
R2 = {
    "storage_endpoint_url": "https://account.r2.cloudflarestorage.com",
    "storage_region": "auto",
    "storage_force_path_style": True,
}
LOCAL = {"storage_endpoint_url": "http://localhost:9100", "storage_force_path_style": True}


@pytest.mark.parametrize(
    ("settings", "host", "path"),
    [
        (AWS, "wedding.s3.ap-south-1.amazonaws.com", "/events/a/b/thumb"),
        (R2, "account.r2.cloudflarestorage.com", "/wedding/events/a/b/thumb"),
        (LOCAL, "localhost:9100", "/wedding/events/a/b/thumb"),
    ],
)
def test_switching_provider_is_only_settings(settings: dict[str, object], host: str, path: str) -> None:
    for url in (
        storage(**settings).presign_get("events/a/b/thumb", expires_in=SIX_HOURS),
        storage(**settings).presign_get("events/a/b/thumb", expires_in=SIX_HOURS, signed_at=NOON),
        storage(**settings)
        .presign_put("events/a/b/thumb", content_type="image/png", expires_in=SIX_HOURS)
        .url,
    ):
        parts = urlsplit(url)
        assert (parts.netloc, parts.path) == (host, path)
        assert parse_qs(parts.query)["X-Amz-Algorithm"] == ["AWS4-HMAC-SHA256"]


def test_urls_use_the_host_browsers_can_reach() -> None:
    adapter = storage(
        storage_endpoint_url="http://storage:9000",
        storage_public_endpoint_url="https://files.example.com",
        storage_force_path_style=True,
    )

    url = adapter.presign_get("k", expires_in=SIX_HOURS, signed_at=NOON)

    assert urlsplit(url).netloc == "files.example.com"


def test_the_same_signing_time_gives_the_same_url() -> None:
    adapter = storage(**LOCAL)

    first = adapter.presign_get("k", expires_in=SIX_HOURS, signed_at=NOON)

    assert adapter.presign_get("k", expires_in=SIX_HOURS, signed_at=NOON) == first
    assert adapter.presign_get("k", expires_in=SIX_HOURS, signed_at=NOON + timedelta(hours=1)) != first
    query = parse_qs(urlsplit(first).query)
    assert query["X-Amz-Date"] == ["20261201T120000Z"]
    assert query["X-Amz-Expires"] == ["21600"]


@pytest.mark.parametrize("download_name", [None, "Priya & Arjun (1).jpg"])
@pytest.mark.parametrize("settings", [AWS, R2, LOCAL])
def test_our_signature_matches_botocores(
    monkeypatch: pytest.MonkeyPatch, settings: dict[str, object], download_name: str | None
) -> None:
    adapter = storage(**settings)
    monkeypatch.setattr(botocore_auth, "get_current_datetime", lambda: NOON.replace(tzinfo=None))

    theirs = adapter.presign_get("events/a/b/original", expires_in=SIX_HOURS, download_name=download_name)
    ours = adapter.presign_get(
        "events/a/b/original", expires_in=SIX_HOURS, signed_at=NOON, download_name=download_name
    )

    assert parse_qs(urlsplit(ours).query) == parse_qs(urlsplit(theirs).query)


def test_upload_signs_only_the_content_type() -> None:
    upload = storage(**LOCAL).presign_put("k", content_type="image/jpeg", expires_in=SIX_HOURS)

    assert upload.headers == {"Content-Type": "image/jpeg"}
    signed = parse_qs(urlsplit(upload.url).query)["X-Amz-SignedHeaders"]
    assert signed == ["content-type;host"]
    assert "checksum" not in upload.url.lower()


def test_download_file_names_cannot_break_the_header() -> None:
    header = content_disposition('a"b\r\nSet-Cookie: x.jpg')

    assert header.startswith('attachment; filename="a_b__Set-Cookie_ x.jpg"')
    assert "\r" not in header
    assert "\n" not in header
