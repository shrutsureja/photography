# Frontend architecture

Next.js App Router, TypeScript strict, Tailwind, shadcn/ui on Base UI, TanStack Query,
react-photo-album, yet-another-react-lightbox. pnpm.

```
apps/web/src/
  app/e/[slug]/          guest: landing, selfie, gallery
  app/studio/            photographer: login, events, upload, statistics
  app/design/            living page of tokens and components (dev only)
  components/ui/         shadcn components
  components/photo/      grid, viewer, selfie capture
  features/<name>/       screens and hooks, one folder per API feature
  lib/api/               client and generated types
  styles/tokens.css      design tokens
```

Next.js over Vite for one reason: server-rendered link previews, because the link travels by WhatsApp.
Everything else runs in the browser against `/api`. In development Next rewrites `/api` to the local API.

Phone budget for the guest landing page: under 200 KB of JavaScript compressed, usable in 3 s on slow 4G.
Screen order: landing -> details and consent -> selfie -> results. One primary action per screen.
