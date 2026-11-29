"""Domain errors. One HTTP handler maps them to the contract's error shape."""

from collections.abc import Mapping
from types import MappingProxyType


class DomainError(Exception):
    status: int = 400
    code: str = "bad_request"
    message: str = "The request could not be handled."
    headers: Mapping[str, str] = MappingProxyType({})

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        details: Mapping[str, object] | None = None,
    ) -> None:
        self.message = message or type(self).message
        self.code = code or type(self).code
        self.details: dict[str, object] = dict(details or {})
        super().__init__(self.message)


class NotFoundError(DomainError):
    """Also used for things the caller may not see, so existence never leaks."""

    status = 404
    code = "not_found"
    message = "Not found."


class UnauthorizedError(DomainError):
    status = 401
    code = "unauthorized"
    message = "Sign in to continue."


class ForbiddenError(DomainError):
    """Only for requests that fail the CSRF check; hidden resources are NotFoundError."""

    status = 403
    code = "csrf_failed"
    message = "The request did not come from this site."


class ConflictError(DomainError):
    status = 409
    code = "conflict"
    message = "The request conflicts with the current state."


class PayloadTooLargeError(DomainError):
    status = 413
    code = "payload_too_large"
    message = "The request is too large."


class InvalidInputError(DomainError):
    status = 422
    code = "validation_error"
    message = "Some values are not valid."


class RateLimitedError(DomainError):
    status = 429
    code = "rate_limited"
    message = "Too many attempts. Try again later."


class NotReadyError(DomainError):
    status = 503
    code = "not_ready"
    message = "A dependency is not available."


class BusyError(DomainError):
    status = 503
    code = "busy"
    message = "Many people are searching right now. Try again in a few seconds."
    headers = MappingProxyType({"Retry-After": "5"})
