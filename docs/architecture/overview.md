# Architecture overview

```mermaid
flowchart LR
  G[Guest phone] --> C[Caddy HTTPS]
  P[Photographer] --> C
  C --> W[Web: Next.js]
  C --> A[API: FastAPI]
  A --> D[(Postgres + pgvector)]
  K[Worker] --> D
  K --> S[(S3-compatible bucket)]
  A -. signs URLs .-> S
  P == presigned PUT ==> S
  G == presigned GET ==> S
```

- **API** holds no files and no state. It also runs the face model for selfies, two at a time by default.
- **Worker** is the same Python package with a different command. It claims jobs from Postgres.
- **Photos never pass through our server** except when the worker reads one to process it or to put it in a ZIP.
- **Same origin**: Caddy serves web on `/` and the API on `/api`, so cookies work without CORS.

## What can be swapped, and how
| Piece | Swap by |
|---|---|
| S3, R2, local server | Environment variables only ([storage](storage.md)) |
| Own Postgres, Supabase, Neon | `DATABASE_URL`, `DATABASE_POOLED` |
| Face model | New `FaceEngine` adapter, then re-index |
| Web host | Any Node host; Workers later ([deployment](deployment.md)) |

Feature to component map:

| Feature | Web | API | Worker | Tables |
|---|---|---|---|---|
| [Events and sharing](../features/events-sharing.md) | events | auth, events, guests | | users, sessions, events, folders, guests, rate_limits |
| [Upload](../features/upload-processing.md) | upload | photos | process_photo | photos, jobs |
| [Face search](../features/face-search.md) | search | search | | faces, searches, search_matches |
| [Gallery](../features/gallery-download.md) | gallery | gallery, downloads | build_zip | photos, match_feedback, downloads |
| [Analytics](../features/analytics.md) | analytics | analytics | | analytics_events |
