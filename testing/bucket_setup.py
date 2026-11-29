#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["boto3==1.44.13"]
# ///
"""Create the local bucket and set the CORS rule browsers need. Safe to run again."""

from botocore.exceptions import ClientError

from lib.env import require
from lib.storage import local_client

MISSING_BUCKET_CODES = frozenset({"404", "NoSuchBucket"})


def main() -> None:
    client = local_client()
    bucket = require("STORAGE_BUCKET")
    origin = require("PUBLIC_BASE_URL")

    try:
        client.head_bucket(Bucket=bucket)
        print(f"bucket {bucket}: exists")
    except ClientError as error:
        if error.response["Error"]["Code"] not in MISSING_BUCKET_CODES:
            raise
        client.create_bucket(Bucket=bucket)
        print(f"bucket {bucket}: created")

    # Same shape as the production rule in docs/architecture/deployment.md, so a header the
    # production bucket would refuse is refused here too.
    client.put_bucket_cors(
        Bucket=bucket,
        CORSConfiguration={
            "CORSRules": [
                {
                    "AllowedOrigins": [origin],
                    "AllowedMethods": ["GET", "PUT", "HEAD"],
                    "AllowedHeaders": ["content-type"],
                    "ExposeHeaders": ["ETag"],
                    "MaxAgeSeconds": 3600,
                }
            ]
        },
    )
    print(f"bucket {bucket}: CORS set for {origin}")


if __name__ == "__main__":
    main()
