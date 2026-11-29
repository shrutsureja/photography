# Data model

Ids are UUIDs. Times are `timestamptz`. Deleting an event removes everything under it.

| Table | Key columns |
|---|---|
| `users` | email unique, password_hash |
| `sessions` | token_hash, kind `user` or `guest`, user_id or guest_id, visitor_id, event_id, unlocked_at, unlock_version, expires_at |
| `events` | owner_id, name, event_date, slug unique, status, browse_public, unlock_code_hash, unlock_version, max_distance, delete_after |
| `folders` | event_id, name, visibility `public` or `private`, position |
| `photos` | event_id, folder_id, filename, sha256, status, width, height, taken_at, bytes_original, bytes_preview, bytes_thumb, timings jsonb, error. Unique (event_id, sha256) |
| `faces` | event_id, photo_id, model, embedding halfvec(512), bbox, det_score |
| `guests` | event_id, name, phone, consent_version, consented_at. Unique (event_id, phone) |
| `searches` | event_id, session_id, guest_id, status, match_count, best_distance, embed_ms, query_ms |
| `search_matches` | search_id, photo_id, distance, shown |
| `match_feedback` | search_id, photo_id, verdict |
| `jobs` | kind, payload, status, attempts, run_after, lease_until, last_error. Unique active (kind, photo) |
| `analytics_events` | event_id, visitor_id, session_id, name, properties jsonb, created_at |
| `rate_limits` | key, window_start, count |
| `schema_migrations` | version, checksum, applied_at |

Migrations: `apps/api/migrations/NNNN_name.sql`, applied by `photo migrate up` under an advisory lock, one
transaction each. The runner refuses to continue when an applied file's checksum changed.
