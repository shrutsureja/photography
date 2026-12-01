# Data model

Ids are UUIDs. Times are `timestamptz`. Deleting an event removes everything under it.

| Table | Key columns |
|---|---|
| `users` | email (unique, lowercase), password_hash |
| `sessions` | token_hash, kind `user` or `guest`, user_id or guest_id, event_id, visitor_id, guest_name, consent_version, consented_at, unlocked_at, unlock_version, expires_at |
| `events` | owner_id, name, event_date, slug unique, status, browse_public (default on), unlock_code_hash, unlock_version, max_distance, theme, cover_photo_id (null; composite key to the event's own photo, cleared when the photo is deleted), delete_after, purged_at |
| `folders` | event_id, name unique per event, visibility `public` or `private` (default), position |
| `photos` | event_id, folder_id, filename, sha256, content_type, status, width, height, taken_at, bytes_original, bytes_preview, bytes_thumb, crc_original, crc_preview, face_count, face_model, timings jsonb, error, uploaded_at, ready_at. Unique (event_id, sha256) |
| `faces` | event_id, photo_id, model, embedding halfvec(512), bbox (fractions of width and height), det_score |
| `guests` | event_id, name, phone, consent_version, consented_at. Unique (event_id, phone) |
| `searches` | event_id, session_id, guest_id, status, match_count, best_distance, embed_ms, query_ms |
| `search_matches` | search_id, photo_id, distance, shown |
| `match_feedback` | search_id, photo_id (null for `missing_photos`), verdict |
| `downloads` | event_id, session_id, quality, fingerprint, photo_ids, status, bytes, built_bytes, parts jsonb, expires_at. One queued or building per session |
| `jobs` | kind `process_photo` or `build_zip`, photo_id or download_id, priority, status, attempts, run_after, lease_until, last_error. One queued or running job per photo or download |
| `analytics_events` | event_id, visitor_id, session_id, name, properties jsonb, created_at |
| `rate_limits` | key (a hash, never an email or phone), window_start, count |
| `schema_migrations` | version, checksum, applied_at |

## What the database enforces
- A photo's folder and a face's photo belong to the same event (composite foreign keys).
- A cover photo belongs to its event (composite foreign key).
- A folder with photos cannot be deleted; deleting an event cascades to everything.
- A session is either a photographer's or a guest's, never both.
- **No vector index** on `faces` ([decisions](../decisions.md)).

Consent and unlock live on the **session**. The guest row only remembers the latest consent, because anyone can
type another person's phone number.

`delete_after` records the agreed deletion date. Nothing writes or enforces it yet: set it with SQL and run
`photo event purge` on the day.

## Migrations
`apps/api/migrations/NNNN_name.sql`, applied by `photo migrate up`, one transaction each, under an advisory lock
that is scoped to the transaction. The runner refuses to continue when an applied file's checksum changed, its file
is missing, or a new file is numbered below an applied one.
