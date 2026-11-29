"""Nightly pg_dump to the bucket, and restore into a new database.

    backup.py schedule | once | list | restore <key|latest> --into <database>
"""

import argparse
import logging
import os
import re
import secrets
import subprocess
import tempfile
import time
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any  # boto3 ships no type information for its generated clients
from urllib.parse import unquote, urlsplit, urlunsplit

import boto3
from botocore.config import Config

PREFIX_DEFAULT = "backups/db/"
SUFFIX = ".dump"
STAMP_FORMAT = "%Y%m%dT%H%M%SZ"
HEALTH_MARK = Path("/tmp/backup-ok")
RETRY_SECONDS = 3600
ALWAYS_KEEP = 7
DATABASE_NAME = re.compile(r"[a-z_][a-z0-9_]{0,62}")

log = logging.getLogger("backup")


@dataclass(frozen=True)
class Settings:
    database_url: str
    bucket: str
    prefix: str
    keep_days: int
    hour_utc: int

    @classmethod
    def from_environment(cls) -> "Settings":
        return cls(
            database_url=os.environ["DATABASE_URL"],
            bucket=os.environ["STORAGE_BUCKET"],
            prefix=os.environ.get("BACKUP_PREFIX", PREFIX_DEFAULT),
            keep_days=int(os.environ.get("BACKUP_KEEP_DAYS", "14")),
            hour_utc=int(os.environ.get("BACKUP_HOUR_UTC", "21")),
        )


def storage_client() -> Any:  # Any: boto3 clients are generated at run time
    path_style = os.environ.get("STORAGE_FORCE_PATH_STYLE", "true").lower() == "true"
    return boto3.client(
        "s3",
        endpoint_url=os.environ.get("STORAGE_ENDPOINT_URL") or None,
        region_name=os.environ["STORAGE_REGION"],
        aws_access_key_id=os.environ["STORAGE_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["STORAGE_SECRET_ACCESS_KEY"],
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path" if path_style else "auto"},
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )


def new_key(prefix: str, now: datetime) -> str:
    return f"{prefix}{now.strftime(STAMP_FORMAT)}-{secrets.token_hex(8)}{SUFFIX}"


def taken_at(key: str, prefix: str) -> datetime | None:
    """The time in a key this script made, or None for anything else under the prefix."""
    name = key.removeprefix(prefix)
    if name == key or not name.endswith(SUFFIX):
        return None
    try:
        return datetime.strptime(name.split("-", 1)[0], STAMP_FORMAT).replace(tzinfo=UTC)
    except ValueError:
        return None


def expired(keys: Iterable[str], prefix: str, now: datetime, keep_days: int) -> list[str]:
    """Dumps older than the retention period, never including the newest few.

    A server rebuilt after a long outage first dumps an empty database; that must not
    remove the dumps it is about to be restored from.
    """
    dated = sorted((moment, key) for key in keys if (moment := taken_at(key, prefix)))
    limit = now - timedelta(days=keep_days)
    return [key for moment, key in dated[:-ALWAYS_KEEP] if moment < limit]


def seconds_until(hour_utc: int, now: datetime) -> float:
    target = now.replace(hour=hour_utc, minute=0, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


def with_database(url: str, name: str) -> str:
    return urlunsplit(urlsplit(url)._replace(path=f"/{name}"))


class PostgresError(RuntimeError):
    """A Postgres tool failed or could not be run. The message never contains the connection URL."""


def without_password(url: str) -> tuple[str, str | None]:
    """The URL with its password taken out, and the password."""
    unreadable = "DATABASE_URL cannot be read: percent-encode special characters in the password"
    try:
        parts = urlsplit(url)
    except ValueError:
        # `from None` here and below: the original message can quote the URL.
        raise PostgresError(unreadable) from None
    # An unencoded / ? or # ends the host part early and leaves the password elsewhere in the URL.
    if "@" in parts.path or "@" in parts.fragment or ("@" in url and "@" not in parts.netloc):
        raise PostgresError(unreadable)
    credentials, at, host = parts.netloc.rpartition("@")
    user, colon, secret = credentials.partition(":")
    password = unquote(secret) if colon else None
    options = []
    for option in parts.query.split("&"):
        name, _, value = option.partition("=")
        if name == "password":
            password = unquote(value)
        elif option:
            options.append(option)
    netloc = f"{user}@{host}" if at else host
    return urlunsplit(parts._replace(netloc=netloc, query="&".join(options))), password


def run_postgres(program: str, database_url: str, *arguments: str) -> None:
    """Runs a Postgres client tool with the password in neither its arguments nor any error."""
    url, password = without_password(database_url)
    environment = dict(os.environ)
    if password is not None:
        environment["PGPASSWORD"] = password
    try:
        subprocess.run([program, f"--dbname={url}", *arguments], env=environment, check=True)
    except subprocess.CalledProcessError as error:
        # The tool has already printed its own reason; the original exception quotes the whole command.
        raise PostgresError(f"{program} failed with exit status {error.returncode}") from None


def list_dumps(client: Any, settings: Settings) -> list[str]:  # Any: boto3 client
    pages = client.get_paginator("list_objects_v2").paginate(Bucket=settings.bucket, Prefix=settings.prefix)
    keys = (item["Key"] for page in pages for item in page.get("Contents", []))
    return sorted(key for key in keys if taken_at(key, settings.prefix))


def back_up(client: Any, settings: Settings) -> str:  # Any: boto3 client
    now = datetime.now(UTC)
    key = new_key(settings.prefix, now)
    with tempfile.TemporaryDirectory() as folder:
        dump = Path(folder) / "database.dump"
        run_postgres(
            "pg_dump", settings.database_url,
            "--format=custom", "--no-owner", "--no-privileges", f"--file={dump}",
        )
        size = dump.stat().st_size
        with dump.open("rb") as body:
            client.put_object(Bucket=settings.bucket, Key=key, Body=body)
    stored = client.head_object(Bucket=settings.bucket, Key=key)["ContentLength"]
    if stored != size:
        raise RuntimeError(f"{key}: uploaded {stored} bytes, expected {size}")
    log.info("saved %s (%d bytes)", key, size)
    for old in expired(list_dumps(client, settings), settings.prefix, now, settings.keep_days):
        client.delete_object(Bucket=settings.bucket, Key=old)
        log.info("removed expired %s", old)
    HEALTH_MARK.touch()
    return key


def restore(client: Any, settings: Settings, key: str, target: str) -> None:  # Any: boto3 client
    live = urlsplit(settings.database_url).path.lstrip("/")
    if not DATABASE_NAME.fullmatch(target) or target == live:
        raise SystemExit(f"'{target}' is not a usable name for a new database")
    if key == "latest":
        dumps = list_dumps(client, settings)
        if not dumps:
            raise SystemExit(f"there are no dumps under {settings.prefix}")
        key = dumps[-1]
    with tempfile.TemporaryDirectory() as folder:
        dump = Path(folder) / "database.dump"
        body = client.get_object(Bucket=settings.bucket, Key=key)["Body"]
        with dump.open("wb") as file:
            for chunk in body.iter_chunks(1024 * 1024):
                file.write(chunk)
        # Fails if the database exists, so nothing is ever overwritten.
        run_postgres(
            "psql", settings.database_url,
            "--set=ON_ERROR_STOP=1", "--quiet", f'--command=CREATE DATABASE "{target}"',
        )
        run_postgres(
            "pg_restore", with_database(settings.database_url, target),
            "--exit-on-error", "--single-transaction", "--no-owner", "--no-privileges", str(dump),
        )
    log.info("restored %s into database %s", key, target)


def run_forever(client: Any, settings: Settings) -> None:  # Any: boto3 client
    HEALTH_MARK.touch()
    while True:
        wait = seconds_until(settings.hour_utc, datetime.now(UTC))
        log.info("next backup in %.1f hours", wait / 3600)
        time.sleep(wait)
        while True:
            try:
                back_up(client, settings)
                break
            except Exception:
                # Keep the schedule alive; the health check reports a backup that stays broken.
                log.exception("backup failed, retrying in %d seconds", RETRY_SECONDS)
                time.sleep(RETRY_SECONDS)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    parser = argparse.ArgumentParser(description="Database backups in the bucket")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("schedule", "once", "list"):
        commands.add_parser(name)
    restoring = commands.add_parser("restore")
    restoring.add_argument("key")
    restoring.add_argument("--into", required=True)
    arguments = parser.parse_args()

    settings = Settings.from_environment()
    client = storage_client()
    if arguments.command == "schedule":
        run_forever(client, settings)
    elif arguments.command == "once":
        back_up(client, settings)
    elif arguments.command == "list":
        print("\n".join(list_dumps(client, settings)) or "no dumps yet")
    else:
        restore(client, settings, arguments.key, arguments.into)


if __name__ == "__main__":
    main()
