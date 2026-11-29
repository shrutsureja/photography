# Frontend architecture

Next.js App Router, TypeScript strict, Tailwind v4, shadcn/ui on Base UI, TanStack Query, react-photo-album,
yet-another-react-lightbox, pnpm.

```
apps/web/src/
  app/e/[slug]/          guest: landing, enter, selfie, photos
  app/studio/            photographer: login, events, upload, stats (not built yet)
  app/design/            living page of components (dev only, page.dev.tsx)
  components/ui/         shadcn components
  components/photo/      grid, viewer, selfie capture, download all
  features/<name>/       screens and hooks, one folder per API feature
  lib/api/               client.ts and generated schema.d.ts
  styles/tokens.css      design tokens
  styles/themes/         one token file per event theme, and registry.ts
```

- Next.js over Vite for one reason: server-rendered link previews, because the link travels by WhatsApp.
  Everything else runs in the browser against `/api`; in development Next rewrites it to `API_PROXY_URL`.
- All requests go through `apiRequest` in `lib/api/client.ts`. Types come from `pnpm api-types`.
- Phone first. Guest landing budget: under 200 KB of compressed JavaScript, usable in 3 s on slow 4G. The empty
  `/` page measured 150 KB on 2026-11-29, so load grid, viewer and camera only where they are used.
- Screen order: landing -> details and consent -> selfie -> results. One primary action per screen.
- `/e/[slug]/layout.tsx` loads the event, applies its theme and builds the WhatsApp preview (server side,
  through `API_PROXY_URL`). The open photo and the gallery tab live in the URL.
- Run scripts from `apps/web` (`cd apps/web && pnpm <script>`); `pnpm --dir apps/web` picks the wrong pnpm.
