# Gallery and download

Two tabs for a guest: **My photos** (matches) and **All photos** (when browsing is allowed). Pages of 100 by
cursor. Every item carries `width` and `height` so nothing shifts while loading.

Thumb and preview are presigned GET URLs valid for 6 hours, signed against a rounded time so the browser
can cache them. Originals are signed on click, valid 5 minutes, with a Content-Disposition file name.

Each download request records `download_requested`. We count requests and the file's bytes, which is an
upper bound: direct-to-bucket downloads do not tell us whether the transfer finished.

"Not me" hides the photo for that guest and records the distance.

In WhatsApp's in-app browser, downloads and the camera can fail. Detect it and offer "open in browser".

## Code
API: `features/gallery`. Web: `features/gallery`.
