# Upload and processing

## Upload
1. Client hashes each file and registers a batch (name, size, sha256, type). The API answers per file: `upload` with a presigned
   PUT, `resume` (registered but not uploaded), or `duplicate` (same sha256 in this event).
2. Client PUTs straight to the bucket, 4 at a time, 3 retries with backoff.
3. Client calls complete. The API HEADs the object, checks the size, and queues the `process_photo` job.

Re-selecting the same folder after a crash continues where it stopped. The CLI
(`photo ingest --event <slug> --folder <name> <dir>`) does the same and is the safe route for the full set.
JPEG, PNG and WebP, up to 60 MB each.

## Processing: `process_photo`
Read original, fix orientation, convert to sRGB, write `preview` (1600 px) and `thumb` (480 px) as WebP
with metadata stripped, detect faces, save faces and status in one transaction.
States: `pending_upload -> uploaded -> processing -> ready | failed`. Three attempts, then `failed` with a reason.
A crashed worker's lease expires after 5 minutes and the job is claimed again.

Originals keep their EXIF, including GPS. Phase 1 accepts this: they come from the photographer's cameras.

## Object keys
`events/{event_uuid}/{photo_uuid}/{original|preview|thumb}`. File names live only in the database.

## Recorded per photo
Bytes of each variant, dimensions, face count, seconds for decode, variants and faces. This feeds the cost answer.

## Code
API: `features/photos`, `worker`. Web: `features/upload`.
