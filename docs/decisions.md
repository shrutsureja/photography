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

**Downloads.** Single photos come straight from the bucket. "Download all" is a background job that builds ZIPs.

**No review step in phase 1.** CI and `make check` are the gate. Revisit after the wedding.
