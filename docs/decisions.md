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

Measured 2026-11-29 with the spike's own code, CPU only, on a busy 16-thread laptop:

| | Memory |
|---|---|
| Python and libraries | 198 MB |
| Model loaded | 533-595 MB, about 720 MB peak while loading |
| Steady, 24 MP photos | 520-625 MB |
| 8 selfies at once, no limit | 1,043-1,166 MB peak |
| 2 selfies at once | 647 MB (arena off), 709 MB (default) |

1.5 to 2.1 s a photo, to be measured again on the server. Set `FACE_CONCURRENCY=2` and 900 MB limits for the API and the
photo worker. The photo worker runs at lower CPU priority so guests come first.

**Downloads under load.** Single photos come straight from the bucket. "Download all" offers **phone size** (the
preview, the default, far smaller) and **original**. ZIPs are built by a worker that streams bucket to bucket
through a multipart upload, with no disk and a target of 32 MB per build. Three builds run at once; the rest queue and
guests see their place. Small builds go first. An identical request reuses the ready ZIP. If ZIPs fail, single downloads
still work.

**Themes.** Five curated presets per event, each a bundle of colours, fonts, shape and cover layout, as Pixieset, Pic-Time and
ShootProof do. A preset is a block of token values, so a new one needs no component change. The studio keeps one look.

**No review step in phase 1.** CI and `make check` are the gate. Revisit after the wedding.
