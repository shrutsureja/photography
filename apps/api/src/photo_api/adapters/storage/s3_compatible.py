"""One adapter for AWS S3, Cloudflare R2, Backblaze B2 and the local server. Only settings differ.

Allowed calls: presigned PUT and GET, HEAD, GET, PUT, DELETE, ListObjectsV2. No ACLs, tagging, storage
classes, encryption options or POST policies, because not every provider has them.
"""

import re
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from urllib.parse import quote, urlsplit, urlunsplit

from boto3.session import Session
from botocore.auth import SIGV4_TIMESTAMP, S3SigV4QueryAuth
from botocore.awsrequest import AWSRequest
from botocore.config import Config
from botocore.credentials import ReadOnlyCredentials
from botocore.exceptions import BotoCoreError, ClientError

from photo_api.core.ports import ObjectInfo, ObjectNotFoundError, PresignedUpload, StorageError

if TYPE_CHECKING:
    # Type stubs are a development dependency: the production image does not have them.
    from mypy_boto3_s3.client import S3Client

_MISSING = frozenset({"404", "NoSuchKey", "NoSuchUpload", "NotFound"})


class _SignedAtAuth(S3SigV4QueryAuth):
    """botocore's query signer with the signing time supplied instead of read from the clock."""

    def __init__(
        self, credentials: ReadOnlyCredentials, region: str, expires: int, signed_at: datetime
    ) -> None:
        super().__init__(credentials, "s3", region, expires=expires)
        self._signed_at = signed_at

    def add_auth(self, request: AWSRequest) -> None:
        # Mirrors SigV4Auth.add_auth; a test compares this against botocore's own output.
        request.context["timestamp"] = self._signed_at.astimezone(UTC).strftime(SIGV4_TIMESTAMP)
        # Both private methods are missing from the type stubs.
        self._modify_request_before_signing(request)  # pyright: ignore
        canonical_request = self.canonical_request(request)
        string_to_sign = self.string_to_sign(request, canonical_request)
        signature = self.signature(string_to_sign, request)
        self._inject_signature_to_request(request, signature)  # pyright: ignore


def content_disposition(filename: str) -> str:
    fallback = re.sub(r"[^A-Za-z0-9._ -]", "_", filename).strip() or "photo"
    return f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{quote(filename, safe='')}"


@contextmanager
def _translated(operation: str) -> Generator[None]:
    try:
        yield
    except ClientError as error:
        code = error.response.get("Error", {}).get("Code", "unknown")
        if code in _MISSING:
            raise ObjectNotFoundError(operation) from error
        raise StorageError(f"{operation} failed: {code}") from error
    except BotoCoreError as error:
        raise StorageError(f"{operation} failed: {type(error).__name__}") from error


def _s3_client(session: Session, endpoint_url: str | None, config: Config) -> "S3Client":
    # Only the S3 stubs are installed, so pyright sees the other overloads of `client` as unknown.
    return session.client("s3", endpoint_url=endpoint_url, config=config)  # pyright: ignore


class S3CompatibleStorage:
    def __init__(
        self,
        *,
        bucket: str,
        region: str,
        endpoint_url: str | None,
        public_endpoint_url: str | None,
        access_key_id: str | None,
        secret_access_key: str | None,
        force_path_style: bool,
    ) -> None:
        self._bucket = bucket
        self._region = region
        # With no keys, boto3 uses its normal chain, such as an instance role.
        self._session = Session(
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            region_name=region,
        )
        config = Config(
            signature_version="s3v4",
            s3={"addressing_style": "path" if force_path_style else "virtual"},
            # R2 and the local server reject the newer default checksums.
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
            retries={"max_attempts": 3, "mode": "standard"},
            connect_timeout=5,
            read_timeout=60,
        )
        self._client = _s3_client(self._session, endpoint_url, config)
        public = public_endpoint_url or endpoint_url
        # Signs URLs for the host browsers use; it never makes a request.
        self._signer = self._client if public == endpoint_url else _s3_client(self._session, public, config)

    def presign_put(self, key: str, *, content_type: str, expires_in: timedelta) -> PresignedUpload:
        with _translated("presign_put"):
            url = self._signer.generate_presigned_url(
                "put_object",
                Params={"Bucket": self._bucket, "Key": key, "ContentType": content_type},
                ExpiresIn=int(expires_in.total_seconds()),
            )
        return PresignedUpload(url=url, headers={"Content-Type": content_type})

    def presign_get(
        self,
        key: str,
        *,
        expires_in: timedelta,
        signed_at: datetime | None = None,
        download_name: str | None = None,
    ) -> str:
        seconds = int(expires_in.total_seconds())
        with _translated("presign_get"):
            if download_name is None:
                url = self._signer.generate_presigned_url(
                    "get_object", Params={"Bucket": self._bucket, "Key": key}, ExpiresIn=seconds
                )
            else:
                url = self._signer.generate_presigned_url(
                    "get_object",
                    Params={
                        "Bucket": self._bucket,
                        "Key": key,
                        "ResponseContentDisposition": content_disposition(download_name),
                    },
                    ExpiresIn=seconds,
                )
        return url if signed_at is None else self._sign_at(url, seconds, signed_at)

    def _sign_at(self, url: str, expires: int, signed_at: datetime) -> str:
        credentials = self._session.get_credentials()
        if credentials is None:
            raise StorageError("presign_get failed: no credentials")
        parts = urlsplit(url)
        # Drop botocore's signature, keep everything else, and sign again for the given time.
        query = "&".join(p for p in parts.query.split("&") if p and not p.lower().startswith("x-amz-"))
        request = AWSRequest(method="GET", url=urlunsplit(parts._replace(query=query)))
        _SignedAtAuth(credentials.get_frozen_credentials(), self._region, expires, signed_at).add_auth(
            request
        )
        signed = request.url
        assert signed is not None
        return signed

    def head(self, key: str) -> ObjectInfo | None:
        try:
            with _translated("head"):
                response = self._client.head_object(Bucket=self._bucket, Key=key)
        except ObjectNotFoundError:
            return None
        return ObjectInfo(size=response["ContentLength"], content_type=response.get("ContentType"))

    def get(self, key: str) -> bytes:
        with _translated("get"):
            return self._client.get_object(Bucket=self._bucket, Key=key)["Body"].read()

    def put(self, key: str, data: bytes, *, content_type: str, cache_control: str | None = None) -> None:
        with _translated("put"):
            if cache_control is None:
                self._client.put_object(Bucket=self._bucket, Key=key, Body=data, ContentType=content_type)
            else:
                self._client.put_object(
                    Bucket=self._bucket,
                    Key=key,
                    Body=data,
                    ContentType=content_type,
                    CacheControl=cache_control,
                )

    def delete(self, key: str) -> None:
        try:
            with _translated("delete"):
                self._client.delete_object(Bucket=self._bucket, Key=key)
        except ObjectNotFoundError:
            return

    def list_keys(self, prefix: str, *, limit: int) -> list[str]:
        with _translated("list"):
            response = self._client.list_objects_v2(Bucket=self._bucket, Prefix=prefix, MaxKeys=limit)
        return [item["Key"] for item in response.get("Contents", []) if "Key" in item]

    def stream(self, key: str, *, chunk_size: int) -> Iterator[bytes]:
        with _translated("stream"):
            body = self._client.get_object(Bucket=self._bucket, Key=key)["Body"]
            try:
                yield from body.iter_chunks(chunk_size)
            finally:
                body.close()

    def create_multipart(self, key: str, *, content_type: str) -> str:
        with _translated("create_multipart"):
            response = self._client.create_multipart_upload(
                Bucket=self._bucket, Key=key, ContentType=content_type
            )
        return response["UploadId"]

    def upload_part(self, key: str, upload_id: str, number: int, data: bytes) -> str:
        with _translated("upload_part"):
            response = self._client.upload_part(
                Bucket=self._bucket, Key=key, UploadId=upload_id, PartNumber=number, Body=data
            )
        return response["ETag"]

    def complete_multipart(self, key: str, upload_id: str, tags: list[str]) -> None:
        with _translated("complete_multipart"):
            self._client.complete_multipart_upload(
                Bucket=self._bucket,
                Key=key,
                UploadId=upload_id,
                MultipartUpload={
                    "Parts": [{"ETag": tag, "PartNumber": n} for n, tag in enumerate(tags, start=1)]
                },
            )

    def abort_multipart(self, key: str, upload_id: str) -> None:
        try:
            with _translated("abort_multipart"):
                self._client.abort_multipart_upload(Bucket=self._bucket, Key=key, UploadId=upload_id)
        except ObjectNotFoundError:
            return
