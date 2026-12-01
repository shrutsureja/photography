"""Selfie search. The selfie and its embedding live only in this process's memory, for one call.

Nothing here logs, stores or returns either of them.
"""

import time
import uuid
from typing import NoReturn

from photo_api.core.errors import DomainError, InvalidInputError, NotFoundError
from photo_api.core.ids import new_id
from photo_api.core.imaging import SELFIE_MAX_PIXELS, ImageUnreadableError, decode_image
from photo_api.core.pagination import CountedPage, PageRequest
from photo_api.core.ports import Face, FaceEngine, Transactor
from photo_api.features.analytics.models import EventName
from photo_api.features.analytics.service import AnalyticsService
from photo_api.features.gallery.models import MatchView
from photo_api.features.gallery.service import GalleryService
from photo_api.features.guests.models import GuestSession
from photo_api.features.guests.service import CONSENT_VERSION
from photo_api.features.search.models import (
    COMPLETED,
    Rejection,
    SearchOutcome,
    SearchRecord,
    Verdict,
)
from photo_api.features.search.repository import SearchRepository
from photo_api.features.search.selfie import choose_face

MAX_SELFIE_BYTES = 10 * 1024 * 1024
# Matches up to here are kept, shown or not, to judge a looser threshold later.
CANDIDATE_DISTANCE = 0.6

_MESSAGES = {
    Rejection.NO_FACE: "We could not find a face. Face the camera in good light.",
    Rejection.MULTIPLE_FACES: "There is more than one face. Take a photo of just yourself.",
    Rejection.FACE_TOO_SMALL: "Your face is too small in the picture. Hold the phone closer.",
    Rejection.UNREADABLE: "We could not read that picture. Use a JPEG, PNG or WebP photo.",
    Rejection.CONSENT_REQUIRED: "Agree to face matching first.",
}


class SelfieRejectedError(DomainError):
    status = 422

    def __init__(self, reason: Rejection) -> None:
        super().__init__(_MESSAGES[reason], code=reason)


def _milliseconds(since: float) -> int:
    return round((time.perf_counter() - since) * 1000)


class SearchService:
    def __init__(
        self,
        repository: SearchRepository,
        engine: FaceEngine,
        gallery: GalleryService,
        analytics: AnalyticsService,
        transactor: Transactor,
        *,
        decode_side: int,
    ) -> None:
        self._repository = repository
        self._engine = engine
        self._gallery = gallery
        self._analytics = analytics
        self._transactor = transactor
        self._decode_side = decode_side

    def require_consent(self, session: GuestSession) -> None:
        """Called before the selfie is even read."""
        if not session.consented:
            self._analytics.record(
                session.event.id,
                EventName.SELFIE_REJECTED,
                session.actor,
                {"reason": Rejection.CONSENT_REQUIRED},
            )
            raise SelfieRejectedError(Rejection.CONSENT_REQUIRED)

    def search(self, session: GuestSession, selfie: bytes) -> SearchOutcome:
        self.require_consent(session)
        started = time.perf_counter()
        face = self._find_face(session, selfie)
        embed_ms = _milliseconds(started)
        threshold = session.event.max_distance
        search_id = new_id()
        with self._transactor.transaction():
            if not self._repository.session_still_consents(session.id, CONSENT_VERSION):
                raise SelfieRejectedError(Rejection.CONSENT_REQUIRED)
            queried = time.perf_counter()
            candidates = self._repository.scan(
                session.event.id,
                self._engine.model_name,
                face.embedding,
                unlocked=session.unlocked,
                ceiling=max(CANDIDATE_DISTANCE, threshold),
            )
            query_ms = _milliseconds(queried)
            best = candidates[0].distance if candidates else None
            self._repository.add(
                SearchRecord(
                    id=search_id,
                    event_id=session.event.id,
                    session_id=session.id,
                    guest_id=session.guest_id,
                    status=COMPLETED,
                    match_count=0,
                    best_distance=best,
                    embed_ms=embed_ms,
                    query_ms=query_ms,
                )
            )
            self._repository.add_matches(search_id, candidates, threshold)
            # Counted in the database so it agrees exactly with what the pages return.
            matches = self._repository.count_shown(search_id, session.id)
            self._repository.set_match_count(search_id, matches)
            self._analytics.record(
                session.event.id,
                EventName.SEARCH_COMPLETED,
                session.actor,
                {"matches": matches, "best_distance": best, "embed_ms": embed_ms, "query_ms": query_ms},
            )
        return SearchOutcome(search_id, matches)

    def _find_face(self, session: GuestSession, selfie: bytes) -> Face:
        try:
            decoded = decode_image(selfie, max_pixels=SELFIE_MAX_PIXELS, max_side=self._decode_side)
        except ImageUnreadableError:
            self._reject(session, Rejection.UNREADABLE)
        # An engine failure is not "no face": it propagates and the guest is told something broke.
        chosen = choose_face(self._engine.detect_and_embed(decoded.image))
        if isinstance(chosen, Rejection):
            self._reject(session, chosen)
        return chosen

    def _reject(self, session: GuestSession, reason: Rejection) -> NoReturn:
        """A rejected selfie is a lost guest, so it is recorded before the error is raised."""
        with self._transactor.transaction():
            self._repository.add(
                SearchRecord(
                    id=new_id(),
                    event_id=session.event.id,
                    session_id=session.id,
                    guest_id=session.guest_id,
                    status=reason,
                    match_count=0,
                    best_distance=None,
                    embed_ms=None,
                    query_ms=None,
                )
            )
            self._analytics.record(
                session.event.id, EventName.SELFIE_REJECTED, session.actor, {"reason": reason}
            )
        raise SelfieRejectedError(reason)

    def matches(
        self, session: GuestSession, search_id: uuid.UUID, page: PageRequest
    ) -> CountedPage[MatchView]:
        self.require_own(session, search_id)
        return self._gallery.matches(session, search_id, page)

    def feedback(
        self, session: GuestSession, search_id: uuid.UUID, verdict: Verdict, photo_id: uuid.UUID | None
    ) -> None:
        self.require_own(session, search_id)
        if (verdict is Verdict.NOT_ME) != (photo_id is not None):
            raise InvalidInputError("`not_me` needs a photo_id and `missing_photos` takes none.")
        with self._transactor.transaction():
            distance = None
            if photo_id is not None:
                distance = self._repository.shown_distance(search_id, photo_id, unlocked=session.unlocked)
                if distance is None:
                    raise NotFoundError
            if self._repository.add_feedback(search_id, photo_id, verdict) and distance is not None:
                self._analytics.record(
                    session.event.id, EventName.MATCH_REJECTED, session.actor, {"distance": distance}
                )

    def latest_search_id(self, session_id: uuid.UUID) -> uuid.UUID | None:
        return self._repository.latest_search_id(session_id)

    def erase(self, session_id: uuid.UUID) -> None:
        self._repository.erase(session_id)

    def require_own(self, session: GuestSession, search_id: uuid.UUID) -> None:
        if not self._repository.is_completed_search_of(search_id, session.id):
            raise NotFoundError
