"""The schema the web app generates its types from. Needs no database, bucket or environment."""

import json

from photo_api.adapters.storage.memory import MemoryStorage
from photo_api.container import build_container
from photo_api.main import create_app
from photo_api.settings import FaceEngineName, Settings


def openapi_json() -> str:
    # Placeholders: nothing connects while the schema is built.
    settings = Settings(  # pyright: ignore[reportCallIssue]
        _env_file=None,  # pyright: ignore[reportCallIssue]
        database_url="postgresql://schema@localhost/schema",  # pyright: ignore[reportArgumentType]
        storage_bucket="schema",
        storage_access_key_id=None,
        storage_secret_access_key=None,
        face_engine=FaceEngineName.FAKE,
        public_base_url="http://localhost:3000",
        log_level="INFO",
    )
    app = create_app(build_container(settings, storage=MemoryStorage()))
    return json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"
