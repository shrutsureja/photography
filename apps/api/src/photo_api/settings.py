"""Every environment variable the API, worker and CLI read. Nothing else reads the environment."""

from enum import StrEnum
from typing import Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class FaceEngineName(StrEnum):
    INSIGHTFACE = "insightface"
    FAKE = "fake"


class EventTheme(StrEnum):
    """The guest-side presets a photographer can pick; the web app defines their look."""

    CLASSIC = "classic"
    FESTIVE = "festive"
    MINIMAL = "minimal"
    EVENING = "evening"
    CORPORATE = "corporate"


class Settings(BaseSettings):
    # hide_input_in_errors: a startup error must not print a database password or access key.
    model_config = SettingsConfigDict(
        env_file=".env", env_ignore_empty=True, extra="ignore", frozen=True, hide_input_in_errors=True
    )

    database_url: SecretStr
    database_pooled: bool = False

    storage_endpoint_url: str | None = None
    storage_public_endpoint_url: str | None = None
    storage_region: str = "us-east-1"
    storage_bucket: str
    storage_access_key_id: SecretStr | None = None
    storage_secret_access_key: SecretStr | None = None
    storage_force_path_style: bool = False

    face_engine: FaceEngineName = FaceEngineName.INSIGHTFACE
    face_model: str = "buffalo_l"
    # Selfies matched at once. Each needs memory: see docs/decisions.md.
    face_concurrency: int = Field(default=2, ge=1)
    face_provider: str = "auto"
    # ZIP downloads one worker builds at once.
    zip_concurrency: int = Field(default=3, ge=1, le=16)
    max_image_side: int = Field(default=2000, ge=320)
    det_size: int = Field(default=640, ge=160)

    public_base_url: str = "http://localhost:3000"
    cookie_secure: bool = True
    log_level: str = "INFO"

    @field_validator("public_base_url")
    @classmethod
    def _require_origin(cls, value: str) -> str:
        parts = urlsplit(value)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise ValueError("PUBLIC_BASE_URL must be an http or https URL")
        return value.rstrip("/")

    @model_validator(mode="after")
    def _keys_come_in_pairs(self) -> Self:
        if (self.storage_access_key_id is None) != (self.storage_secret_access_key is None):
            raise ValueError("Set both STORAGE_ACCESS_KEY_ID and STORAGE_SECRET_ACCESS_KEY, or neither")
        return self

    @property
    def public_origin(self) -> str:
        parts = urlsplit(self.public_base_url)
        return f"{parts.scheme}://{parts.netloc}".lower()


def load_settings() -> Settings:
    # pydantic-settings fills required fields from the environment, which the type checker cannot see.
    return Settings()  # pyright: ignore[reportCallIssue]
