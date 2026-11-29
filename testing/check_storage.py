#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["boto3==1.44.13", "httpx==0.29.0"]
# ///
"""Prove the local bucket does what a browser needs: presigned PUT and GET, and the CORS preflight."""

import secrets

import httpx

from lib.env import require
from lib.storage import local_client

FOREIGN_ORIGIN = "http://evil.example.com"
CONTENT_TYPE = "image/jpeg"
URL_SECONDS = 60


def check(condition: bool, label: str) -> None:
    if not condition:
        raise SystemExit(f"FAIL {label}")
    print(f"ok   {label}")


def preflight(url: str, origin: str, method: str, headers: str | None) -> httpx.Response:
    request_headers = {"Origin": origin, "Access-Control-Request-Method": method}
    if headers:
        request_headers["Access-Control-Request-Headers"] = headers
    return httpx.options(url, headers=request_headers)


def main() -> None:
    client = local_client()
    bucket = require("STORAGE_BUCKET")
    origin = require("PUBLIC_BASE_URL")
    key = f"checks/{secrets.token_hex(16)}"
    body = secrets.token_bytes(64 * 1024)

    put_url = client.generate_presigned_url(
        "put_object",
        Params={"Bucket": bucket, "Key": key, "ContentType": CONTENT_TYPE},
        ExpiresIn=URL_SECONDS,
    )
    get_url = client.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": bucket,
            "Key": key,
            "ResponseContentDisposition": 'attachment; filename="check.jpg"',
        },
        ExpiresIn=URL_SECONDS,
    )

    try:
        allowed = preflight(put_url, origin, "PUT", "content-type")
        check(allowed.is_success, "preflight for PUT from the web origin succeeds")
        check(
            allowed.headers.get("access-control-allow-origin") == origin,
            "preflight allows exactly the web origin",
        )
        refused = preflight(put_url, FOREIGN_ORIGIN, "PUT", "content-type")
        check(
            refused.headers.get("access-control-allow-origin") not in {FOREIGN_ORIGIN, "*"},
            "preflight from another origin is not allowed",
        )

        put = httpx.put(put_url, content=body, headers={"Content-Type": CONTENT_TYPE, "Origin": origin})
        check(put.status_code == 200, f"presigned PUT returns 200 (got {put.status_code})")
        check(put.headers.get("access-control-allow-origin") == origin, "PUT response carries CORS headers")

        wrong_type = httpx.put(put_url, content=body, headers={"Content-Type": "text/html"})
        check(wrong_type.status_code == 403, "PUT with a different content type than signed is refused")

        head = client.head_object(Bucket=bucket, Key=key)
        check(head["ContentLength"] == len(body), "HEAD reports the uploaded size")

        got = httpx.get(get_url, headers={"Origin": origin})
        check(got.status_code == 200 and got.content == body, "presigned GET returns the same bytes")
        check(got.headers.get("access-control-allow-origin") == origin, "GET response carries CORS headers")
        check("check.jpg" in got.headers.get("content-disposition", ""), "GET sets the download file name")

        unsigned = httpx.get(get_url.split("?", 1)[0])
        check(unsigned.status_code == 403, "an unsigned GET is refused")
    finally:
        client.delete_object(Bucket=bucket, Key=key)


if __name__ == "__main__":
    main()
