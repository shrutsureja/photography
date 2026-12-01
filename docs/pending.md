# Pending list

Updated 2026-11-30. One list for everything open. Build an item only when the owner asks, unless it is marked **blocker**.

## Before the wedding: owner
- [ ] **Blocker.** Server, domain and R2 bucket ([checklist](architecture/deployment.md#owner-checklist)).
- [ ] **Blocker.** Couple's written consent to face matching, and a deletion date.
- [ ] 20-30 full-size camera JPEGs, to measure upload time, storage per photo and ZIP size.
- [ ] Answer: in the test searches with no match, was that person in the photos?
- [ ] Pick the photo sizes (item 6) before the wedding upload, or everything is processed twice.
- [ ] Leave `DEPLOY_ENABLED` on during the event, against the checklist, so an agent can fix things; rehearse one fix and
  one rollback from a phone first.
- [ ] A backup of the originals outside our bucket.

## In progress
- [ ] Backend follow-up branch `claude/rehearsal-followup-f96b54`: fast errors when the database or bucket is down, Ctrl-C in
  bulk ingest, cached gallery links, failure tests, matching numbers on 200 real photos. Not merged.

## Bugs
- [ ] **B1. Photo count grows while scrolling** for unlocked guests ("4 of 100", then 200). `photo_count` covers public
  photos only, so the viewer falls back to the number loaded. Fix: the guest photo pages return an exact `total`, counted
  with the same access rule as the photos. Also fixes "My photos" on reopening an older search.

## Features from manual testing
| # | Improvement | Today | Needed |
|---|---|---|---|
| 1 | Studio: clicking a photo opens a full-screen gallery | Opens the image file in a new tab | Web only; reuse the guest viewer |
| 2 | Guests browse by ceremony folder (Haldi, Mehendi, Wedding) | Studio makes many folders and one code unlocks all private ones. **Guests cannot see folders** | Folder list for guests, only those the session may see; tabs; folder order |
| 3 | Move photos between folders, one or many | Delete and upload again | API done (`POST /events/{id}/photos/move`); web still to do. Confirm before private becomes public; making private takes effect at once in search, gallery and ZIPs |
| 4 | Unique people | "Faces" counts every face found | Group similar faces per event and show "People", as approximate. Settle the threshold first. Showing photographers each person needs its own decision: those guests never consented |
| 5 | Folder chip on "My photos" | Guests never get folder names | **Design first**, with 2: chip on the photo (an exception to "nothing covers photos") or folder headings with filter chips |
| 6 | Larger photos on phones | Two or three to a row | **Design first**: larger rows, one per row, or a switch. Thumbs are 480 px, so full width needs a third size (about 1080 px) |
| 7 | Cover photo on the landing page and WhatsApp preview | Coloured blocks, no image | Choose a cover in the studio. API done (`PUT /events/{id}/cover`); web picker and WhatsApp preview still to do |
| 8 | Selfie with several faces | Rejected, retake | Idea, not asked for: let the guest tap their own face |

Suggested order: B1, 3, 2 with 5, 6, 7, 1, 4.

## Technical
- [ ] Observability after the first deployment ([scope](product/phase-1.md#running-it-during-the-wedding-after-the-app-works)).
- [ ] `make phone`: one command for HTTPS on the local Wi-Fi. Done by hand so far.
- [ ] Designer, then canvas and design system, for 2, 5 and 6.
- [ ] Benchmark a commercially licensed face model before charging anyone ([decisions](decisions.md)).
- [ ] No bulk "retry failed". A duplicate upload does not say which folder already holds the photo.

## Tested by hand on Android (2026-11-30, local HTTPS)
Camera opens, photo saves to the phone, Download all works, last matches were the same person (one person checked).

## Not tested yet
iPhone Safari, WhatsApp's browser, the real server and R2, mobile data, uploads of real camera files over a network, more than
about 500 files in one browser upload, the production image on ARM.
