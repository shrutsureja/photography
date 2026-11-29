"""`photo`: operator commands. `photo --help` lists them."""

import argparse
import getpass
import logging
import signal
import sys
import threading
from collections.abc import Callable, Sequence
from pathlib import Path
from types import FrameType

from pydantic import ValidationError

from photo_api.container import Container, build_container
from photo_api.core.errors import DomainError, InvalidInputError
from photo_api.core.jobs import JobKind
from photo_api.db import migrate
from photo_api.doctor import run_checks
from photo_api.logs import configure_logging
from photo_api.openapi import openapi_json
from photo_api.settings import Settings, load_settings

_log = logging.getLogger(__name__)

Command = Callable[[argparse.Namespace], int]


def _settings() -> Settings:
    settings = load_settings()
    configure_logging(settings.log_level)
    return settings


def _with_settings(run: Callable[[argparse.Namespace, Settings], int]) -> Command:
    return lambda args: run(args, _settings())


def _with_container(run: Callable[[argparse.Namespace, Container], int]) -> Command:
    def command(args: argparse.Namespace) -> int:
        container = build_container(_settings())
        try:
            return run(args, container)
        finally:
            container.close()

    return command


def _migrate_up(_: argparse.Namespace, settings: Settings) -> int:
    applied = migrate.up(settings.database_url.get_secret_value())
    for name in applied:
        print(f"applied {name}")
    if not applied:
        print("nothing to apply")
    return 0


def _migrate_status(_: argparse.Namespace, settings: Settings) -> int:
    for state in migrate.status(settings.database_url.get_secret_value()):
        when = state.applied_at.isoformat(timespec="seconds") if state.applied_at else "pending"
        print(f"{state.name}  {when}")
    return 0


def _read_password(from_stdin: bool) -> str:
    """A password is typed at a prompt or piped in. It is never an argument, so it stays out of history."""
    if from_stdin or not sys.stdin.isatty():
        return sys.stdin.readline().rstrip("\r\n")
    password = getpass.getpass("Password: ")
    if getpass.getpass("Repeat password: ") != password:
        raise InvalidInputError("The two passwords differ.")
    return password


def _user_create(args: argparse.Namespace, container: Container) -> int:
    user = container.auth.create_user(args.email, _read_password(args.password_stdin))
    print(f"created {user.email}")
    return 0


def _event_list(_: argparse.Namespace, container: Container) -> int:
    events = container.event_admin.list_all()
    if not events:
        print("no events")
    for event in events:
        print(
            f"{event.event_date}  {event.status:9}  {event.slug}  {event.owner_email}  {event.name}\n"
            f"    {event.photo_count} photos, {event.face_count} faces, "
            f"delete after {event.delete_after or 'not set'}"
        )
    return 0


def _event_purge(args: argparse.Namespace, container: Container) -> int:
    if not args.yes:
        print("This permanently deletes the event's faces, matches and guests and unpublishes it.")
        if input("Type the slug to continue: ").strip() != args.slug:
            print("nothing deleted")
            return 1
    result = container.event_admin.purge(args.slug)
    print(f"deleted {result.faces} faces, {result.matches} matches and {result.guests} guests")
    return 0


def _doctor(_: argparse.Namespace, container: Container) -> int:
    results = run_checks(container)
    for result in results:
        print(f"{'ok  ' if result.ok else 'FAIL'}  {result.name}: {result.detail}")
    return 0 if all(result.ok for result in results) else 1


def _ingest(args: argparse.Namespace, container: Container) -> int:
    directory: Path = args.directory
    if not directory.is_dir():
        raise InvalidInputError(f"{directory} is not a directory.")
    folder = container.events.folder_by_name(args.event, args.folder)
    summary = container.ingest.run(directory, folder, print)
    print(
        f"done: {summary.found} found, {summary.uploaded} uploaded, {summary.duplicates} already there, "
        f"{summary.skipped} skipped, {summary.failed} failed. The worker processes them now."
    )
    return 1 if summary.failed else 0


def _reindex(args: argparse.Namespace, container: Container) -> int:
    if args.event:
        # Fails clearly on a mistyped slug instead of queueing nothing.
        container.event_admin.require(args.event)
    print(f"queued {container.photos.reindex(args.event)} photos")
    return 0


def _worker(args: argparse.Namespace, container: Container) -> int:
    kinds = [JobKind(kind) for kind in args.kinds]
    stop = threading.Event()

    def request_stop(_signal: int, _frame: FrameType | None) -> None:
        stop.set()

    for received in (signal.SIGINT, signal.SIGTERM):
        signal.signal(received, request_stop)
    if JobKind.PROCESS_PHOTO in kinds:
        # Load now so a missing model stops the worker at start instead of failing every photo.
        container.face_engine.load()
        _log.info("face model %s loaded", container.face_engine.model_name)
    _log.info("worker ready for %s", " and ".join(kinds))
    container.worker.run_forever(stop, kinds)
    _log.info("worker stopped")
    return 0


def _openapi(args: argparse.Namespace) -> int:
    schema = openapi_json()
    out: Path | None = args.out
    if out is None:
        sys.stdout.write(schema)
    else:
        out.write_text(schema, encoding="utf-8")
        print(f"wrote {out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="photo", description="Operate the event photo service.")
    commands = parser.add_subparsers(required=True)

    migrations = commands.add_parser("migrate", help="database migrations").add_subparsers(required=True)
    migrations.add_parser("up", help="apply pending migrations").set_defaults(run=_with_settings(_migrate_up))
    migrations.add_parser("status", help="show applied and pending").set_defaults(
        run=_with_settings(_migrate_status)
    )

    users = commands.add_parser("user", help="photographer accounts").add_subparsers(required=True)
    create = users.add_parser("create", help="create an account; the password is prompted or read from stdin")
    create.add_argument("--email", required=True)
    create.add_argument("--password-stdin", action="store_true", help="read the password from standard input")
    create.set_defaults(run=_with_container(_user_create))

    events = commands.add_parser("event", help="events").add_subparsers(required=True)
    events.add_parser("list", help="list every event").set_defaults(run=_with_container(_event_list))
    purge = events.add_parser("purge", help="delete an event's faces, matches and guests")
    purge.add_argument("slug")
    purge.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    purge.set_defaults(run=_with_container(_event_purge))

    ingest = commands.add_parser("ingest", help="upload a directory of photos into an event folder")
    ingest.add_argument("--event", required=True, help="the event's slug")
    ingest.add_argument("--folder", required=True, help="an existing folder's name")
    ingest.add_argument("directory", type=Path)
    ingest.set_defaults(run=_with_container(_ingest))

    reindex = commands.add_parser("reindex", help="detect faces again, for one event or all")
    reindex.add_argument("--event", help="the event's slug; all events when left out")
    reindex.set_defaults(run=_with_container(_reindex))

    worker = commands.add_parser("worker", help="process photos and build ZIPs until stopped")
    every_kind = [kind.value for kind in JobKind]
    worker.add_argument(
        "--kinds",
        nargs="+",
        choices=every_kind,
        default=every_kind,
        help="the jobs this worker takes; all of them when left out",
    )
    worker.set_defaults(run=_with_container(_worker))

    doctor = commands.add_parser("doctor", help="check database, bucket, presigned URLs and face model")
    doctor.set_defaults(run=_with_container(_doctor))

    schema = commands.add_parser("openapi", help="write the OpenAPI schema as JSON")
    schema.add_argument("--out", type=Path, help="file to write; standard output when left out")
    schema.set_defaults(run=_openapi)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    run: Command = args.run
    try:
        return run(args)
    except (DomainError, migrate.MigrationError, ValidationError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
