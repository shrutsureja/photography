"""The only place that wires adapters to services."""

from dataclasses import dataclass

from photo_api.core.clock import Clock, SystemClock
from photo_api.settings import Settings


@dataclass(frozen=True)
class Container:
    settings: Settings
    clock: Clock


def build_container(settings: Settings, *, clock: Clock | None = None) -> Container:
    return Container(settings=settings, clock=clock or SystemClock())
