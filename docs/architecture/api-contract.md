# API contract

The agreement between `apps/api` and `apps/web`. Change this file first. OpenAPI is generated from the code
(`photo openapi`) and must match. Base path `/api/v1`, JSON, snake_case, cookies for sessions.

## Conventions
- Errors: `{"error": {"code": "not_found", "message": "Readable text", "details": {}}}` with a fitting status.
- A thing the caller may not see is `404`, never `403`.
- Every request other than `GET`, `HEAD` and `OPTIONS` needs `X-Requested-With: photo` **and** an `Origin`
  equal to the origin of `PUBLIC_BASE_URL`, otherwise `403 csrf_failed`.
- Lists: `?cursor=&limit=` returns `{"items": [], "next_cursor": null}`. `limit` is 1 to 200, default 100.
  A cursor is opaque; a damaged one is `422 invalid_cursor`.
- Times are ISO 8601 with a UTC offset, dates are `YYYY-MM-DD`, ids are UUIDs.

## Studio (photographer session)
| Method and path | Body | Returns |
|---|---|---|
| POST `/auth/login` | email, password | User, sets cookie |
| POST `/auth/logout` | | 204 |
| GET `/auth/me` | | User |
| GET `/events` | | Page of Event, oldest first |
| POST `/events` | name, event_date | 201 Event, a draft |
| GET `/events/{id}` | | Event |
| PATCH `/events/{id}` | any of name, event_date, status, browse_public, max_distance (0.2 to 0.8) | Event |
| POST `/events/{id}/unlock-code` | | `{code}` shown once; ends existing unlocks |
| GET `/events/{id}/folders` | | Page of Folder, in creation order |
| POST `/events/{id}/folders` | name, visibility (default `private`) | 201 Folder |
| PATCH `/folders/{id}` | any of name, visibility | Folder |
| DELETE `/folders/{id}` | | 204; `409 folder_not_empty` while it has photos |
| POST `/folders/{id}/uploads` | files: `[{filename, bytes, sha256, content_type}]`, 1 to 100 | `[{photo_id, action, put_url, headers}]` in request order |
| POST `/uploads/complete` | photo_ids, 1 to 100 | `[{photo_id, status}]` in request order |
| GET `/events/{id}/photos` | `?folder_id=&status=` | Page of StudioPhoto, in upload order |
| DELETE `/photos/{id}` | | 204 |
| POST `/photos/{id}/retry` | | StudioPhoto; `409 not_failed` or `409 reupload_required` |
| GET `/events/{id}/progress` | | Progress |
| GET `/events/{id}/stats` | | Stats |

### Uploads
`action` is `upload` (new), `resume` (registered, original not accepted yet) or `duplicate` (same sha256
already in this event). `upload` and `resume` carry `put_url` and `headers`; send exactly those headers with
the PUT. A `duplicate` has `put_url: null` and `headers: {}`. `bytes` is 1 to 62914560 (60 MB),
`content_type` is `image/jpeg`, `image/png` or `image/webp`, `sha256` is 64 lowercase hex characters.

`complete` leaves a photo `pending_upload` when the bucket has no object yet, and marks it `failed` with error
`size_mismatch` when the size differs from the registration. Registering that file again returns `resume`.
Calling `complete` again is harmless. One unknown id makes the whole request `404`.

## Guest
| Method and path | Body | Returns |
|---|---|---|
| GET `/public/events/{slug}` | | PublicEvent, sets the visitor cookie |
| POST `/public/events/{slug}/enter` | name, phone, consent_version or null | GuestSession, sets cookie |
| GET `/public/events/{slug}/session` | | GuestSession or 401 |
| POST `/public/events/{slug}/consent` | consent_version | GuestSession |
| POST `/public/events/{slug}/unlock` | code | GuestSession; `422 invalid_code`, `429 rate_limited` |
| POST `/public/events/{slug}/searches` | multipart `selfie`, up to 10 MB | `{search_id, match_count}` or 422 with a rejection code |
| GET `/public/events/{slug}/searches/{id}/photos` | | Page of Photo with `distance`, closest first |
| GET `/public/events/{slug}/photos` | `?folder_id=` | Page of Photo, oldest first; `404` when browsing is not allowed |
| POST `/public/events/{slug}/photos/{id}/download` | | `{url, filename, expires_at}` |
| POST `/public/events/{slug}/searches/{id}/feedback` | photo_id, verdict `not_me`; or verdict `missing_photos` | 204 |
| DELETE `/public/events/{slug}/session/data` | | 204; erases this session's searches, matches and consent |
| POST `/public/events/{slug}/track` | name, properties | 204; allow-listed names only |

Every guest path answers `404` for an unknown or draft event. Paths other than the event itself, `enter` and
`track` answer `401` without a guest session for that event.

- Browsing is allowed when the event's `browse_public` is on or the session is unlocked.
- `consent_version` must equal the one in PublicEvent, otherwise `422 consent_outdated`.
- `phone` is 7 to 15 digits; spaces, hyphens and brackets are ignored. `name` is 1 to 100 characters.
- A search made before unlocking does not gain private photos; search again after unlocking.

### Track
| `name` | `properties` |
|---|---|
| `link_opened` | `{in_app: bool}` |
| `selfie_opened` | `{source: "camera" \| "file"}` |
| `photo_viewed` | `{scope: "own" \| "all"}` |

Anything else, including extra properties, is `422`.

## Shapes
- **User** `{id, email}`
- **Event** `{id, name, event_date, slug, share_url, status, browse_public, max_distance, has_unlock_code, photo_count, created_at}`;
  `status` is `draft` or `published`
- **Folder** `{id, event_id, name, visibility, photo_count}`
- **Photo** `{id, width, height, thumb_url, preview_url, taken_at}`; `taken_at` may be null
- **StudioPhoto** `{id, width, height, thumb_url, preview_url, taken_at, filename, folder_id, status, face_count,
  bytes_original, error}`. Until the photo is `ready`, `width`, `height`, the URLs, `taken_at` and `face_count`
  are null. `status` is `pending_upload`, `uploaded`, `processing`, `ready` or `failed`
- `photo_count` counts photos the server has accepted (not `pending_upload`)
- **Progress** `{counts: {pending_upload, uploaded, processing, ready, failed}, pending_jobs, oldest_pending_seconds}`
- **PublicEvent** `{name, event_date, cover_url, photo_count, browse_public, consent_version}`. `photo_count`
  counts ready photos in public folders. `cover_url` is null until cover selection exists
- **GuestSession** `{guest_name, consented, unlocked, event_slug, last_search_id}`; `guest_name` is what this
  session typed and `last_search_id` is this session's own
- **Rejection codes** `no_face`, `multiple_faces`, `face_too_small`, `unreadable`, `consent_required`

### Stats
A **Ratio** is `{numerator, denominator}`; the client divides, and shows both. A **Percentiles** is
`{p50, p95}`, both null when there is no data.

```
funnel:   {opened, entered, consented, searched, matched, downloaded}      distinct visitors
matching: {searches, zero_match: Ratio, rejected: Ratio,
           rejections: {no_face, multiple_faces, face_too_small, unreadable, consent_required},
           not_me: Ratio, missing_photos_reports,
           search_ms: Percentiles, embed_ms: Percentiles, query_ms: Percentiles}
library:  {photos: [{status, visibility, count}], faces, faces_per_photo: Ratio}
cost:     {bytes_original, bytes_preview, bytes_thumb, bytes_per_photo: Ratio,
           faces_table_bytes_per_row: Ratio, cpu_seconds_per_photo: Ratio,
           upload_to_searchable_seconds: Percentiles, downloads, download_bytes}
```

## Operations
`GET /health` is liveness. `GET /ready` checks database and bucket, `503 not_ready` with `details.failed`.
Other codes any endpoint may use: `401 unauthorized`, `401 invalid_credentials`, `404 not_found`,
`409 conflict`, `413 payload_too_large`, `422 validation_error`, `429 rate_limited`, `500 internal_error`.
