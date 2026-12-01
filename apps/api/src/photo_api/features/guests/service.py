"""Guest entry, consent, unlock and erasure."""

import re
import uuid
from dataclasses import replace
from datetime import timedelta
from typing import Protocol

from photo_api.core.clock import Clock
from photo_api.core.errors import InvalidInputError, NotFoundError, UnauthorizedError
from photo_api.core.ids import digest, new_id, new_session_token
from photo_api.core.photo_urls import PhotoUrls
from photo_api.core.ports import Transactor
from photo_api.core.rate_limit import RateLimit, RateLimiter
from photo_api.core.security import SecretHasher
from photo_api.features.analytics.models import Actor, EventName
from photo_api.features.analytics.service import AnalyticsService
from photo_api.features.events.models import PublishedEvent
from photo_api.features.events.service import EventsService
from photo_api.features.guests.models import EnterResult, GuestSession, PublicEventView, SessionRecord
from photo_api.features.guests.phone import normalise_phone
from photo_api.features.guests.repository import GuestRepository

# Change this whenever the consent wording changes; guests are then asked again.
CONSENT_VERSION = "2026-11-29"
SESSION_LIFETIME = timedelta(days=90)
# Every try counts against the session; only failures count against the event.
UNLOCK_PER_SESSION = RateLimit("unlock-session", limit=5, window=timedelta(minutes=15))
UNLOCK_PER_EVENT = RateLimit("unlock-event", limit=100, window=timedelta(minutes=15))


class SessionData(Protocol):
    """Something another feature keeps for a session, deleted when the guest erases their data."""

    def erase(self, session_id: uuid.UUID) -> None: ...


class SearchHistory(SessionData, Protocol):
    """What guests need from the search feature."""

    def latest_search_id(self, session_id: uuid.UUID) -> uuid.UUID | None: ...


class GuestsService:
    def __init__(
        self,
        repository: GuestRepository,
        events: EventsService,
        analytics: AnalyticsService,
        searches: SearchHistory,
        downloads: SessionData,
        hasher: SecretHasher,
        limiter: RateLimiter,
        transactor: Transactor,
        clock: Clock,
        urls: PhotoUrls,
    ) -> None:
        self._repository = repository
        self._events = events
        self._analytics = analytics
        self._searches = searches
        self._downloads = downloads
        self._hasher = hasher
        self._limiter = limiter
        self._transactor = transactor
        self._clock = clock
        self._urls = urls

    def public_event(self, slug: str) -> PublicEventView:
        event = self._events.published(slug)
        cover_id = self._events.public_cover_photo(event.id)
        return PublicEventView(
            name=event.name,
            event_date=event.event_date,
            cover_url=None if cover_id is None else self._urls.for_photo(event.id, cover_id).preview_url,
            photo_count=self._events.public_photo_count(event.id),
            browse_public=event.browse_public,
            consent_version=CONSENT_VERSION,
            theme=event.theme,
        )

    def enter(
        self, slug: str, name: str, phone: str, consent_version: str | None, visitor_id: uuid.UUID
    ) -> EnterResult:
        """Always a new session with nothing granted, whether or not the phone has been seen."""
        event = self._events.published(slug)
        if consent_version is not None:
            self._require_current(consent_version)
        number = normalise_phone(phone)
        token = new_session_token()
        session_id = new_id()
        now = self._clock.now()
        actor = Actor(visitor_id, session_id)
        with self._transactor.transaction():
            if not self._repository.lock_published_event(event.id):
                raise NotFoundError
            guest_id, returning = self._repository.save_guest(event.id, name, number)
            self._repository.add_session(
                session_id,
                digest(token),
                event.id,
                guest_id,
                name,
                visitor_id,
                now + SESSION_LIFETIME,
            )
            self._analytics.record(event.id, EventName.GUEST_ENTERED, actor, {"returning": returning})
            if consent_version is not None:
                self._repository.give_consent(session_id, guest_id, consent_version, now)
                self._analytics.record(event.id, EventName.CONSENT_GIVEN, actor, {"returning": returning})
        session = GuestSession(
            id=session_id,
            guest_id=guest_id,
            guest_name=name,
            visitor_id=visitor_id,
            event=event,
            consented=consent_version is not None,
            unlocked=False,
        )
        return EnterResult(session, token)

    def authenticate(self, event: PublishedEvent, token: str | None) -> GuestSession:
        record = self._repository.find_session(digest(token), event.id, self._clock.now()) if token else None
        if record is None:
            raise UnauthorizedError
        return _session(event, record)

    def session_by_id(self, session_id: uuid.UUID) -> GuestSession | None:
        """For work done on a guest's behalf. None once the session or the event is no longer open."""
        found = self._repository.find_session_by_id(session_id, self._clock.now())
        if found is None:
            return None
        try:
            event = self._events.published(found[0])
        except NotFoundError:
            return None
        return _session(event, found[1])

    def last_search_id(self, session: GuestSession) -> uuid.UUID | None:
        return self._searches.latest_search_id(session.id)

    def consent(self, session: GuestSession, consent_version: str) -> GuestSession:
        self._require_current(consent_version)
        with self._transactor.transaction():
            self._repository.give_consent(session.id, session.guest_id, consent_version, self._clock.now())
            if not session.consented:
                self._analytics.record(session.event.id, EventName.CONSENT_GIVEN, session.actor)
        return replace(session, consented=True)

    def unlock(self, session: GuestSession, code: str) -> GuestSession:
        self._limiter.take(UNLOCK_PER_SESSION, str(session.id))
        self._limiter.take(UNLOCK_PER_EVENT, str(session.event.id))
        typed = re.sub(r"[\s-]", "", code).upper()
        if not self._hasher.verify(session.event.unlock_code_hash, typed):
            self._analytics.record(session.event.id, EventName.UNLOCK_FAILED, session.actor)
            raise InvalidInputError("That code is not right.", code="invalid_code")
        self._limiter.give_back(UNLOCK_PER_EVENT, str(session.event.id))
        with self._transactor.transaction():
            # The version read together with the hash: a code rotated meanwhile does not unlock.
            self._repository.unlock(session.id, session.event.unlock_version, self._clock.now())
            self._analytics.record(session.event.id, EventName.UNLOCK_SUCCEEDED, session.actor)
        return replace(session, unlocked=True)

    def erase(self, session: GuestSession) -> None:
        """Deletes this session's searches and matches and withdraws its consent."""
        with self._transactor.transaction():
            self._repository.withdraw_consent(session.id, session.guest_id)
            self._searches.erase(session.id)
            self._downloads.erase(session.id)

    def _require_current(self, consent_version: str) -> None:
        if consent_version != CONSENT_VERSION:
            raise InvalidInputError(
                "The consent text has changed. Reload and agree again.", code="consent_outdated"
            )


def _session(event: PublishedEvent, record: SessionRecord) -> GuestSession:
    return GuestSession(
        id=record.id,
        guest_id=record.guest_id,
        guest_name=record.guest_name,
        visitor_id=record.visitor_id,
        event=event,
        consented=record.consent_version == CONSENT_VERSION,
        unlocked=record.unlocked,
    )
