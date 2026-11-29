# Backend architecture

```
apps/api/
  pyproject.toml  uv.lock  Dockerfile  .env.example
  migrations/            0001_initial.sql ...
  src/photo_api/
    main.py              FastAPI app factory: `create_app`
    container.py         the only place that wires adapters to services
    settings.py          all environment variables
    cli.py doctor.py     the `photo` command
    openapi.py           schema export for the web app's types
    logs.py              logging that never prints personal data
    core/                domain errors, ids, clock, ports, imaging, pagination, rate limit, object keys
    db/                  pool and transaction helper, migration runner, shared SQL access rule
    adapters/storage/    s3_compatible.py, memory.py (tests)
    adapters/face/       insightface.py, providers.py, fake.py (tests and seed)
    http/                error shape, middleware, cookies, selfie reader, dependencies
    features/<name>/     router.py  service.py  repository.py  models.py  schemas.py
    worker/              job queue, claim loop, process_photo, build_zip
  tests/                 unit/  integration/  model/
```

Features: `auth`, `events`, `photos`, `guests`, `search`, `gallery`, `downloads`, `analytics`, `ops`.
A feature may call another feature's service, never its repository. `models.py` holds frozen dataclasses,
`schemas.py` the Pydantic request and response shapes.

**Tooling:** uv for dependencies and Python 3.12, ruff for lint and format, pyright (strict), pytest.

## Running it
Day to day, use the root `Makefile` (`make migrate`, `make api`, `make worker`, `make check`); the commands below
are what it wraps.

| Command (in `apps/api`) | Does |
|---|---|
| `uv run uvicorn photo_api.main:create_app --factory --no-access-log` | API. The flag matters: paths carry the share token |
| `uv run photo worker [--kinds process_photo build_zip]` | Processes photos and builds ZIPs until SIGINT or SIGTERM. One photo at a time, `ZIP_CONCURRENCY` (3) ZIPs at once |
| `uv run photo migrate up` / `status` | SQL migrations |
| `uv run photo user create --email <e>` | Password is prompted, or read from stdin with `--password-stdin` |
| `uv run photo event list` / `purge <slug>` | Events; purge asks for the slug unless `--yes` |
| `uv run photo ingest --event <slug> --folder <name> <dir>` | Bulk upload into an existing folder |
| `uv run photo reindex [--event <slug>]` | Detect faces again, for example after changing the model |
| `uv run photo doctor` | Database, bucket read and write, presigned PUT and GET, model load |
| `uv run photo openapi [--out file]` | OpenAPI JSON; needs no database or environment |

`uv sync` compiles insightface, so a C++ compiler is needed. The model downloads to `~/.insightface` of the
process user on first load; run `photo doctor` once on a new server so no guest waits for it.

## Rules the code relies on
- **Transactions.** Services open them through the `Transactor` port; every repository call inside joins the same
  connection. Rate limit counters are written outside them, so a failed attempt is not rolled back.
- **Lock order** is event, photo (or download), job. A job's `attempts` is its fencing token: only the latest claim
  records. A ZIP build renews its lease after every 8 MB piece.
- **ZIP builds** stream from the bucket back into it, about 20 MB of memory each. Only a `build_zip` worker deletes
  expired ZIPs, so one must be running.
- **Logs** are one JSON object per line on stdout, with `request_id`, `job_id`, `event_id`, route, status and
  `duration_ms` where they apply. They name the route template, never the path. Errors are logged as type and call
  stack without the message, which can quote row values. Uvicorn's access log is disabled in code too.
- **Selfies** are parsed from the raw body in memory (`http/selfie.py`). FastAPI's file parameters would spool
  large uploads to disk. Face work runs on its own thread limit (`FACE_CONCURRENCY`, default 2), so a queue of
  selfies does not stall other requests; with 20 already waiting the next gets `503 busy` and `Retry-After`.
- **Face model**: the API loads it in the background at start, the worker before its first job. Only the
  detector and recogniser files load, with onnxruntime's CPU memory arena off. `FACE_MODEL=buffalo_m` uses the
  same recogniser as `buffalo_l`, so switching needs no re-index.
- **Body limits**: 1 MB, and just over 10 MB for the selfie route.

## Tests
`uv run pytest` needs Docker: it starts a throwaway `pgvector/pgvector:pg16` container and ignores any
`DATABASE_URL` in the shell. It uses the fake face engine and in-memory storage.
`uv run pytest -m s3` checks the real adapter against a RustFS container.
`uv run pytest -m model` runs the real InsightFace model and downloads it on first use.

**Where code can run.** The API without its face adapter is plain Python. Face inference needs native
ONNX code and about 650 MB of memory steady, 720 MB while loading and 650-700 MB with two selfies at once
([measurements](../decisions.md)), so it stays on a server or container; it sits behind a port so it can become
a remote call later.

Rate limits live in Postgres, so limits survive restarts and need no extra service.
