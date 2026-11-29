"""Whether the database and the bucket answer."""

import logging
from collections.abc import Callable

from photo_api.core.errors import NotReadyError
from photo_api.core.ports import Storage
from photo_api.logs import describe_error

_log = logging.getLogger(__name__)


class Readiness:
    def __init__(self, ping_database: Callable[[], None], storage: Storage) -> None:
        self._checks: dict[str, Callable[[], object]] = {
            "database": ping_database,
            "storage": lambda: storage.list_keys("", limit=1),
        }

    def check(self) -> None:
        failed: list[str] = []
        for name, run in self._checks.items():
            try:
                run()
            except Exception as error:
                _log.warning("readiness: %s failed: %s", name, describe_error(error))
                failed.append(name)
        if failed:
            raise NotReadyError(details={"failed": failed})
