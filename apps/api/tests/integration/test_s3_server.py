"""The real adapter against a real S3-compatible server, over presigned URLs.

Needs the RustFS image, so it is excluded by default: `uv run pytest -m s3`.
"""

import uuid
from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import boto3
import httpx2
import pytest
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy

from photo_api.adapters.storage.s3_compatible import S3CompatibleStorage
from photo_api.container import build_container
from photo_api.core.ports import ObjectNotFoundError, StorageError
from photo_api.doctor import run_checks
from support import make_settings

pytestmark = pytest.mark.s3

IMAGE = "rustfs/rustfs:1.0.7-glibc"
BUCKET = "test-bucket"
MINUTE = timedelta(minutes=1)


def _adapter(endpoint: str, secret: str) -> S3CompatibleStorage:
    return S3CompatibleStorage(
        bucket=BUCKET,
        region="us-east-1",
        endpoint_url=endpoint,
        public_endpoint_url=None,
        access_key_id="test-access",
        secret_access_key=secret,
        force_path_style=True,
    )


@pytest.fixture(scope="module")
def endpoint() -> Generator[str]:
    container = (
        DockerContainer(IMAGE)
        .with_env("RUSTFS_ACCESS_KEY", "test-access")
        .with_env("RUSTFS_SECRET_KEY", "test-secret-key")
        .with_env("RUSTFS_CONSOLE_ENABLE", "false")
        .with_exposed_ports(9000)
        .waiting_for(HttpWaitStrategy(9000, "/health"))
    )
    with container as running:
        url = f"http://{running.get_container_host_ip()}:{running.get_exposed_port(9000)}"
        client = boto3.client(  # pyright: ignore[reportUnknownMemberType] only the S3 stubs are installed
            "s3",
            endpoint_url=url,
            region_name="us-east-1",
            aws_access_key_id="test-access",
            aws_secret_access_key="test-secret-key",
        )
        client.create_bucket(Bucket=BUCKET)
        yield url


@pytest.fixture(scope="module")
def storage(endpoint: str) -> S3CompatibleStorage:
    return _adapter(endpoint, "test-secret-key")


def test_put_head_get_list_delete(storage: S3CompatibleStorage) -> None:
    key = f"events/{uuid.uuid4()}/thumb"
    assert storage.head(key) is None
    with pytest.raises(ObjectNotFoundError):
        storage.get(key)

    storage.put(key, b"bytes", content_type="image/webp", cache_control="private, max-age=60")

    info = storage.head(key)
    assert info is not None
    assert (info.size, info.content_type) == (5, "image/webp")
    assert storage.get(key) == b"bytes"
    assert storage.list_keys("events/", limit=100) == [key]
    storage.delete(key)
    storage.delete(key)
    assert storage.head(key) is None


def test_presigned_upload_and_download(storage: S3CompatibleStorage) -> None:
    key = f"events/{uuid.uuid4()}/original"
    upload = storage.presign_put(key, content_type="image/jpeg", expires_in=MINUTE)

    refused = httpx2.put(upload.url, content=b"jpeg", headers={"Content-Type": "text/html"})
    accepted = httpx2.put(upload.url, content=b"jpeg", headers=upload.headers)

    assert refused.status_code == 403
    assert accepted.status_code == 200
    signed_at = datetime.now(UTC).replace(second=0, microsecond=0)
    url = storage.presign_get(
        key, expires_in=timedelta(hours=6), signed_at=signed_at, download_name="नमस्ते photo.jpg"
    )
    response = httpx2.get(url)
    assert response.status_code == 200
    assert response.content == b"jpeg"
    assert response.headers["content-disposition"].startswith("attachment;")
    assert httpx2.get(url.split("?")[0]).status_code == 403
    assert httpx2.get(url.replace("X-Amz-Expires=21600", "X-Amz-Expires=604800")).status_code == 403
    storage.delete(key)


def test_wrong_credentials_are_a_storage_error(endpoint: str) -> None:
    broken = _adapter(endpoint, "wrong-secret-key")

    with pytest.raises(StorageError):
        broken.list_keys("", limit=1)


def test_doctor_passes_its_bucket_checks(endpoint: str, database_url: str) -> None:
    settings = make_settings(
        database_url=database_url,
        storage_endpoint_url=endpoint,
        storage_bucket=BUCKET,
        storage_access_key_id="test-access",
        storage_secret_access_key="test-secret-key",
        storage_force_path_style=True,
    )
    container = build_container(settings)
    try:
        results = run_checks(container)
    finally:
        container.close()

    assert [(r.name, r.detail) for r in results if not r.ok] == []


def test_multipart_upload_stream_and_abort(storage: S3CompatibleStorage) -> None:
    key = f"events/{uuid.uuid4()}/downloads/file"
    piece = 5 * 1024 * 1024
    pieces = [b"a" * piece, b"b" * piece, b"tail"]

    upload_id = storage.create_multipart(key, content_type="application/zip")
    tags = [storage.upload_part(key, upload_id, n, data) for n, data in enumerate(pieces, start=1)]
    storage.complete_multipart(key, upload_id, tags)

    info = storage.head(key)
    assert info is not None
    assert (info.size, info.content_type) == (2 * piece + 4, "application/zip")
    assert b"".join(storage.stream(key, chunk_size=256 * 1024)) == b"".join(pieces)
    storage.abort_multipart(key, upload_id)

    abandoned = storage.create_multipart(key + "-2", content_type="application/zip")
    storage.upload_part(key + "-2", abandoned, 1, b"x" * piece)
    storage.abort_multipart(key + "-2", abandoned)
    storage.abort_multipart(key + "-2", abandoned)
    assert storage.head(key + "-2") is None
    with pytest.raises(ObjectNotFoundError):
        list(storage.stream(key + "-2", chunk_size=1024))
    storage.delete(key)
