"""`photo doctor`: does this configuration work against the real database, bucket and model?"""

import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from PIL import Image

from photo_api.container import Container
from photo_api.core.ids import new_id
from photo_api.db import migrate

_PAYLOAD = b"photo doctor check"
_TIMEOUT_SECONDS = 20
_URL_LIFETIME = timedelta(minutes=5)

# method, url, headers, body -> response body and headers
Fetch = Callable[[str, str, Mapping[str, str], bytes | None], tuple[bytes, Mapping[str, str]]]


@dataclass(frozen=True)
class CheckResult:
    name: str
    ok: bool
    detail: str = ""


class CheckFailedError(Exception):
    pass


def http_fetch(
    method: str, url: str, headers: Mapping[str, str], body: bytes | None
) -> tuple[bytes, Mapping[str, str]]:
    request = urllib.request.Request(url, data=body, headers=dict(headers), method=method)
    with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS) as response:
        return response.read(), {key.lower(): value for key, value in response.headers.items()}


def _expect(condition: bool, problem: str) -> None:
    if not condition:
        raise CheckFailedError(problem)


def _check_database(container: Container) -> str:
    container.db.ping()
    pending = [
        state.name
        for state in migrate.status(container.settings.database_url.get_secret_value())
        if state.applied_at is None
    ]
    _expect(not pending, f"pending migrations: {', '.join(pending)}. Run `photo migrate up`.")
    with container.db.connection() as conn:
        conn.execute("SELECT '[1,2,3]'::halfvec(3) <=> '[1,2,3]'::halfvec(3)")
    return "reachable, migrated, pgvector works"


def _check_bucket(container: Container, key: str) -> str:
    storage = container.storage
    storage.put(key, _PAYLOAD, content_type="text/plain")
    info = storage.head(key)
    _expect(info is not None and info.size == len(_PAYLOAD), "HEAD did not report the object")
    _expect(storage.get(key) == _PAYLOAD, "GET returned different bytes")
    _expect(key in storage.list_keys(key, limit=2), "listing did not include the object")
    storage.delete(key)
    _expect(storage.head(key) is None, "the object survived DELETE")
    return "write, read, list and delete work"


def _check_multipart(container: Container, key: str) -> str:
    """What ZIP downloads need. R2 and S3 differ from local servers here, so try the real bucket."""
    storage = container.storage
    upload_id = storage.create_multipart(key, content_type="application/zip")
    try:
        tag = storage.upload_part(key, upload_id, 1, _PAYLOAD)
        storage.complete_multipart(key, upload_id, [tag])
        _expect(b"".join(storage.stream(key, chunk_size=4)) == _PAYLOAD, "streaming returned different bytes")
        abandoned = storage.create_multipart(key, content_type="application/zip")
        storage.abort_multipart(key, abandoned)
    finally:
        storage.abort_multipart(key, upload_id)
        storage.delete(key)
    return "multipart upload, abort and streaming work"


def _check_presigned(container: Container, key: str, fetch: Fetch) -> str:
    storage = container.storage
    upload = storage.presign_put(key, content_type="text/plain", expires_in=_URL_LIFETIME)
    fetch("PUT", upload.url, upload.headers, _PAYLOAD)
    try:
        info = storage.head(key)
        _expect(info is not None and info.size == len(_PAYLOAD), "the presigned PUT did not store the object")
        url = storage.presign_get(
            key,
            expires_in=_URL_LIFETIME,
            signed_at=datetime.now(UTC).replace(second=0, microsecond=0),
            download_name="doctor check.txt",
        )
        body, headers = fetch("GET", url, {}, None)
        _expect(body == _PAYLOAD, "the presigned GET returned different bytes")
        _expect(
            headers.get("content-disposition", "").startswith("attachment"),
            "the download file name header was not applied",
        )
    finally:
        storage.delete(key)
    return "presigned PUT and GET work from this machine (CORS is not checked)"


def _check_face_model(container: Container) -> str:
    engine = container.face_engine
    engine.load()
    engine.detect_and_embed(Image.new("RGB", (320, 320), (128, 128, 128)))
    return f"{engine.model_name} loads and runs"


def run_checks(container: Container, fetch: Fetch = http_fetch) -> list[CheckResult]:
    key = f"checks/{new_id()}"
    checks: list[tuple[str, Callable[[], str]]] = [
        ("database", lambda: _check_database(container)),
        ("bucket", lambda: _check_bucket(container, key)),
        ("multipart", lambda: _check_multipart(container, f"{key}-multipart")),
        ("presigned URLs", lambda: _check_presigned(container, f"{key}-signed", fetch)),
        ("face model", lambda: _check_face_model(container)),
    ]
    results: list[CheckResult] = []
    for name, check in checks:
        try:
            results.append(CheckResult(name, True, check()))
        except Exception as error:
            # The point of this command is to report any failure; it ends up in the exit code.
            first_line = (str(error).splitlines() or [""])[0]
            results.append(CheckResult(name, False, f"{type(error).__name__}: {first_line}"))
    return results
