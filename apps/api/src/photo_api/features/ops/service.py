"""One look at the server's health. Counts and sizes only, nothing about any guest."""

import shutil
from pathlib import Path

from photo_api.features.ops.models import OpsStatus
from photo_api.features.ops.repository import OpsRepository


def resident_memory(status_file: Path = Path("/proc/self/status")) -> int | None:
    """This process's resident memory in bytes, or None where Linux does not report it."""
    try:
        lines = status_file.read_text().splitlines()
    except OSError:
        return None
    for line in lines:
        if line.startswith("VmRSS:"):
            return int(line.split()[1]) * 1024
    return None


class OpsService:
    def __init__(self, repository: OpsRepository) -> None:
        self._repository = repository

    def status(self) -> OpsStatus:
        queues = self._repository.queue_status()
        return OpsStatus(
            **vars(queues), memory_bytes=resident_memory(), disk_free_bytes=shutil.disk_usage("/").free
        )
