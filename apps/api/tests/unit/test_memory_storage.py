from datetime import timedelta

import pytest

from photo_api.adapters.storage.memory import MemoryStorage
from photo_api.core.errors import NotReadyError
from photo_api.core.ports import ObjectNotFoundError, StorageError
from photo_api.core.readiness import Readiness


def test_round_trip_and_idempotent_delete() -> None:
    storage = MemoryStorage()
    storage.put("events/a/1", b"abc", content_type="image/webp")

    assert storage.get("events/a/1") == b"abc"
    info = storage.head("events/a/1")
    assert info is not None
    assert info.size == 3
    assert storage.list_keys("events/", limit=10) == ["events/a/1"]
    storage.delete("events/a/1")
    storage.delete("events/a/1")
    assert storage.head("events/a/1") is None
    with pytest.raises(ObjectNotFoundError):
        storage.get("events/a/1")
    assert "expires=60" in storage.presign_get("k", expires_in=timedelta(minutes=1))


def test_readiness_names_what_failed() -> None:
    def broken() -> None:
        raise StorageError("down")

    with pytest.raises(NotReadyError) as raised:
        Readiness(broken, MemoryStorage()).check()

    assert raised.value.details == {"failed": ["database"]}
    Readiness(lambda: None, MemoryStorage()).check()
