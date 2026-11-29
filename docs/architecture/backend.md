# Backend architecture

```
apps/api/
  pyproject.toml  uv.lock  Dockerfile  .env.example
  migrations/            0001_initial.sql ...
  src/photo_api/
    main.py              FastAPI app factory
    container.py         the only place that wires adapters to services
    settings.py          all environment variables
    cli.py               `photo`: migrate, user, event, ingest, reindex, doctor
    core/                domain errors, ids, clock, ports (Storage, FaceEngine)
    db/                  pool, transaction helper, migration runner
    adapters/storage/    s3_compatible.py, memory.py (tests)
    adapters/face/       insightface.py, fake.py (tests and seed)
    http/                error handler, session cookies, rate limit, dependencies
    features/<name>/     router.py  service.py  repository.py  models.py
    worker/              claim loop, process_photo handler
  tests/                 unit/  integration/  model/
```

Features: `auth`, `events`, `photos`, `guests`, `search`, `gallery`, `analytics`.
A feature may call another feature's service, never its repository.

**Tooling:** uv for dependencies and Python, ruff for lint and format, a strict type checker, pytest.
**CLI** (`uv run photo ...`): `migrate up|status`, `user create`, `event list|purge`, `ingest`, `reindex`, `doctor`
(checks database, bucket read/write, presigned PUT/GET, and model load).

**Where code can run.** The API without its face adapter is plain Python. Face inference needs native
ONNX code and about 1 GB of memory, so it stays on a server or container; it sits behind a port so it can become
a remote call later.

Rate limits live in Postgres, so limits survive restarts and need no extra service.
