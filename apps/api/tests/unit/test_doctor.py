"""Doctor against fakes; the real bucket path is covered in tests/integration."""

from collections.abc import Mapping
from urllib.parse import parse_qs, unquote, urlsplit

import pytest

from photo_api.adapters.storage.memory import MemoryStorage
from photo_api.container import build_container
from photo_api.doctor import run_checks
from support import make_settings


def test_doctor_reports_each_part_and_cleans_up(monkeypatch: pytest.MonkeyPatch) -> None:
    storage = MemoryStorage()
    container = build_container(
        make_settings(database_url="postgresql://nobody@127.0.0.1:1/none"), storage=storage
    )
    monkeypatch.setattr(container.db, "ping", lambda: (_ for _ in ()).throw(ConnectionError("refused")))

    def fetch(
        method: str, url: str, headers: Mapping[str, str], body: bytes | None
    ) -> tuple[bytes, Mapping[str, str]]:
        parts = urlsplit(url)
        key = unquote(parts.path.lstrip("/"))
        if method == "PUT":
            assert body is not None
            storage.put(key, body, content_type=headers["Content-Type"])
            return b"", {}
        assert "download" in parse_qs(parts.query)
        return storage.get(key), {"content-disposition": "attachment; filename=x"}

    results = {result.name: result for result in run_checks(container, fetch)}

    assert not results["database"].ok
    assert "refused" in results["database"].detail
    assert results["bucket"].ok, results["bucket"].detail
    assert results["multipart"].ok, results["multipart"].detail
    assert results["presigned URLs"].ok, results["presigned URLs"].detail
    assert results["face model"].ok
    assert storage.objects == {}
    assert storage.uploads == {}
