# Research, November 2026

Checked 2026-11-29 by research agents. "Unverified" means we did not open a primary source.

## Market
| Product | Price | Guest flow |
|---|---|---|
| Kwikpic | Free tier; current INR price unverified | [QR, contact details, selfie](https://www.kwikpic.in/solutions/kwikpic-for-weddings) |
| FotoOwl | $16-31 a month ([unverified](https://fotoowl.ai/pricing)) | [Browser, no app, optional PIN, form, selfie](https://fotoowl.ai/ai-gallery) |
| AccioPix | [Rs 0.20 a photo, first 100 free](https://acciopix.com/) | Link, then selfie in WhatsApp; no account |
| Memzo | [Rs 1.5 a photo, 300 free](https://memzo.ai/pricing) | Web app for new guests (unverified) |
| Samaro | Unverified | Web and WhatsApp, no app (unverified) |
| Pic-Time | [$0-29.40 a month yearly](https://www.pic-time.com/pricing) | Optional face scan |
| Pixieset | [$0-40 a month yearly](https://pixieset.com/pricing/) | No face search listed |

Kwikpic complaints on [G2](https://www.g2.com/products/kwikpic/reviews) (snippets, small sample): login or selfie
failures, missing photos through the private link, slow large uploads.
**Table stakes (our judgment):** link or QR, mobile web, no app, selfie with a file fallback, results in seconds,
a clear retry on no match, save one and save all. All of it must work inside WhatsApp's browser.

## Law (not legal advice)
DPDP duties for businesses are scheduled for 13 May 2027 ([source](https://scconline.com/blog/post/2026/11/27/consent-manager-registration-framework-dpdp-act-2026)).
Penalties reach Rs 250 crore ([PIB](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf)).
The SPDI Rules 2011 and CERT-In six-hour reporting apply now
([source](https://theprivacylabs.com/blogs/dpdp-13-november-2026-what-starts)). Guest consent does not cover bystanders and
children already indexed from the photos. Ask a lawyer before charging.

## Face model licence
See [decision 0004](../decisions/0004-face-model.md).
[InsightFace](https://github.com/deepinsight/insightface/blob/master/model_zoo/README.md),
[AuraFace](https://huggingface.co/fal/AuraFace-v1),
[YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet).
AuraFace's download also bundles InsightFace's detector, so use YuNet instead of it.

## UI libraries
shadcn/ui [defaults to Base UI since July 2026](https://ui.shadcn.com/docs/changelog/2026-07-base-ui-default) and ships an
[agent skill](https://ui.shadcn.com/docs/skills). HeroUI is the runner-up; Mantine adds a second styling system; MUI and Ant
bring a look we would have to undo. Photos: react-photo-album and yet-another-react-lightbox are maintained and MIT;
PhotoSwipe's last release was May 2024.

## Infrastructure sources
[R2 prices](https://developers.cloudflare.com/r2/pricing/),
[R2 S3 API](https://developers.cloudflare.com/r2/api/s3/api/),
[R2 presigned URLs](https://developers.cloudflare.com/r2/api/s3/presigned-urls/),
[B2](https://www.backblaze.com/cloud-storage/pricing),
[Supabase](https://supabase.com/pricing),
[Supabase connections](https://supabase.com/docs/guides/database/connecting-to-postgres),
[Workers limits](https://developers.cloudflare.com/workers/platform/limits/),
[Containers](https://developers.cloudflare.com/containers/pricing/),
[Droplets](https://www.digitalocean.com/pricing/droplets),
[Pyodide packages](https://pyodide.org/en/stable/usage/packages-in-pyodide.html),
[MinIO archived](https://github.com/minio/minio).
AWS prices come from the public price list files for ap-south-1.
