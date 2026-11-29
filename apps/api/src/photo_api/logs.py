"""JSON logs on stdout. Selfies, embeddings, phones, share tokens, signed URLs and cookies never appear."""

import json
import logging
import sys
import traceback
from datetime import UTC, datetime

from photo_api.core.log_context import current_log_context

# These log request bodies, signed URLs or headers at DEBUG, whatever LOG_LEVEL says.
_ALWAYS_QUIET = ("boto3", "botocore", "s3transfer", "urllib3", "python_multipart", "multipart", "PIL")
# Passed as `extra=` by our own log calls.
_FIELDS = ("method", "route", "status", "duration_ms", "kind", "attempt", "outcome")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line: dict[str, object] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": record.getMessage(),
        }
        context = current_log_context()
        if context is not None:
            line.update({name: value for name, value in vars(context).items() if value is not None})
        line.update({name: getattr(record, name) for name in _FIELDS if hasattr(record, name)})
        if record.exc_info and record.exc_info[1] is not None:
            # Never the standard traceback text: its message can quote row values or signed URLs.
            line["error"] = describe_error(record.exc_info[1])
        return json.dumps(line, default=str, ensure_ascii=False)


class _StdoutHandler(logging.Handler):
    """Looks up stdout at each line, so a replaced or captured stream is followed."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            sys.stdout.write(self.format(record) + "\n")
            sys.stdout.flush()
        except (OSError, ValueError):
            self.handleError(record)


def configure_logging(level: str) -> None:
    handler = _StdoutHandler()
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=level.upper(), handlers=[handler], force=True)
    for name in _ALWAYS_QUIET:
        logging.getLogger(name).setLevel(logging.WARNING)
    # Uvicorn installs its own plain-text handlers; send its messages through ours instead.
    for name in ("uvicorn", "uvicorn.error"):
        server = logging.getLogger(name)
        server.handlers.clear()
        server.propagate = True
    # Uvicorn's access log prints the full path, which contains the event's share token.
    logging.getLogger("uvicorn.access").disabled = True


def describe_error(error: BaseException) -> str:
    """The error's type and call stack without its message, which can quote row values or signed URLs."""
    frames = "".join(traceback.format_tb(error.__traceback__))
    sqlstate = getattr(error, "sqlstate", None)
    suffix = f" sqlstate={sqlstate}" if sqlstate else ""
    return f"{type(error).__module__}.{type(error).__qualname__}{suffix}\n{frames}"
