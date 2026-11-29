"""A disposable Postgres with pgvector. Needs Docker and the pgvector/pgvector:pg16 image."""

import os
import uuid
from collections.abc import Callable, Generator

import psycopg
import pytest

from photo_api.db import migrate

# The cleanup sidecar is another image to download; the context manager below removes the container.
os.environ.setdefault("TESTCONTAINERS_RYUK_DISABLED", "true")

from harness import FakeClock, World
from testcontainers.community.postgres import PostgresContainer

from photo_api.adapters.face.fake import FakeFaceEngine
from photo_api.adapters.storage.memory import MemoryStorage
from photo_api.container import build_container
from photo_api.main import create_app
from support import make_settings

IMAGE = "pgvector/pgvector:pg16"


@pytest.fixture(scope="session")
def postgres_server() -> Generator[str]:
    """URL of the server's maintenance database."""
    container = PostgresContainer(IMAGE, driver=None).with_command(
        "postgres -c fsync=off -c synchronous_commit=off -c full_page_writes=off"
    )
    with container as running:
        yield running.get_connection_url()


def _create_database(server_url: str, template: str | None = None) -> str:
    name = f"t_{uuid.uuid4().hex}"
    with psycopg.connect(server_url, autocommit=True) as conn:
        source = f' TEMPLATE "{template}"' if template else ""
        # Names are generated above, so building the statement is safe.
        conn.execute(f'CREATE DATABASE "{name}"{source}'.encode())
    return server_url.rsplit("/", 1)[0] + f"/{name}"


@pytest.fixture
def empty_database(postgres_server: str) -> Callable[[], str]:
    return lambda: _create_database(postgres_server)


@pytest.fixture(scope="session")
def migrated_template(postgres_server: str) -> str:
    url = _create_database(postgres_server)
    migrate.up(url)
    return url.rsplit("/", 1)[1]


@pytest.fixture
def database_url(postgres_server: str, migrated_template: str) -> str:
    """A fresh, migrated database for one test."""
    return _create_database(postgres_server, migrated_template)


@pytest.fixture
def world(database_url: str) -> Generator[World]:
    storage = MemoryStorage()
    clock = FakeClock()
    container = build_container(
        make_settings(database_url=database_url),
        clock=clock,
        storage=storage,
        face_engine=FakeFaceEngine(),
    )
    yield World(create_app(container), container, storage, clock, database_url)
    container.close()
