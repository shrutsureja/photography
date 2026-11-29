"""Pure ASGI middleware: safe request log and 500s, CSRF check, body size limit."""

import logging
import time
import uuid

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from photo_api.core.errors import ForbiddenError, PayloadTooLargeError
from photo_api.core.log_context import LogContext, log_context
from photo_api.http.errors import error_response
from photo_api.logs import describe_error

_log = logging.getLogger("photo_api.request")

_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
_CSRF_HEADER = "x-requested-with"
_CSRF_VALUE = "photo"


def _route_template(scope: Scope) -> str:
    # Never the real path: it carries the event's share token.
    return getattr(scope.get("route"), "path", "unmatched")


def _path_event(scope: Scope) -> str | None:
    value = scope.get("path_params", {}).get("event_id")
    try:
        return str(uuid.UUID(str(value)))
    except ValueError:
        return None


class RequestLogMiddleware:
    """Gives each request an id, logs it, and turns unexpected errors into a safe 500."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        # Always our own id: one sent by a client could smuggle anything into the logs.
        with log_context(LogContext(request_id=uuid.uuid4().hex)) as context:
            await self._handle(scope, receive, send, context)

    async def _handle(self, scope: Scope, receive: Receive, send: Send, context: LogContext) -> None:
        started = time.perf_counter()
        status = 500
        response_started = False

        async def send_wrapper(message: Message) -> None:
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                status = message["status"]
                response_started = True
                MutableHeaders(scope=message)["X-Request-ID"] = context.request_id or ""
            await send(message)

        try:
            await self._app(scope, receive, send_wrapper)
        except Exception as error:
            _log.error(
                "unhandled error on %s %s: %s",
                scope["method"],
                _route_template(scope),
                describe_error(error),
            )
            if response_started:
                # Nothing safe can be sent now, and re-raising would let the server log the message.
                return
            response = error_response(500, "internal_error", "Something went wrong.")
            await response(scope, receive, send_wrapper)
        finally:
            context.event_id = context.event_id or _path_event(scope)
            _log.info(
                "request",
                extra={
                    "method": scope["method"],
                    "route": _route_template(scope),
                    "status": status,
                    "duration_ms": round((time.perf_counter() - started) * 1000),
                },
            )


class CsrfMiddleware:
    """State-changing requests need `X-Requested-With: photo` and an Origin equal to the web app's."""

    def __init__(self, app: ASGIApp, *, allowed_origin: str) -> None:
        self._app = app
        self._allowed_origin = allowed_origin

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] in _SAFE_METHODS:
            await self._app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        origin = headers.get("origin", "").lower()
        if headers.get(_CSRF_HEADER) != _CSRF_VALUE or origin != self._allowed_origin:
            error = ForbiddenError()
            await error_response(error.status, error.code, error.message)(scope, receive, send)
            return
        await self._app(scope, receive, send)


class BodyLimitMiddleware:
    """Caps request bodies before anything buffers them. Selfie uploads get a larger allowance."""

    def __init__(self, app: ASGIApp, *, default_limit: int, large_limit: int, large_suffix: str) -> None:
        self._app = app
        self._default_limit = default_limit
        self._large_limit = large_limit
        self._large_suffix = large_suffix

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        limit = self._large_limit if scope["path"].endswith(self._large_suffix) else self._default_limit
        declared = Headers(scope=scope).get("content-length", "")
        if declared.isdigit() and int(declared) > limit:
            await self._reject(scope, receive, send)
            return
        # Chunked bodies declare no length, so count what actually arrives.
        buffered: list[Message] = []
        received = 0
        more_body = True
        while more_body:
            message = await receive()
            buffered.append(message)
            if message["type"] != "http.request":
                break
            received += len(message.get("body", b""))
            if received > limit:
                await self._reject(scope, receive, send)
                return
            more_body = message.get("more_body", False)

        async def replay() -> Message:
            if buffered:
                return buffered.pop(0)
            return await receive()

        await self._app(scope, replay, send)

    async def _reject(self, scope: Scope, receive: Receive, send: Send) -> None:
        error = PayloadTooLargeError()
        await error_response(error.status, error.code, error.message)(scope, receive, send)
