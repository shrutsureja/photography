"""Reading the local environment that testing/with-env.sh sets."""

import os
import sys
from urllib.parse import urlsplit

LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def require(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        sys.exit(f"{name} is not set. Run this through make, or testing/with-env.sh.")
    return value


def require_local_url(name: str, value: str) -> str:
    """These scripts create accounts, upload files and rewrite bucket rules: local targets only."""
    if urlsplit(value).hostname not in LOCAL_HOSTS:
        sys.exit(f"{name} must point at this machine; refusing to run against anything else.")
    return value
