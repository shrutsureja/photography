# Deployment

**Phase 1: one server running Docker Compose**: Caddy (HTTPS), web, API, worker, Postgres with pgvector.
Photos in R2 or S3. Deploys are automatic when main changes; migrations run before the new containers start.
Postgres is dumped nightly to a separate prefix of the bucket. There is no staging.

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
