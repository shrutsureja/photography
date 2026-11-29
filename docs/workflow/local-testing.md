# Local testing

Needs Docker, [uv](https://docs.astral.sh/uv/), Node 22 with pnpm, make and `build-essential` (installing the API
compiles InsightFace).

```bash
make setup
make up        # Postgres on 5433, RustFS on 9100 (MinIO is archived), bucket and CORS
make migrate
make api       # then, each in its own terminal: make worker, make zip-worker, make web
make seed      # sample event, photos and guests
```

- `make smoke` walks the whole product over HTTP, ZIP downloads included, and checks the access rules; it needs the
  API, the photo worker and the ZIP worker.
  Seed and smoke use generated images and the fake face engine, and only run against this machine.
- `make reset` wipes local data. `make down` keeps it. `make help` lists the rest.
- `make check` before a PR. CI runs its API and web checks. After touching `infra/` also run
  `make check-infra`, and with the stack up `make check-stack` (storage, backup and restore): CI does not.
- Real matching: photos in `testing/photos/` (never committed), `make reset`, start the API and photo worker with
  `FACE_ENGINE=insightface`, then `make ingest EVENT=<slug> FOLDER=<name> DIR=testing/photos`.
- Rehearsal: `make rehearse-up` runs the production API, workers and database with their memory limits on four
  CPUs (Linux; ports 8020, 5453, 9120, beside the dev stack), then `make rehearse SCRIPT=load` (200 guests) or
  `selfie_burst` (needs `FACE_ENGINE=insightface make rehearse-up` and the model already in `~/.insightface`).
  `make rehearse-down` removes it all. Latest numbers: [decisions](../decisions.md#rehearsal).
- Local credentials are dummies in `testing/local.env`.
