# Face search

## Flow
1. Guest has consented and posts a selfie (JPEG, PNG or WebP, up to 10 MB, pixel count capped before decode).
2. API decodes it in memory, applies EXIF rotation, detects faces, takes the **largest**.
3. Exact cosine scan over the event's faces, restricted to folders this session may see.
4. Best distance per photo, below the threshold, sorted by distance. Every match is stored and paged.
5. The selfie and its embedding are discarded. They are never written to disk, bucket, database or logs.

## Rejections
`no_face`, `multiple_faces` (second face at least 60% of the largest area), `face_too_small`, `unreadable`.
Each has its own retry message and is recorded, because a rejected selfie is a lost guest.

## Threshold
Default cosine distance 0.5, stored per event. Candidates up to 0.6 are kept with the search so we can
see what a looser threshold would have shown. Tune only against hand-checked guests.

## Engine
`FaceEngine` port: `detect_and_embed(image) -> [Face(bbox, score, embedding)]`. Each face row stores the model
name, and a search only compares rows of the same model. Changing model means re-indexing.
See [decision 0004](../decisions/0004-face-model.md) for the licence problem.

## Why no vector index
Measured 2026-11-29 on pgvector 0.8.7 with 30,000 synthetic faces, one person in 1,500 photos:

| Query | Matches returned | Time |
|---|---|---|
| Original spike: HNSW, LIMIT 500 | **40** | 7 ms |
| HNSW, ef_search 1000, LIMIT 500 | 500 | 24 ms |
| Exact scan | **1,500** | 85 ms |

A second exact scan over `halfvec(512)` took 14 ms and the table was 34 MB against 81 MB. That run was warm,
so treat the size as solid and the time as indicative.

## Deletion
`photo event purge` deletes faces, matches and guests for an event. Agreed date goes in the event record.

## Code
API: `features/search`, `adapters/face`. Web: `features/search`.
