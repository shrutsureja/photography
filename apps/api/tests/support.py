"""Shared test helpers."""

from photo_api.settings import Settings

ORIGIN = "http://localhost:3000"
CSRF_HEADERS = {"X-Requested-With": "photo", "Origin": ORIGIN}


def make_settings(**overrides: object) -> Settings:
    """Settings that ignore any local .env, with harmless defaults."""
    values: dict[str, object] = {
        "database_url": "postgresql://user:db-password@localhost/db",
        "storage_bucket": "photos",
        "public_base_url": ORIGIN,
        "cookie_secure": False,
        "face_engine": "fake",
    }
    # pydantic validates the loose values; _env_file is a pydantic-settings argument pyright cannot see.
    return Settings(_env_file=None, **(values | overrides))  # pyright: ignore[reportCallIssue, reportArgumentType]
