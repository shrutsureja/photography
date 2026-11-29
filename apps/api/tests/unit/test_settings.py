import pytest
from pydantic import ValidationError

from photo_api.settings import Settings
from support import make_settings


def test_empty_environment_value_means_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COOKIE_SECURE", "")
    monkeypatch.setenv("STORAGE_ENDPOINT_URL", "")

    settings = Settings(_env_file=None, database_url="postgresql://u@h/d", storage_bucket="b")  # pyright: ignore[reportCallIssue, reportArgumentType]

    assert settings.storage_endpoint_url is None
    assert settings.cookie_secure is True


def test_secrets_are_not_printed() -> None:
    settings = make_settings(storage_access_key_id="AKIAEXAMPLE", storage_secret_access_key="very-secret")

    assert "very-secret" not in repr(settings)
    assert "db-password" not in repr(settings)


def test_half_a_key_pair_is_rejected() -> None:
    with pytest.raises(ValidationError, match="both STORAGE_ACCESS_KEY_ID"):
        make_settings(storage_access_key_id="only-one")


def test_public_origin_drops_path_and_slash() -> None:
    assert (
        make_settings(public_base_url="https://Photos.Example.com/app/").public_origin
        == "https://photos.example.com"
    )


@pytest.mark.parametrize("url", ["", "photos.example.com", "ftp://example.com"])
def test_public_base_url_must_be_http(url: str) -> None:
    with pytest.raises(ValidationError):
        make_settings(public_base_url=url)


def test_a_settings_error_does_not_print_secrets() -> None:
    with pytest.raises(ValidationError) as raised:
        make_settings(storage_secret_access_key="very-secret")

    assert "very-secret" not in str(raised.value)
    assert "db-password" not in str(raised.value)
