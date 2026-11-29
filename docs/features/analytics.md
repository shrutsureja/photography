# Analytics

Server-side facts are recorded by the service that causes them, in the same transaction. The browser reports
only what the server cannot see, through one endpoint with an allow-list of names.

| Event | Source | Properties |
|---|---|---|
| `link_opened` | browser | in-app browser or not |
| `guest_entered`, `consent_given` | server | returning |
| `selfie_opened` | browser | camera or file |
| `selfie_rejected` | server | reason |
| `search_completed` | server | matches, best distance, embed ms, query ms |
| `photo_viewed` | browser | own or all |
| `download_requested` | server | bytes, own or all |
| `zip_requested`, `zip_ready` | server | bytes, photos, quality |
| `match_rejected` | server | distance |
| `unlock_succeeded`, `unlock_failed` | server | |

A random visitor id in a first-party cookie joins the steps. No IP address, no user agent string, no phone
number, no third-party script.

`feedback` of kind `missing_photos` is counted from `match_feedback`. Purging an event keeps these rows.

## Statistics screen
- **Funnel**: opened, entered, consented, searched, matched, downloaded, as distinct visitors. "Searched" means a
  selfie was sent: completed or rejected, except for missing consent. "Downloaded" includes a ZIP that became ready.
- **Matching**: searches, zero-match rate, rejections by reason, "not me" rate, p50 and p95 time.
- **Library**: photos by state and folder visibility, faces, faces per photo.
- **Cost inputs**: bytes by variant, bytes per photo, faces table bytes per row (all events), CPU seconds per
  photo, upload-to-searchable time, download requests and bytes.

Every rate shows its numerator and denominator. With a few hundred guests, percentages alone mislead.

## Code
API: `features/analytics`. Web: `features/analytics`. Shapes: [API contract](../architecture/api-contract.md).
