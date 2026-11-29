import pytest

from photo_api.settings import Settings


@pytest.fixture(autouse=True)
def hermetic_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never pick up settings from the developer's shell, such as a real bucket or database."""
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
