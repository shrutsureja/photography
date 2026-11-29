"""The contract's error shape: {"error": {"code", "message", "details"}}."""

import logging
from collections.abc import Mapping

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

from photo_api.core.errors import DomainError
from photo_api.core.log_context import current_log_context

_log = logging.getLogger(__name__)

_HTTP_CODES = {404: "not_found", 405: "method_not_allowed", 413: "payload_too_large"}


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, object]
    # Also in the X-Request-ID header and on this request's log lines.
    request_id: str | None


class ErrorResponse(BaseModel):
    error: ErrorBody


def error_response(
    status: int,
    code: str,
    message: str,
    details: Mapping[str, object] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    context = current_log_context()
    body = ErrorResponse(
        error=ErrorBody(
            code=code,
            message=message,
            details=dict(details or {}),
            request_id=context.request_id if context else None,
        )
    )
    return JSONResponse(body.model_dump(mode="json"), status_code=status, headers=headers)


def _on_domain_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, DomainError)
    return error_response(error.status, error.code, error.message, error.details, error.headers)


def _on_validation_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)
    # Only where and why. Pydantic also reports the rejected input, which may be a password or phone number.
    fields = [
        {"field": ".".join(str(part) for part in item["loc"]), "problem": item["msg"]}
        for item in error.errors()
    ]
    return error_response(422, "validation_error", "Some values are not valid.", {"fields": fields})


def _on_http_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, HTTPException)
    code = _HTTP_CODES.get(error.status_code, "bad_request")
    return error_response(error.status_code, code, str(error.detail))


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, _on_domain_error)
    app.add_exception_handler(RequestValidationError, _on_validation_error)
    app.add_exception_handler(HTTPException, _on_http_error)
