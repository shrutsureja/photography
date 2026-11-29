# Sessions and ownership

The boss session briefs and reports. Sub-sessions build. Two sessions running at the same time
must not own the same path.

| Stream | Owns |
|---|---|
| web-guest | `apps/web/src/app/e`, guest `features/`, `styles/`, `components/`, `lib/api/client.ts`, design system doc, `package.json` |
| web-studio | `apps/web/src/app/studio`, `features/studio-*`, `components/studio/` |
| backend | `apps/api`, `testing/`, backend and feature docs |
| ops (later) | `infra/`, `.github/`, observability |

`apps/web/src/lib/api/` types are generated. If the API changes, the backend stream regenerates them.

`docs/README.md`, `CLAUDE.md` and `.claude/` belong to the boss session. Need a change there? Say so in the PR.

## Environment names (fixed, so streams can work in parallel)
`DATABASE_URL`, `DATABASE_POOLED`, `STORAGE_ENDPOINT_URL` (empty for AWS), `STORAGE_PUBLIC_ENDPOINT_URL` (host that
browsers use; defaults to the former), `STORAGE_REGION`, `STORAGE_BUCKET`, `STORAGE_ACCESS_KEY_ID`,
`STORAGE_SECRET_ACCESS_KEY`, `STORAGE_FORCE_PATH_STYLE`, `FACE_ENGINE` (`insightface` or `fake`), `FACE_MODEL`,
`FACE_CONCURRENCY`, `PUBLIC_BASE_URL`, `COOKIE_SECURE`, `LOG_LEVEL`.

Local ports: web 3000, API 8000, Postgres 5433, object storage 9100.

## A good brief
Task, paths owned, contract sections, out of scope, how it is verified, and what the PR must contain.
