# Upload and processing

## Upload
1. Client hashes each file and registers a batch (name, size, sha256, type). The API answers per file: `upload` with
   a presigned PUT, `resume` (registered but not accepted), or `duplicate` (same sha256 in this event).
2. Client PUTs straight to the bucket, 4 at a time, 3 retries with backoff.
3. Client calls complete. The API HEADs the object, checks the size, and queues the `process_photo` job.

Re-selecting the same folder after a crash continues where it stopped. The CLI
(`photo ingest --event <slug> --folder <name> <dir>`) does the same and is the safe route for the full set: it
walks the directory, skips hidden files, empty files and files over 60 MB, and exits non-zero if anything failed.
JPEG, PNG and WebP, up to 60 MB each, 120 million pixels at most.

## Processing: `process_photo`
Read original, check its size and sha256, fix orientation, convert to sRGB, write `preview` (2048 px JPEG, quality
85) and `thumb` (480 px WebP) with metadata stripped, detect faces, save faces and status in one transaction.
States: `pending_upload -> uploaded -> processing -> ready | failed`. Three attempts, 30 and 60 seconds apart,
then `failed` with a reason. A crashed worker's lease expires after 5 minutes and the job is claimed again.
Running a job twice changes nothing.

| `error` | Meaning | Fix |
|---|---|---|
| `size_mismatch`, `original_missing`, `checksum_mismatch` | The bucket does not hold the registered file | Upload it again |
| `unreadable`, `too_large` | The file cannot be processed | Export it again |
| `storage_error`, `face_engine_error`, `processing_error`, `processing_interrupted` | Our side | Retry |

`photo reindex` repeats the work for ready photos; they stay visible, and a failure keeps the old faces.

Originals keep their EXIF, including GPS. Phase 1 accepts this: they come from the photographer's cameras.
`taken_at` comes from EXIF; when it has no time zone offset, **Indian time is assumed**.

## Object keys
`events/{event_uuid}/{photo_uuid}/{original|preview|thumb}`. File names live only in the database.

## Recorded per photo
Bytes of each variant, dimensions, face count, seconds for decode, variants and faces, CPU seconds, and when it
was accepted and first became searchable. This feeds the cost and speed answers.

## Code
API: `features/photos`, `worker`. Web: `features/upload`.
