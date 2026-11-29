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
| 7 | Gallery and download | Grid, full-screen viewer, download original | [gallery](../features/gallery-download.md) |
| 8 | Unlock private folders | Code for the couple, per event | [events](../features/events-sharing.md) |
| 9 | Statistics | Funnel, photos, faces, storage, processing time, searches, downloads | [analytics](../features/analytics.md) |

## Should have: build if the above is working a full day early
- Download all my matches as a ZIP of previews.
- "Photos of me are missing" feedback next to "this is not me".
- Cover photo for the event page and WhatsApp preview.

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
If time runs out, cut in this order: browser upload (the CLI covers us), QR, unlock code (keep private
folders hidden), statistics screens (keep recording; read with SQL). Never cut: consent, access checks,
event recording.

## Before the wedding
- [ ] Server, domain, HTTPS and bucket exist
- [ ] Rehearsal with 500+ real photos on the production server
- [ ] Selfie flow tested from WhatsApp on one Android phone and one iPhone
- [ ] Couple agrees in writing to face matching; deletion date agreed
- [ ] Face model licence question answered (see [decision 0004](../decisions/0004-face-model.md))
- [ ] Backup of originals exists somewhere other than our bucket
