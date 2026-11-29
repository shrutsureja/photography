# Face search

## Flow
1. Guest has consented and posts a selfie (JPEG, PNG or WebP, up to 10 MB). Consent is checked before the file
   is read, and again when the result is saved.
2. API reads it into memory (never a temporary file), refuses more than 64 million pixels before decoding,
   applies EXIF rotation, detects faces, takes the **largest**.
3. Exact cosine scan over the event's faces of the current model, restricted to ready photos in folders this
   session may see. No index and no limit on faces.
4. Best distance per photo. Every candidate is stored; those within the threshold are shown, closest first.
5. The selfie and its embedding are discarded. They are never written to disk, bucket, database or logs.

The embedding travels to Postgres as a query parameter. Do not enable statement logging that includes
parameters (`log_parameter_max_length=0` if statements are logged at all).

## Rejections
| Code | When |
|---|---|
| `consent_required` | The session has not agreed |
| `unreadable` | Not a picture we can decode, or too many pixels |
| `no_face` | The engine found no face |
| `multiple_faces` | A second face at least 60% of the largest one's area |
| `face_too_small` | The face box's short side is under 80 px (selfie reduced to at most `MAX_IMAGE_SIDE`) |

Each has its own retry message and is recorded, because a rejected selfie is a lost guest. An engine failure is
not a rejection: it is a 500 and nothing is recorded as "no face".

## Threshold
Default cosine distance 0.5, stored per event (0.2 to 0.8); a match is `distance <= threshold`. Candidates up to
0.6 are kept with the search so we can see what a looser threshold would have shown. Tune only against
hand-checked guests.

## Engine
`FaceEngine` port: `detect_and_embed(image) -> [Face(bbox, score, embedding)]`. Each face row stores the model
name, and a search only compares rows of the same model. Changing model means `photo reindex`.
See [decisions](../decisions.md).

`FACE_ENGINE=insightface` loads on first use; `FACE_PROVIDER` picks the onnxruntime provider.
`FACE_ENGINE=fake` is for tests and seed data: a strongly coloured patch covering at least 2% of the picture is a
"face", its hue (12 steps of 30 degrees) is the person, grey and white are nothing.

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
- A guest can erase their own session's searches, matches and consent; their ZIP downloads expire.
- `photo event purge <slug>` deletes the event's faces, matches, feedback and guests, unpublishes it and ends
  unlocks. Guests' ZIP files are deleted by the worker. Photos and anonymous search counts stay. A purged event never gets faces again, even from photos
  uploaded later. The agreed date goes in the event record.
- Database backups made before a purge still contain the faces until they expire.

## Code
API: `features/search`, `adapters/face`. Web: `features/search`.
