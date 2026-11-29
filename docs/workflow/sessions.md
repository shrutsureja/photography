# Sessions and ownership

The boss session briefs, reviews and reports. Sub-sessions build. Two sessions running at the same time
must not own the same path.

| Stream | Owns | Needs |
|---|---|---|
| design-system | `apps/web/**` scaffold, tokens, `components/ui`, `docs/architecture/design-system.md` | nothing |
| backend | `apps/api/**`, removal of the root spike files, backend and feature docs | nothing |
| local-env | `testing/**`, `infra/**`, `Makefile`, `.github/**`, local-testing and deployment docs | env names below |
| web-guest | `apps/web/src/app/e`, matching `features/` | design-system, backend |
| web-studio | `apps/web/src/app/studio`, matching `features/` | design-system, backend |

`docs/README.md`, `CLAUDE.md` and `.claude/` belong to the boss session. Need a change there? Say so in the PR.

## Environment names (fixed, so streams can work in parallel)
`DATABASE_URL`, `DATABASE_POOLED`, `STORAGE_ENDPOINT_URL` (empty for AWS), `STORAGE_PUBLIC_ENDPOINT_URL` (host that
browsers use; defaults to the former), `STORAGE_REGION`, `STORAGE_BUCKET`, `STORAGE_ACCESS_KEY_ID`,
`STORAGE_SECRET_ACCESS_KEY`, `STORAGE_FORCE_PATH_STYLE`, `FACE_ENGINE` (`insightface` or `fake`), `FACE_MODEL`,
`FACE_CONCURRENCY`, `PUBLIC_BASE_URL`, `COOKIE_SECURE`, `LOG_LEVEL`.

Local ports: web 3000, API 8000, Postgres 5433, object storage 9100.

## A good brief
Task, paths owned, contract sections, out of scope, how it is verified, and what the PR must contain.
