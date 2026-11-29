# Frontend architecture

Next.js App Router, TypeScript strict, Tailwind v4, shadcn/ui on Base UI, TanStack Query,
react-photo-album, yet-another-react-lightbox. pnpm.

```
apps/web/src/
  app/e/[slug]/          guest: landing, selfie, gallery            (not built yet)
  app/studio/            photographer: login, events, upload, stats (not built yet)
  app/design/            living page of tokens and components (dev only)
  app/providers.tsx      query client and toaster
  components/ui/         shadcn components
  components/photo/      grid, viewer, selfie capture
  features/<name>/       screens and hooks, one folder per API feature
  lib/api/               client.ts and generated schema.d.ts
  styles/tokens.css      design tokens
```

## Phone first
Photos are taken, shared and viewed on phones. Every screen, studio included, is built for 360 px first and
then widened. The studio only gets denser from 768 px.

## Running it
Run scripts from `apps/web` (`cd apps/web && pnpm <script>`): pnpm is pinned in `package.json`, and
`pnpm --dir apps/web` from the root picks the wrong version.

| Script | Does |
|---|---|
| `dev` | Dev server on 3000; rewrites `/api` to `API_PROXY_URL` (default `http://localhost:8000`) |
| `build`, `start` | Production build and server |
| `lint`, `typecheck`, `test` | ESLint, `tsc`, Vitest with Testing Library |
| `api-types` | `lib/api/schema.d.ts` from `API_OPENAPI_URL`; needs the API running |

`/design` is `page.dev.tsx`: `next.config.ts` includes that extension only in development, so production has no
such route. The Docker image (`docker build apps/web`) is a Next standalone server on 3000; in production the
reverse proxy routes `/api`.

## API
All requests go through `apiRequest` in `lib/api/client.ts`, which adds the CSRF header and turns the error
envelope into `ApiError`. Server state uses TanStack Query; client errors (4xx) are not retried. Response types
come from the generated schema. `components/photo/types.ts` is a temporary subset of the API's `Photo`.

## Why Next.js, and the budget
Next.js over Vite for one reason: server-rendered link previews, because the link travels by WhatsApp.
Everything else runs in the browser against `/api`.

Phone budget for the guest landing page: under 200 KB of JavaScript compressed, usable in 3 s on slow 4G.
The scaffold's empty `/` page measured 150 KB gzip of JavaScript, 9 KB of CSS and a 34 KB font on 2026-11-29,
so the landing page has about 50 KB left. Load the grid, viewer and camera only on the screens that need them.

Screen order: landing -> details and consent -> selfie -> results. One primary action per screen.
