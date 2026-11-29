import uuid
from dataclasses import dataclass
from datetime import date

from photo_api.features.analytics.models import Actor
from photo_api.features.events.models import PublishedEvent


@dataclass(frozen=True)
class SessionRecord:
    id: uuid.UUID
    guest_id: uuid.UUID
    guest_name: str
    visitor_id: uuid.UUID
    consent_version: str | None
    unlocked: bool


@dataclass(frozen=True)
class GuestSession:
    """A guest as the other features see one. Access decisions come from these flags only."""

    id: uuid.UUID
    guest_id: uuid.UUID
    guest_name: str
    visitor_id: uuid.UUID
    event: PublishedEvent
    consented: bool
    unlocked: bool

    @property
    def can_browse(self) -> bool:
        return self.event.browse_public or self.unlocked

    @property
    def actor(self) -> Actor:
        return Actor(visitor_id=self.visitor_id, session_id=self.id)


@dataclass(frozen=True)
class EnterResult:
    session: GuestSession
    token: str


@dataclass(frozen=True)
class PublicEventView:
    name: str
    event_date: date
    cover_url: str | None
    photo_count: int
    browse_public: bool
    consent_version: str
    theme: str
