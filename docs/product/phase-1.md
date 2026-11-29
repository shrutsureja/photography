# Phase 1 scope

**Goal:** run one real wedding (about 1 December 2026) end to end and learn from it.
Anything that does not help the event or the learning is out.

## Must have: the event cannot run without it
| # | Feature | Done when | Doc |
|---|---|---|---|
| 1 | Photographer login | Account made by CLI; email and password; cookie session | [events](../features/events-sharing.md) |
| 2 | Event with public and private folders | Create, rename, toggle visibility, publish, copy link, show QR | [events](../features/events-sharing.md) |
| 3 | Upload | Browser multi-file with retry and resume, and a CLI for bulk folders | [upload](../features/upload-processing.md) |
| 4 | Processing | Thumb, preview, dimensions, faces; progress visible; failures retryable | [upload](../features/upload-processing.md) |
| 5 | Guest entry | Name, phone, consent; no OTP, no password | [events](../features/events-sharing.md) |
| 6 | Selfie search | Camera or file; all matches, including for someone in 2,000 photos | [face search](../features/face-search.md) |
| 7 | Gallery and download | Grid, full-screen viewer, download one, download all my photos as ZIP (background job) | [gallery](../features/gallery-download.md) |
| 8 | Unlock private folders | Code for the couple, per event | [events](../features/events-sharing.md) |
| 9 | Statistics | Funnel, photos, faces, storage, processing time, searches, downloads | [analytics](../features/analytics.md) |
| 10 | Event themes | Pick one of 5 presets per event in the studio with a preview; the whole guest side follows | [design system](../architecture/design-system.md) |
| 11 | Status and logs | After deploy: see "Running it during the wedding" | |

## Running it during the wedding (after the app works)
One server, so this must be tiny: **under 250 MB of memory in total**, with limits set per container.
- **Is it up?** A free uptime monitor outside our server checks `/health` and `/ready` and alerts our phones. A monitor on
  the same server cannot report that the server died.
- **Logs in a browser**, not `docker compose logs`: JSON logs, searchable, kept 7 days with a size cap, behind a login.
- **One small status page** in the studio: queue depth, oldest job, failures, memory, disk, search p95.
- **Fixable from a phone by an AI agent**: read-only commands (`make prod-status`, `prod-logs`, `prod-errors`) with the
  same request id in the API, worker and error responses. A fix goes out by merging a PR; `make prod-rollback` undoes it.
- Logs never contain selfies, phone numbers, tokens or presigned URLs.

## Should have: build if the above is working a full day early
- "Photos of me are missing" feedback next to "this is not me".
- Cover photo for the event page and WhatsApp preview.

## Noted for later (from manual testing, 2026-11-30)
Not started. Build only when the owner asks.

| # | Improvement | Today | Needed |
|---|---|---|---|
| 1 | Clicking a photo in the studio opens a full-screen gallery (next, previous, zoom, details, delete, move) | Opens the image file in a new tab | Web only; reuse the guest viewer component |
| 2 | Folders by ceremony (Haldi, Mehendi, Wedding, Reception), and one password for the private ones | Studio can create many folders, and one code unlocks every private folder of the event. **Guests cannot see or filter by folder** | API: folder list for guests, only the folders the session may see. Web: folder tabs. Decide the order of folders |
| 3 | Move photos between folders, one or many at once | Not possible; delete and upload again | API: move in bulk. Moving private to public needs a confirm, and moving to private must take effect at once in search, gallery and ZIPs |
| 4 | Unique people: the same person in two photos counts as one | "Faces" counts every face found, so a person in 100 photos counts 100 times | Group faces by similarity per event after processing, store a person id, show "People" beside "Faces". Needs the threshold settled first. Show it as approximate |
| 5 | Folder name as a small chip on each photo in the guest's "My photos" | Guests never see folder names | API: folder name on each guest photo, only for folders that session may see. Design options first: chip on the photo, or photos grouped under folder headings with filter chips on top. "Chrome stays off photos" is a design rule, so a chip on the photo is an exception to agree |
| 6 | Photos look small on a phone | Two or three photos to a row at 360-400 px | Design options first: larger rows, one photo to a row, or a size switch. Check that group shots are readable. Thumbnails are 480 px, so a full-width photo would look soft on most phones: it needs a third size (about 1080 px), which costs storage and reprocessing |

Items 5 and 6 go to the designer first: options on the canvas, owner picks, then the prototype and design system, then the app.
Design 2 and 5 together, because folder tabs, headings and chips answer the same question.

With 4 in place, the studio could show a photographer each person with their photos. That is face recognition of people who
never consented, so it needs its own decision.

## Out
Super admin, roles and teams, self-signup, payments, watermarks, approval workflow, video, RAW and HEIC,
OTP, WhatsApp or email sending, native app, comments, favourites, guest uploads, multiple languages.

OTP is out on purpose: it adds friction at the exact step we want to measure, sending SMS in India needs
DLT registration, and a verified phone still does not prove the selfie is of its owner.

## What we want to learn
| Question | Number that answers it |
|---|---|
| Do guests use it? | Link opens -> entered -> selfie -> at least one match -> at least one download |
| Headline | Guests who downloaded at least one photo / estimated guests |
| Is matching good? | Zero-match rate, "not me" rate, distance distribution, recall on 10-20 guests we check by hand |
| Is it fast enough? | Search p50 and p95, upload-to-searchable time |
| What does it cost? | Bytes stored per photo (original, preview, thumb), faces per photo, bytes per face row, CPU seconds per photo, bytes downloaded |

Downloads alone cannot measure recall: a guest does not know which photos they were not shown.
So we hand-check 10-20 consenting guests after the event.

## Cut line
If time runs out, cut in this order: browser upload (the CLI covers us), ZIP download, QR, unlock code (keep private
folders hidden), statistics screens (keep recording; read with SQL). Never cut: consent, access checks,
event recording.

## Before the wedding
- [ ] Server, domain, HTTPS and bucket exist
- [ ] Rehearsal with 500+ real photos on the production server
- [ ] Selfie flow tested from WhatsApp on one Android phone and one iPhone
- [ ] Couple agrees in writing to face matching; deletion date agreed
- [ ] Backup of originals exists somewhere other than our bucket
