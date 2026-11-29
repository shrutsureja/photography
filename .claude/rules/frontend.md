---
paths:
  - 'apps/web/**'
---

# Frontend rules

Read `docs/architecture/frontend.md` first, then `.claude/rules/design-system.md`.

- Two surfaces: guest (`/e/[slug]`, phone first) and studio (`/studio`, desktop first). They share
  `components/ui` and nothing else. Guest pages must not ship studio code.
- Client-heavy Next.js: no API routes, server actions, middleware or server-side data access, so it can move
  to Workers later. One exception: `generateMetadata` on `/e/[slug]` for the WhatsApp link preview.
- All HTTP goes through `lib/api/client.ts`. Types are generated from the API's OpenAPI schema with
  `make api-types`; never hand-write a response type.
- Server state uses TanStack Query. No global store in phase 1. URL state for filters and the open photo.
- TypeScript strict. No `any`, no `as` casts except at the API boundary.
- Grids use `react-photo-album`, the viewer uses `yet-another-react-lightbox`. Grids reserve space using the width and height the API returns.
  Use a plain `<img>` with the API's thumb and preview URLs, never the Next.js image optimizer.
- Presigned URLs expire. Request one on click and use it at once; never keep it in state or storage.
- Every screen handles four states: loading, empty, error, loaded. Uploads also handle resume.
- Camera needs HTTPS and permission. Always offer a file picker fallback; test in WhatsApp's in-app browser.
- Accessibility: real buttons and labels, visible focus, 44px touch targets, reduced motion respected.
