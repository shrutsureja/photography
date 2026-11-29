"""Logging setup. Selfies, embeddings, phones, share tokens, presigned URLs and cookies are never logged."""

import logging
import traceback

# These log request bodies, signed URLs or headers at DEBUG, whatever LOG_LEVEL says.
_ALWAYS_QUIET = ("boto3", "botocore", "s3transfer", "urllib3", "python_multipart", "multipart", "PIL")


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=level.upper(), format="%(asctime)s %(levelname)s %(name)s %(message)s", force=True
    )
    for name in _ALWAYS_QUIET:
        logging.getLogger(name).setLevel(logging.WARNING)
    # Uvicorn's access log prints the full path, which contains the event's share token.
    logging.getLogger("uvicorn.access").disabled = True


def describe_error(error: BaseException) -> str:
    """The error's type and call stack without its message, which can quote row values or signed URLs."""
    frames = "".join(traceback.format_tb(error.__traceback__))
    sqlstate = getattr(error, "sqlstate", None)
    suffix = f" sqlstate={sqlstate}" if sqlstate else ""
    return f"{type(error).__module__}.{type(error).__qualname__}{suffix}\n{frames}"
