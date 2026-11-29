"""The only place that wires adapters to services."""

from dataclasses import dataclass

from photo_api.core.clock import Clock, SystemClock
from photo_api.core.rate_limit import RateLimiter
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
    auth: AuthService
    event_admin: EventAdminService

    def close(self) -> None:
        self.db.close()


def build_container(settings: Settings, *, clock: Clock | None = None) -> Container:
    """Builds everything without connecting to anything."""
    clock = clock or SystemClock()
    db = Database(settings.database_url.get_secret_value(), pooled=settings.database_pooled)
    hasher = SecretHasher()
    limiter = RateLimiter(PostgresRateLimitStore(db), clock)
    return Container(
        settings=settings,
        clock=clock,
        db=db,
        auth=AuthService(AuthRepository(db), hasher, limiter, clock),
        event_admin=EventAdminService(EventAdminRepository(db), db, clock),
    )
