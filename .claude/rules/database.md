---
paths:
  - 'apps/api/migrations/**'
  - 'apps/api/src/**/repositories/**'
---

# Database rules

- Migrations are numbered plain SQL: `0001_initial.sql`, `0002_...sql`. Each runs in one transaction.
- **Append-only.** Never edit a migration that is on main; add a new one. The guard hook blocks it.
- Only SQL that works on stock Postgres 16+ with pgvector, so it runs on our server, Supabase or Neon.
  No superuser statements except `CREATE EXTENSION IF NOT EXISTS vector`.
- Parameterised queries only. The database URL may point at a pooler: keep `prepare_threshold=None` when
  `DATABASE_POOLED=true`, and never rely on session state between transactions.
- `timestamptz` always, `text` over `varchar(n)`, `bigint` for byte counts, CHECK constraints for enums.
- Every foreign key gets an index and an explicit ON DELETE.

## Vector search: exact scan, filtered by event
- Embeddings are `halfvec(512)`, L2-normalised, compared with `<=>`.
- **No HNSW or IVFFlat index in phase 1.** Measured: with default `hnsw.ef_search` an HNSW query returned
  40 of 1,500 true matches. An exact scan of 30,000 faces returned all 1,500 in under 100 ms.
- Always filter by `event_id` and folder visibility in the same statement, and never put a LIMIT on faces:
  a bride is in thousands of photos. Page the photos instead.
- Adding an ANN index needs a decision record and a recall test against the exact scan.
