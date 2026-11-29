# Local testing

Needs Docker, [uv](https://docs.astral.sh/uv/), Node 22 with pnpm, make, and a C++ compiler
(`build-essential` on Ubuntu), because installing the API compiles InsightFace.

## Run it

```bash
make setup     # install dependencies
make up        # Postgres and object storage, bucket and CORS
make migrate
make api       # terminal 1
make worker    # terminal 2
make web       # terminal 3, http://localhost:3000
make seed      # sample data; needs api and worker
```

`make help` lists every target. Run commands through make: it loads the local environment.

## What runs

| Service | Address | Local login |
|---|---|---|
| Postgres 16 with pgvector | `localhost:5433`, database `photo` | `photo` / `photo` |
| RustFS (S3-compatible) | `localhost:9100`, bucket `photos` | in `testing/local.env` |

Everything local lives in `testing/`. Both services listen on this machine only and the credentials are dummies.
`testing/with-env.sh` loads `testing/local.env`. `FACE_ENGINE`, `FACE_MODEL`, `FACE_CONCURRENCY` and `LOG_LEVEL`
can be set from the shell; connection settings cannot, so an exported `DATABASE_URL` from another project is
never migrated or seeded by accident.

MinIO is not used: the project was archived in April 2026 and its Docker Hub images are gone. RustFS is
S3-compatible, so the same adapter works; run `photo doctor` against the real bucket too, because a local server
may accept things R2 rejects.

## Seed, smoke, reset

| Command | What it does |
|---|---|
| `make seed` | Photographer, a published event, a public and a private folder, 60 generated images (varied sizes, all EXIF orientations, JPEG, PNG, WebP), nine visitors with searches, downloads and feedback. Running it again reuses the event and rotates the unlock code |
| `make smoke` | Walks login, upload, processing, guest entry, search, download and statistics over HTTP, checking the access rules. Makes a new event each run |
| `make reset` | Deletes the local database and bucket, starts them empty and migrates |
| `make down` | Stops the services and keeps the data |
| `make logs` | Follows the service logs |

Seed and smoke refuse to run against anything but this machine. Their images contain no people: each "person" is
one background colour, which is what the fake face engine matches on. They need no model download.

## Checks

| Command | Covers | Needs |
|---|---|---|
| `make check` | API lint, format, types, tests; web lint, typecheck, tests, build; docs check. A missing app is skipped with a message | Docker (API tests start their own Postgres) |
| `make check-infra` | Shell scripts, both compose files, Caddyfile and its log redaction, the deploy script with each failure, helper tests | Docker |
| `make check-stack` | Presigned PUT and GET and CORS against the bucket; backup, restore and database swap with the production files | `make up` |

CI runs the same targets on pull requests, only for the parts that changed. The docs check always runs.
`make api-types` writes the OpenAPI schema from the code and regenerates the web types.

## Real photos and real matching

Put your own photos in `testing/photos/` (git-ignored, never commit them), start the API and worker with the real
engine, then ingest:

```bash
make api FACE_ENGINE=insightface
```

```bash
make worker FACE_ENGINE=insightface
```

```bash
make ingest EVENT=<slug> FOLDER=<name> DIR=testing/photos
```

The first run downloads the model; read [decision 0004](../decisions/0004-face-model.md) about its licence.
Faces indexed by the fake engine do not match real ones, so `make reset` first.

## Limits
- A phone cannot use the local site: the camera needs HTTPS and the services listen on this machine only.
- Ports 3000, 8000, 5433 and 9100 must be free.
