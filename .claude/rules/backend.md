---
paths:
  - 'apps/api/**'
---

# Backend rules

Read `docs/architecture/backend.md` first.

## Layers
`router -> service -> repository`, with `adapters` at the edges.
- **router**: parse, authorise, call one service method, shape the response. No SQL, no business rules.
- **service**: business rules. Receives repositories and ports through its constructor. Never imports
  FastAPI, boto3, psycopg or insightface.
- **repository**: all SQL, returns typed models. No business rules.
- **adapters**: implementations of the `Storage` and `FaceEngine` protocols. Only these import vendor SDKs.
- Wiring happens in one place, `src/photo_api/container.py`.

## Python
- uv for everything (`uv add`, `uv run`); commit `uv.lock`. ruff formats and lints. Type-check strictly.
- Pydantic models for request and response, frozen dataclasses inside. Never return a raw dict from a router.
- Settings only through `settings.py` (pydantic-settings). No `os.getenv` anywhere else.
- FastAPI handlers are plain `def` unless everything they call is async. Never block the event loop;
  face inference takes a semaphore so two selfies cannot exhaust memory.
- Importing the API must not import insightface or onnxruntime. Load the engine lazily in its adapter.
- Timestamps are timezone-aware UTC. Ids exposed to clients are UUIDs, never serial integers.
- Errors: raise a domain error from `core/errors.py`; one handler maps it to the contract's error shape.

## Storage
- Go through the `Storage` protocol. Use only the S3 subset that AWS S3, Cloudflare R2 and the local
  server share: no ACLs, no storage classes, no SSE options, no POST policies. Presigned PUT and GET only.
- Files move browser <-> bucket directly. The API never proxies an original.

## Background work
- Jobs live in the Postgres `jobs` table, claimed with `FOR UPDATE SKIP LOCKED`. No Redis, no RabbitMQ.
- Every job is idempotent: running it twice leaves the same rows and objects.

## Tests
- Services: unit tests with in-memory fakes of the ports. Repositories: real Postgres with pgvector.
- Tests use the fake face engine. Real-model tests are marked `model` and excluded by default.
