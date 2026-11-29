# Decisions

**Stack.** FastAPI (the face model is Python), Next.js (WhatsApp link previews), Postgres for data, vectors and jobs.

**Exact vector search, no index.** The spike's HNSW query returned 40 of 1,500 matches; an exact scan returns all.
Revisit above 200,000 faces in one event or search p95 above one second.

**No OTP.** Name and phone, unverified. Someone can search with another person's photo and see that person's public
photos; we accept that. Private folders need the unlock code.

**Face model: `buffalo_l`** (founders, 2026-11-29). It is licensed for
[non-commercial research](https://github.com/deepinsight/insightface/blob/master/model_zoo/README.md); this is an unpaid
test, and we do not charge anyone while on it. It sits behind a port and can be swapped. Published accuracy:

| Pack | Size | Detector | All | South Asian | |
|---|---|---|---|---|---|
| buffalo_l | 326 MB | SCRFD-10GF | 91.25 | 93.16 | **Chosen** |
| buffalo_m | 313 MB | SCRFD-2.5GF | 91.25 | 93.16 | Same recogniser, lighter detector. Try it if indexing is slow |
| buffalo_s / sc | 159 / 16 MB | SCRFD-500MF | 71.87 | 73.39 | Much cheaper, but too inaccurate for Indian faces |

`FACE_MODEL` selects the pack. Changing between l and s means re-indexing.

`FACE_CONCURRENCY=2`. Limits: API 1,200 MB, photo worker 900 MB, ZIP worker 256 MB. The photo worker runs at lower
CPU priority so guests come first. See [rehearsal](#rehearsal).

**Downloads under load.** Single photos come straight from the bucket. "Download all" offers **phone size** (the
preview, the default, far smaller) and **original**. ZIPs are built by a worker that streams bucket to bucket
through a multipart upload, with no disk and a target of 32 MB per build. Three builds run at once; the rest queue and
guests see their place. Small builds go first. An identical request reuses the ready ZIP. If ZIPs fail, single downloads
still work.

**Themes.** Five curated presets per event, each a bundle of colours, fonts, shape and cover layout, as Pixieset, Pic-Time and
ShootProof do. A preset is a block of token values, so a new one needs no component change. The studio keeps one look.

**No review step in phase 1.** CI and `make check` are the gate. Revisit after the wedding.

## Rehearsal
Measured 2026-11-30: the production containers and limits on four CPUs (two cores) of a laptop, with a local bucket.
**The server's cores are slower and R2 is further away: measure again there.** `make rehearse` repeats it.

| Real model, 30,000 faces | Result |
|---|---|
| 20 selfies at once | All answered in 7.5 s (8.6 s just after a restart, 9.8 s while photos process) |
| 40 selfies at once | 15 s; some hear `busy` and succeed on retry, none fail |
| One selfie | Face found in 0.7 s p50, 1.1 s p95; search query 21 ms p50, 49 ms p95 |
| Photos | About 1.4 s each (5.9 MB, 6 faces), 3.2 CPU seconds |
| Peak memory | API 850 MB, 875 MB over 300 selfies with browsing; photo worker 760 MB; no swap, nothing killed |

| 200 guests in 2 minutes, 20 ZIPs at once, 200 photos processing, fake face engine | Result |
|---|---|
| Errors | None; every guest and ZIP finished |
| p95 | Selfie search 1.3 s, gallery pages 0.9 s, entering 0.6 s |
| ZIP ready, p95 | Phone size 10 s, originals 25 s |
| Peak memory | API 630 MB, photo worker 420 MB, ZIP worker 160 MB, database 250 MB |

Needed to get there: decode large JPEGs at reduced size (a 24 MP photo peaked at 1.1 GB), one inference thread per
core the container may use (onnxruntime counted the whole machine) and two malloc arenas. The image is 860 MB.

