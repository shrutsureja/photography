# API contract

The agreement between `apps/api` and `apps/web`. Change this file first. OpenAPI is generated from the code
(`photo openapi`) and must match. Base path `/api/v1`, JSON, snake_case, cookies for sessions.

## Conventions
- Errors: `{"error": {"code": "not_found", "message": "Readable text", "details": {}, "request_id": "..."}}` with a
  fitting status. Every response carries the same id in `X-Request-ID`.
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
| PATCH `/events/{id}` | any of name, event_date, status, browse_public, max_distance (0.2 to 0.8), theme | Event |
| POST `/events/{id}/unlock-code` | | `{code}` shown once; ends existing unlocks |
| PUT `/events/{id}/cover` | photo_id, or null to clear | Event |
| GET `/events/{id}/folders` | | Page of Folder, in creation order |
| POST `/events/{id}/folders` | name, visibility (default `private`) | 201 Folder |
| PATCH `/folders/{id}` | any of name, visibility | Folder |
| DELETE `/folders/{id}` | | 204; `409 folder_not_empty` while it has photos |
| POST `/folders/{id}/uploads` | files: `[{filename, bytes, sha256, content_type}]`, 1 to 100 | `[{photo_id, action, put_url, headers}]` in request order |
| POST `/uploads/complete` | photo_ids, 1 to 100 | `[{photo_id, status}]` in request order |
| GET `/events/{id}/photos` | `?folder_id=&status=` | Page of StudioPhoto, in upload order |
| POST `/events/{id}/photos/move` | photo_ids (1 to 100), folder_id, confirm_public (default false) | `{moved}` |
| DELETE `/photos/{id}` | | 204 |
| POST `/photos/{id}/retry` | | StudioPhoto; `409 not_failed` or `409 reupload_required` |
| GET `/events/{id}/progress` | | Progress |
| GET `/events/{id}/stats` | | Stats |
| GET `/ops/status` | | OpsStatus: the whole server, for any signed-in photographer |

### Moving photos
`POST /events/{id}/photos/move` puts the listed photos into `folder_id`, all or nothing. Duplicates in `photo_ids` count
once. A photo that is not in this event, or a folder that is not in this event, makes the whole request `404`; nothing
says which one was wrong. Photos already in the folder stay and are not counted in `moved`.

Making photos public needs a deliberate yes: when any photo that would change folder now sits in a private folder
and the target is public, the request is `409 confirmation_required` with `details.becoming_public` (the number of
photos) unless `confirm_public` is `true`. Moving into a private folder, or between two public ones, never asks.
A move takes effect on the next request everywhere: gallery, search results, downloads, ZIP builds and the cover.

### Cover photo
`PUT /events/{id}/cover` sets `photo_id` as the event's cover, or clears it with `null`. The photo must belong to this
event (else `404`) and be `ready` (else `409 photo_not_ready`). The studio Event reports the choice as
`cover_photo_id`, even while guests cannot see it. Guests get `cover_url` only while the photo is `ready` and in a
public folder, checked on every read of the public event: a cover whose folder turns private, or that is moved to a
private folder, shows nothing (`null`), and deleting the photo clears the choice.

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
| POST `/public/events/{slug}/downloads` | quality `phone` (default) or `original`; and `scope: "matches"` with `search_id`, or `photo_ids` (1 to 500) | ZipDownload |
| GET `/public/events/{slug}/downloads/{id}` | | ZipDownload |
| POST `/public/events/{slug}/searches/{id}/feedback` | photo_id, verdict `not_me`; or verdict `missing_photos` | 204 |
| DELETE `/public/events/{slug}/session/data` | | 204; erases this session's searches, matches and consent |
| POST `/public/events/{slug}/track` | name, properties | 204; allow-listed names only |

Every guest path answers `404` for an unknown or draft event. Paths other than the event itself, `enter` and
`track` answer `401` without a guest session for that event.

- Browsing is allowed when the event's `browse_public` is on or the session is unlocked.
- `consent_version` must equal the one in PublicEvent, otherwise `422 consent_outdated`.
- `phone` is 7 to 15 digits; spaces, hyphens and brackets are ignored. `name` is 1 to 100 characters.
- A search made before unlocking does not gain private photos; search again after unlocking.

### Selfie search under load
Only a few selfies are matched at once and a bounded number wait. Beyond that the answer is `503 busy` with a
`Retry-After` header (seconds); retry after it.

### ZIP downloads
`phone` zips the 2048 px JPEG previews, `original` the uploaded files. The ZIP is built in the background; poll the
GET. `status` is `queued`, `building`, `ready`, `failed` or `expired`.

- Only the session that asked can see a download; anyone else gets `404`.
- Asking again for the same photos and quality returns the same download while it is queued, building or ready.
- One build at a time per session: asking for something else meanwhile is `409 download_in_progress` with
  `details.id`.
- Every photo must be viewable by the session, otherwise `404`. If one stops being viewable (folder made private,
  code rotated, photo deleted, event unpublished) the download becomes `expired`.
- `422 nothing_to_download` for an empty set; `422 download_too_large` for more than 5 GB of originals.
- Parts are ZIP files of at most 500 MB, each complete on its own. A part's `url` is signed when you ask and
  works for 15 minutes, so GET again just before downloading. ZIPs are deleted 48 hours after they are ready.

### Track
| `name` | `properties` |
|---|---|
| `link_opened` | `{in_app: bool}` |
| `selfie_opened` | `{source: "camera" \| "file"}` |
| `photo_viewed` | `{scope: "own" \| "all"}` |

Anything else, including extra properties, is `422`.

## Shapes
- **User** `{id, email}`
- **Event** `{id, name, event_date, slug, share_url, status, browse_public, max_distance, theme, has_unlock_code,
  cover_photo_id, photo_count, created_at}`; `cover_photo_id` is a photo id or null; `status` is `draft` or `published`; `theme` is one of the preset ids in the API's
  `EVENT_THEMES` (default `classic`)
- **Folder** `{id, event_id, name, visibility, photo_count}`
- **Photo** `{id, width, height, thumb_url, preview_url, taken_at}`; `taken_at` may be null. The thumbnail is WebP
  (480 px), the preview JPEG (2048 px)
- **StudioPhoto** `{id, width, height, thumb_url, preview_url, taken_at, filename, folder_id, status, face_count,
  bytes_original, error}`. Until the photo is `ready`, `width`, `height`, the URLs, `taken_at` and `face_count`
  are null. `status` is `pending_upload`, `uploaded`, `processing`, `ready` or `failed`
- `photo_count` counts photos the server has accepted (not `pending_upload`)
- **Progress** `{counts: {pending_upload, uploaded, processing, ready, failed}, pending_jobs, oldest_pending_seconds}`
- **PublicEvent** `{name, event_date, cover_url, photo_count, browse_public, consent_version, theme}`. `photo_count`
  counts ready photos in public folders. `cover_url` is the signed preview URL (JPEG, 2048 px) of the event's cover photo while it is ready and in a public folder, otherwise null
- **GuestSession** `{guest_name, consented, unlocked, event_slug, last_search_id}`; `guest_name` is what this
  session typed and `last_search_id` is this session's own
- **Rejection codes** `no_face`, `multiple_faces`, `face_too_small`, `unreadable`, `consent_required`
- **ZipDownload** `{id, status, quality, queue_position, percent, photo_count, bytes, parts}`. `queue_position`
  counts from 1 and is null unless queued; `percent` is null unless building. `parts` is
  `[{part, bytes, photo_count, url}]`, empty unless ready; `part` counts from 1
- **OpsStatus** `{queues: [{kind, queued, running}], oldest_job_age_seconds, failures_last_hour, memory_bytes,
  disk_free_bytes, search_ms: Percentiles}`. `kind` is `process_photo` or `build_zip`; searches are the last
  hour's; `memory_bytes` is the API process's and may be null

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
           upload_to_searchable_seconds: Percentiles, downloads, download_bytes,
           zip_requests, zips_ready, zip_bytes}
```

## Operations
`GET /health` is liveness. `GET /ready` checks database and bucket, `503 not_ready` with `details.failed`.
Other codes any endpoint may use: `401 unauthorized`, `401 invalid_credentials`, `404 not_found`,
`409 conflict`, `413 payload_too_large`, `422 validation_error`, `429 rate_limited`, `500 internal_error`,
`503 busy`.
