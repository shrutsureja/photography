"""The only place that wires adapters to services."""

from dataclasses import dataclass

from photo_api.adapters.storage.s3_compatible import S3CompatibleStorage
from photo_api.core.clock import Clock, SystemClock
from photo_api.core.ports import Storage
from photo_api.core.rate_limit import RateLimiter
from photo_api.core.readiness import Readiness
from photo_api.core.security import SecretHasher
from photo_api.db.database import Database
from photo_api.db.rate_limit_store import PostgresRateLimitStore
from photo_api.features.auth.repository import AuthRepository
from photo_api.features.auth.service import AuthService
from photo_api.features.events.admin import EventAdminService
from photo_api.features.events.admin_repository import EventAdminRepository
from photo_api.settings import Settings


@dataclass(frozen=True)
class Container:
    settings: Settings
    clock: Clock
    db: Database
    storage: Storage
    readiness: Readiness
    auth: AuthService
    event_admin: EventAdminService

    def close(self) -> None:
        self.db.close()


def build_storage(settings: Settings) -> Storage:
    key_id, secret = settings.storage_access_key_id, settings.storage_secret_access_key
    return S3CompatibleStorage(
        bucket=settings.storage_bucket,
        region=settings.storage_region,
        endpoint_url=settings.storage_endpoint_url,
        public_endpoint_url=settings.storage_public_endpoint_url,
        access_key_id=key_id.get_secret_value() if key_id else None,
        secret_access_key=secret.get_secret_value() if secret else None,
        force_path_style=settings.storage_force_path_style,
    )


def build_container(
    settings: Settings, *, clock: Clock | None = None, storage: Storage | None = None
) -> Container:
    """Builds everything without connecting to anything."""
    clock = clock or SystemClock()
    db = Database(settings.database_url.get_secret_value(), pooled=settings.database_pooled)
    hasher = SecretHasher()
    limiter = RateLimiter(PostgresRateLimitStore(db), clock)
    storage = storage or build_storage(settings)
    return Container(
        settings=settings,
        clock=clock,
        db=db,
        storage=storage,
        readiness=Readiness(db.ping, storage),
        auth=AuthService(AuthRepository(db), hasher, limiter, clock),
        event_admin=EventAdminService(EventAdminRepository(db), db, clock),
    )
