# Object storage

One adapter, `s3_compatible.py` (boto3), serves AWS S3, Cloudflare R2, Backblaze B2 and the local server.
**Switching provider is a change of environment variables plus a copy of the bucket** (for example with rclone).
No code changes, because the database stores keys, never URLs.

| | AWS S3 Mumbai | Cloudflare R2 | Local (RustFS) |
|---|---|---|---|
| `STORAGE_ENDPOINT_URL` | empty | `https://<account>.r2.cloudflarestorage.com` | `http://localhost:9100` |
| `STORAGE_REGION` | `ap-south-1` | `auto` | `us-east-1` |
| `STORAGE_FORCE_PATH_STYLE` | false | true | true |

## How the adapter signs URLs
- **Upload**: presigned PUT valid 2 hours; only `Content-Type` is signed, so the bucket's CORS rule needs to
  allow that header.
- **Thumbnails and previews**: valid 6 hours and signed as of the start of the current hour, so the same photo gets
  the same URL for an hour and the browser caches it. botocore cannot sign for a chosen time, so the adapter
  re-signs botocore's URL; tests compare the result with botocore's and with a real S3 server.
- **Downloads**: valid 5 minutes with a `Content-Disposition` file name.

`STORAGE_PUBLIC_ENDPOINT_URL` is the host written into signed URLs; the server itself talks to
`STORAGE_ENDPOINT_URL`. With no access keys set, boto3 uses its usual chain (for example an instance role).

ZIP downloads live under `events/{event}/downloads/` and the worker deletes them after 48 hours. Add a bucket
lifecycle rule that aborts unfinished multipart uploads after a day, for the rare one no worker recorded.

Run `photo doctor` against the real bucket after any change. `uv run pytest -m s3` covers the local server.

## Allowed subset
Presigned PUT and GET, HEAD, GET, PUT, DELETE, ListObjectsV2, multipart upload (create, equal-sized parts, complete,
abort). No POST policies (R2 has none), ACLs or tagging
(R2 has neither), storage classes or SSE options. A presigned PUT cannot cap the size, so `complete` HEADs the object.
Set `request_checksum_calculation` and `response_checksum_validation` to `when_required`. R2 presigned URLs do not
work on custom domains. Presigned URLs go to the bucket host, so the bucket needs CORS for `PUT` and `GET` from
`PUBLIC_BASE_URL`.

## Cost per month (USD before tax, checked 2026-11-29)
| | per GB | Egress | 50 GB + 100 GB out | 200 GB + 100 GB out | 200 GB + 1 TB out |
|---|---|---|---|---|---|
| S3 Mumbai | 0.025 | 100 GB free, then 0.1093 | 1.25 | 5.00 | 103.37 |
| R2 | 0.015, first 10 GB free | free | 0.60 | 2.85 | 2.85 |
| B2 | 0.00695, first 10 GB free | free to 3x stored, then 0.01 | 0.28 | 1.32 | 5.32 |

Request charges are extra and small (about $0.19 on S3 for 30k PUT and 100k GET).
Storage is nearly free everywhere; **downloads are the cost**. 300 guests taking 40 originals of 15 MB is 180 GB.

**Recommendation: R2.** S3 also works on day one. B2 latency from India is unverified. Sources:
[research](../product/research-2026-11.md).
