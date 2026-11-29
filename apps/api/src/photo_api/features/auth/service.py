"""Photographer accounts and sessions."""

from dataclasses import dataclass
from datetime import timedelta

from photo_api.core.clock import Clock
from photo_api.core.errors import InvalidInputError, UnauthorizedError
from photo_api.core.ids import digest, new_id, new_session_token
from photo_api.core.rate_limit import RateLimit, RateLimiter
from photo_api.core.security import SecretHasher
from photo_api.features.auth.models import User
from photo_api.features.auth.repository import AuthRepository

SESSION_LIFETIME = timedelta(days=14)
LOGIN_FAILURES = RateLimit("login", limit=10, window=timedelta(minutes=15))
MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 200


@dataclass(frozen=True)
class LoginResult:
    user: User
    token: str


def normalise_email(email: str) -> str:
    return email.strip().lower()


class AuthService:
    def __init__(
        self, repository: AuthRepository, hasher: SecretHasher, limiter: RateLimiter, clock: Clock
    ) -> None:
        self._repository = repository
        self._hasher = hasher
        self._limiter = limiter
        self._clock = clock

    def create_user(self, email: str, password: str) -> User:
        email = normalise_email(email)
        local, _, domain = email.partition("@")
        if not local or "." not in domain or any(char.isspace() for char in email):
            raise InvalidInputError("That does not look like an email address.")
        if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
            raise InvalidInputError(
                f"The password needs {MIN_PASSWORD_LENGTH} to {MAX_PASSWORD_LENGTH} characters."
            )
        user_id = new_id()
        self._repository.add_user(user_id, email, self._hasher.hash(password))
        return User(user_id, email)

    def login(self, email: str, password: str) -> LoginResult:
        email = normalise_email(email)
        # Counted before checking, so parallel guesses cannot slip past; a success is handed back.
        self._limiter.take(LOGIN_FAILURES, email)
        found = self._repository.find_credentials(email)
        if not self._hasher.verify(found.password_hash if found else None, password) or found is None:
            raise UnauthorizedError("Email or password is not right.", code="invalid_credentials")
        self._limiter.give_back(LOGIN_FAILURES, email)
        token = new_session_token()
        self._repository.add_session(new_id(), digest(token), found.id, self._clock.now() + SESSION_LIFETIME)
        return LoginResult(User(found.id, found.email), token)

    def authenticate(self, token: str | None) -> User:
        user = self._repository.find_session_user(digest(token), self._clock.now()) if token else None
        if user is None:
            raise UnauthorizedError
        return user

    def logout(self, token: str | None) -> None:
        if token:
            self._repository.delete_session(digest(token))
