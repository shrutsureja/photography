# Deployment

**Phase 1: one server running Docker Compose**: Caddy (HTTPS), web, API, worker, Postgres with pgvector and a
backup service. Photos in R2 or S3. Deploys are automatic when main changes; migrations run before the new
containers start. Postgres is dumped nightly to a separate prefix of the bucket. There is no staging.

## What is in `infra/`

| File | Purpose |
|---|---|
| `docker-compose.yml` | The production services |
| `compose.sh` | `docker compose` with `infra/.env` and the running image tag. Use it for everything on the server |
| `.env.example` | Every setting the server needs |
| `caddy/Caddyfile` | HTTPS; `/api` to the API, the rest to the web app |
| `deploy.sh` | Build, back up, migrate, start, health check, roll back |
| `backup/`, `restore.sh` | Dumps to the bucket and back |
| `tests/` | Run by `make check-infra` and `make check-stack` |

- Only Caddy publishes ports (80, 443). Postgres sits on an internal network with no route to the internet.
- Memory limits add up to about 4.1 GB: API and worker 900 MB each ([decisions](../decisions.md)), Postgres
  1.5 GB, web 512 MB, backup 256 MB, Caddy 128 MB. The worker gets a smaller CPU share so guests come first.
  Building images needs more memory for a few minutes, hence the swap in the checklist.
- Container logs rotate at 10 MB, five files. Caddy logs drop query strings, event slugs, headers and client
  addresses; the API runs without an access log; Postgres logs neither parameters nor failed statements.
- The face model downloads to the `models` volume on first use and survives deploys.

## How a deploy works

`.github/workflows/deploy.yml` runs on every push to main, and only while the repository variable
`DEPLOY_ENABLED` is `true`. It connects over SSH and runs `infra/deploy.sh <commit>`. It does not repeat the pull
request checks.

1. Refuse a commit that is not on main, or a server with edited tracked files; one deploy at a time.
2. Check out the commit, build images tagged with it, validate the Caddyfile.
3. Dump the database, then apply migrations. **A failure up to here leaves the running version serving.**
4. Start the new containers, reload Caddy, then check `/api/v1/ready` through Caddy, the web container's health
   and that the worker is not restarting.
5. If step 4 fails, start the previous version again and exit with an error.

- **Migrations are never undone.** Each must also work with the previous release: add first, remove in a later one.
- A deploy restarts containers, so expect a few seconds of errors. Uploads resume. Do not deploy during the event.
- To go back by hand: `./infra/deploy.sh <older commit on main>`.
- Container logs are not copied to GitHub. Read them on the server: `./infra/compose.sh logs api`.

## Owner checklist

Only the owner can do these: they need accounts, money or secrets. In order.

**1. Server** (see [Server](#server))
- [ ] Ubuntu 24.04 on x86, 4 vCPU, 8 GB, at least 80 GB disk, in India.
- [ ] Docker Engine with the Compose plugin, git, 4 GB of swap, automatic security updates.
- [ ] Firewall: TCP 22, 80, 443 and UDP 443 only. SSH by key, password login off.
- [ ] A `deploy` user in the `docker` group. That group is equivalent to root: use it for nothing else.

**2. Domain**
- [ ] An `A` record for the site's host name pointing at the server. Behind Cloudflare, set it to "DNS only".

**3. Bucket**
- [ ] A private bucket (R2 recommended, see [storage](storage.md)). No public access.
- [ ] An access key limited to that bucket with object read and write.
- [ ] This CORS policy on the bucket, with the real host name:

```json
[
  {
    "AllowedOrigins": ["https://photos.example.com"],
    "AllowedMethods": ["GET", "PUT", "HEAD"],
    "AllowedHeaders": ["content-type"],
    "ExposeHeaders": ["ETag"],
    "MaxAgeSeconds": 3600
  }
]
```

**4. Code and settings on the server**
- [ ] A read-only GitHub deploy key for the `deploy` user (the repository is private).
- [ ] Clone to `/srv/photo`, owned by `deploy`.
- [ ] `cp infra/.env.example infra/.env`, `chmod 600 infra/.env`, fill it in. Keep a copy in a password manager.

**5. First release, by hand**
- [ ] `./infra/deploy.sh`
- [ ] `./infra/compose.sh exec api photo user create --email <your email>` (asks for the password).
- [ ] `./infra/compose.sh exec api photo doctor` passes against the real bucket. This downloads the face model.
- [ ] Open the site over HTTPS, upload a few photos, search with a selfie on a phone.

**6. Automatic deploys** (GitHub, Settings, Secrets and variables, Actions)
- [ ] A new SSH key pair used only by Actions; its public half in the `deploy` user's `authorized_keys`.
- [ ] Secrets `DEPLOY_SSH_KEY` (private half), `DEPLOY_HOST`, `DEPLOY_USER`, and `DEPLOY_KNOWN_HOSTS`: the output of
  `ssh-keyscan -t ed25519 <host>`, after comparing its fingerprint with the one shown on the server.
- [ ] Variable `DEPLOY_PATH` only if the clone is not at `/srv/photo`.
- [ ] Last: variable `DEPLOY_ENABLED` = `true`.

**7. Before and after the event**
- [ ] The morning after the first night, `./infra/restore.sh list` shows a dump. Restore it once (below).
- [ ] Set `DEPLOY_ENABLED` to `false` for the event days.
- [ ] Originals are also kept somewhere other than the bucket.
- [ ] A free uptime monitor outside the server checks `https://<host>/api/v1/health` and `/api/v1/ready` and alerts
  your phones.
- [ ] Nobody is charged while the face model is `buffalo_l` ([decisions](../decisions.md)).
- [ ] On the agreed deletion date: `./infra/compose.sh exec api photo event purge <slug>`, **then delete the dumps**
  under `backups/db/` that are older than the purge. They hold phone numbers and face embeddings.

## Backups and restore

The backup service dumps the database every night at `BACKUP_HOUR_UTC` and every deploy dumps it before
migrating, to `backups/db/` in the bucket. Dumps older than `BACKUP_KEEP_DAYS` are removed, but the newest seven
always stay. `./infra/compose.sh ps` shows the service as unhealthy after 26 hours without a successful dump;
nothing sends an alert, so look. Dumps are not encrypted beyond what the bucket provides.

Restore into a new database, which never touches the live one:

```bash
./infra/restore.sh list
./infra/restore.sh latest photo_restore
```

After checking it, swap it in:

```bash
./infra/compose.sh stop api worker backup
./infra/compose.sh exec db psql -U photo -d postgres -c 'ALTER DATABASE photo RENAME TO photo_old' -c 'ALTER DATABASE photo_restore RENAME TO photo'
./infra/compose.sh up -d
```

On a rebuilt server, the first deploy dumps an empty database, so `latest` is that one. Pick the key by its time:
`./infra/restore.sh <key> photo_restore`.

With an external database (`DATABASE_URL` set), the dump tool is Postgres 16 and cannot dump a newer server, and
the swap above does not apply: use the provider's backups.

## Server
4 vCPU and 8 GB: DigitalOcean Bangalore at $48 a month. Face indexing is the only heavy load. If it is slow, run
an extra worker on an hourly EC2 c7i.xlarge ($0.1785 an hour) pointed at the same database and bucket.
x86 for now: the ARM wheels exist but we have not run them.

## Database: our own Postgres, Supabase possible
| | Own Postgres on the server | Supabase free |
|---|---|---|
| Space | Disk size | 500 MB total |
| Egress | None | 5 GB |
| Idle | Never pauses | Pauses after a week |
| Cost | Included | 0, then $25 |

Measured: a `halfvec(512)` face row with its primary key takes 1,196 bytes, so 500 MB holds about 411,000 faces
without other tables. One wedding (8,000-50,000 faces) fits easily. Supabase is a valid choice; its free pause makes it
a poor home for a link guests open weeks later. Connect through the **session** pooler (IPv4, port 5432). Through the
transaction pooler (6543) set `DATABASE_POOLED=true`; migrations must still use the session pooler.

## Cloudflare Workers
- **Cannot move:** face inference. Workers have 128 MB of memory; onnxruntime is not in Pyodide.
- **Could move:** web (OpenNext or vinext), and a thin API if inference becomes a remote call.
- **Cloudflare Containers** can run the Python image (standard-3: 2 vCPU, 8 GiB; 48 busy hours about $10.56).

We stay on one server for the wedding and keep the boundaries that make this possible later.
