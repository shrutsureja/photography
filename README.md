# Event photos by selfie

A photographer uploads a wedding, shares one link, and each guest finds their own photos with a selfie.

Start with [CLAUDE.md](CLAUDE.md), the map of the repository, and [docs/](docs/README.md). What is still open:
[pending list](docs/pending.md).

## Setup

**Install once**

| Tool | Why | Check |
|---|---|---|
| Docker with Compose | Postgres and object storage | `docker compose version` |
| [uv](https://docs.astral.sh/uv/) | Python 3.12 and packages; it installs Python itself | `uv --version` |
| Node 22.12 or newer with corepack | Web app | `node --version`, then `corepack enable` |
| make, gcc and g++ | Installing the API compiles InsightFace | Ubuntu: `sudo apt install make build-essential` |

Linux is what we run. Free ports needed: 3000, 8000, 5433, 9100. About 4 GB of free memory.

**Run it**

```bash
git clone git@github.com:shrutsureja/photography.git
cd photography
make setup      # installs API and web packages
make up         # starts Postgres and storage, creates the bucket
make migrate    # creates the tables
```

Then one terminal each:

```bash
make api
make worker
make zip-worker
make web
```

Last, with those running:

```bash
make seed       # sample event, 60 generated photos, guests; prints the guest link and unlock code
```

Studio: <http://localhost:3000/studio>. The seed login is in `testing/local.env`. No `.env` file is needed for local work.

**Check that it works:** `make smoke` walks the whole product. `make check` runs lint, types, tests and build; run it
before a PR.

## With the real face model

The default engine is a fake: it needs no download and cannot recognise real people. For real matching:

1. Start the API and the photo worker with the model. The first start downloads about 280 MB to `~/.insightface`.

   ```bash
   FACE_ENGINE=insightface make api
   FACE_ENGINE=insightface make worker
   ```

2. In the studio create an event and a folder, then upload in the browser, or in bulk:

   ```bash
   make ingest EVENT=<slug from the share link> FOLDER="<folder name>" DIR=/path/to/photos
   ```

Photos processed with the fake engine never match real selfies. Start with `make reset`, which **deletes all local
data**, when switching. Allow about 900 MB for the photo worker and 1.2 GB for the API. Photos of real people never go
in git; `testing/photos/` is ignored.

## Your own studio account

```bash
./testing/with-env.sh uv --directory apps/api run photo user create --email you@example.com
```

## Stop, reset, problems

| Want | Do |
|---|---|
| Stop | Ctrl-C in each terminal, then `make down`. Data is kept |
| Start over | `make reset`. Deletes local data |
| `port is already allocated` | Something else uses that port: `docker ps`, `ss -ltnp` |
| Photos stay "Waiting" | `make worker` is not running |
| ZIP stays queued | `make zip-worker` is not running |
| `make setup` fails compiling insightface | Install `build-essential` |
| Anything about the database, bucket or model | `make doctor` |

**On a phone:** the camera and upload need HTTPS, so `http://<laptop ip>:3000` is not enough. A ready-made command for this
is on the [pending list](docs/pending.md). **Server:** follow the checklist in
[deployment](docs/architecture/deployment.md). **Load and failure rehearsals:**
[local testing](docs/workflow/local-testing.md).

## Read before touching faces

Faces are biometric data: read [face search](docs/features/face-search.md) first. The face model is licensed for
non-commercial use only: see [decisions](docs/decisions.md).
