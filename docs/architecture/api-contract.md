# API contract

The agreement between `apps/api` and `apps/web`. Change this file first. OpenAPI is generated from the code
and must match. Base path `/api/v1`, JSON, snake_case, cookies for sessions.

Errors: `{"error": {"code": "not_found", "message": "Readable text", "details": {}}}` with a fitting status.
A thing the caller may not see is `404`, never `403`. State-changing requests require
`X-Requested-With: photo` and a matching Origin.
Lists: `?cursor=&limit=` returns `{"items": [], "next_cursor": null}`.

## Studio (photographer session)
| Method and path | Body | Returns |
|---|---|---|
| POST `/auth/login` | email, password | User |
| POST `/auth/logout` | | 204 |
| GET `/auth/me` | | User |
| GET, POST `/events` | name, event_date | Event |
| GET, PATCH `/events/{id}` | name, event_date, status, browse_public, max_distance | Event |
| POST `/events/{id}/unlock-code` | | `{code}` shown once; ends existing unlocks |
| GET, POST `/events/{id}/folders` | name, visibility | Folder |
| PATCH, DELETE `/folders/{id}` | name, visibility | Folder; delete only when empty |
| POST `/folders/{id}/uploads` | files: `[{filename, bytes, sha256, content_type}]`, max 100 | `[{photo_id, action, put_url, headers}]`, action `upload`, `resume` or `duplicate` |
| POST `/uploads/complete` | photo_ids, max 100 | `[{photo_id, status}]` |
| GET `/events/{id}/photos` | `?folder_id=&status=` | Page of StudioPhoto |
| DELETE `/photos/{id}` | | 204 |
| POST `/photos/{id}/retry` | | StudioPhoto |
| GET `/events/{id}/progress` | | counts by status, pending jobs, oldest pending age |
| GET `/events/{id}/stats` | | Stats: `funnel`, `matching`, `library`, `cost` |

## Guest
| Method and path | Body | Returns |
|---|---|---|
| GET `/public/events/{slug}` | | `{name, event_date, cover_url, photo_count, browse_public, consent_version}` |
| POST `/public/events/{slug}/enter` | name, phone, consent_version or null | GuestSession, sets cookie |
| GET `/public/events/{slug}/session` | | GuestSession or 401 |
| POST `/public/events/{slug}/consent` | consent_version | GuestSession |
| POST `/public/events/{slug}/unlock` | code | GuestSession |
| POST `/public/events/{slug}/searches` | multipart `selfie` | `{search_id, match_count}` or 422 with a rejection code |
| GET `/public/events/{slug}/searches/{id}/photos` | | Page of Photo with `distance` |
| GET `/public/events/{slug}/photos` | `?folder_id=` | Page of Photo, when browsing is allowed |
| POST `/public/events/{slug}/photos/{id}/download` | | `{url, filename, expires_at}` |
| POST `/public/events/{slug}/searches/{id}/feedback` | photo_id, verdict `not_me`; or verdict `missing_photos` | 204 |
| DELETE `/public/events/{slug}/session/data` | | 204; erases this session's searches, matches and consent |
| POST `/public/events/{slug}/track` | name, properties | 204; allow-listed names only |

## Shapes
- **User** `{id, email}`
- **Event** `{id, name, event_date, slug, share_url, status, browse_public, max_distance, has_unlock_code, photo_count, created_at}`
- **Folder** `{id, event_id, name, visibility, photo_count}`
- **Photo** `{id, width, height, thumb_url, preview_url, taken_at}`
- **StudioPhoto** Photo plus `{filename, folder_id, status, face_count, bytes_original, error}`
- **GuestSession** `{guest_name, consented, unlocked, event_slug, last_search_id}`; `last_search_id` is this session's own
- **Rejection codes** `no_face`, `multiple_faces`, `face_too_small`, `unreadable`, `consent_required`

## Operations
`GET /health` is liveness. `GET /ready` checks database and bucket.
