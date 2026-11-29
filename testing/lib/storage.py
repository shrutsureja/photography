"""A boto3 client for the local bucket, configured the way the API is told to configure its own."""

from typing import Any  # boto3 ships no type information for its generated clients

import boto3
from botocore.config import Config

from lib.env import require, require_local_url


def local_client() -> Any:  # Any: boto3 clients are generated at run time
    path_style = require("STORAGE_FORCE_PATH_STYLE").lower() == "true"
    return boto3.client(
        "s3",
        endpoint_url=require_local_url("STORAGE_ENDPOINT_URL", require("STORAGE_ENDPOINT_URL")),
        region_name=require("STORAGE_REGION"),
        aws_access_key_id=require("STORAGE_ACCESS_KEY_ID"),
        aws_secret_access_key=require("STORAGE_SECRET_ACCESS_KEY"),
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path" if path_style else "auto"},
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )
