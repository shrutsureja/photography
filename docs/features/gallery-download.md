# Gallery and download

Two tabs for a guest: **My photos** (matches) and **All photos** (when browsing is allowed: `browse_public` on, or
unlocked). Pages of 100 by cursor. Every item carries `width` and `height` so nothing shifts while loading.
All photos run oldest first by capture time, matches closest first.

Access is checked on every request against the folder's current visibility and the session's current unlock, so a
search made earlier loses photos that are no longer allowed. The rule lives in `features/gallery/repository.py`
and `db/sql.py`.

Thumb and preview are presigned GET URLs valid for 6 hours, signed against the start of the hour so the browser
can cache them. Originals are signed on click, valid 5 minutes, with a Content-Disposition file name.
A URL already handed out keeps working until it expires, even if the folder turns private or the code is rotated.

Each download request records `download_requested` with `own` or `all`. We count requests and the file's bytes,
which is an upper bound: direct-to-bucket downloads do not tell us whether the transfer finished.

## Download all
A ZIP of the session's matches, or of up to 500 chosen photos: `phone` (the 2048 px JPEG previews, the default) or
`original` (at most 5 GB). The `build_zip` worker writes ZIP files of up to 500 MB into the bucket, smallest request
first, three at a time; the guest sees their place and progress. The same request again reuses the same ZIP, and a
session has one build at a time. Every photo is checked again when building and when links are handed out: if one
is no longer viewable the whole download expires and its files are deleted. ZIPs are deleted after 48 hours.
`zip_requested` and `zip_ready` record the bytes.

"Not me" hides the photo from that session's matches, including later searches, and records the distance. With
browsing off it also stops viewing and download.

In WhatsApp's in-app browser, downloads and the camera can fail. Detect it and offer "open in browser".

## Code
API: `features/gallery`, `features/downloads`, `worker/build_zip.py`. Web: `features/gallery`.
