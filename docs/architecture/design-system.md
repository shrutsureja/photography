# Design system

**Base:** shadcn/ui on Base UI with Tailwind v4. Component source lives in our repo, so an agent can read and
edit it. Compose with `render`, not `asChild`. Comparison: [research](../product/research-2026-11.md).

| What | Where |
|---|---|
| Tokens (source of truth) | `apps/web/src/styles/tokens.css` |
| Tailwind mapping and base styles | `apps/web/src/app/globals.css` |
| Rules for agents | `.claude/rules/design-system.md` |
| Every token and component state, live | `make web`, then `/design` (development only) |
| Reference artifact | [Photo Product Design System](https://claude.ai/artifact/UQYomLZ7uPrv3ESwVnpScq) |
| Direction canvas | [Photo Product Directions](https://claude.ai/artifact/FkSuZRrt34So4MedHiqX5C) |

Both artifacts are private until their owner shares them. The code wins over the artifacts.

## Principles
1. Photos bring the colour. Surfaces are neutral, with one accent.
2. Phone first, everywhere. Guests and the photographer use phones; design at 360px, then let it grow.
3. The guest side is warm and calm; the studio side is plain and dense on wide screens. Same tokens.
4. One primary action per screen, in thumb reach.
5. Never crop a photo in the grid. Preserve aspect ratio, tight gutters.
6. Legible outdoors on a cheap phone: body text at least 16 px, contrast AA or better, 44 px touch targets.

## Direction
**A, Daylight** (recommended, awaiting the owner's pick): near-white surfaces, a peacock accent, Atkinson
Hyperlegible Next, soft corners. The canvas also holds **B, Baraat** (colour blocks, arch frames, more occasion,
colour competes with photos) and **C, Contact Sheet** (neutral grey, square, dense, truest photo colour, cold).

Switching direction means editing `tokens.css` (and the font package in `package.json`). B and C also differ
in layout; that part is decided when the screens are built.

## Event themes (not built yet)
Phase 1 wants five presets per event for the guest side; the studio keeps one look
([decisions](../decisions.md)). `tokens.css` holds one look today. A preset is a block of token values (colour
in light and dark, font, corners) under its own attribute. Set it on `<html>` or match it with `:root:has()`,
as studio density does, so dialogs and toasts follow. The contrast test must cover every preset. Cover layout is
a component choice, not a token.

## Tokens
Colours exist for light and dark. Dark follows the system; `data-theme="light|dark"` on `<html>` overrides it.

| Group | Tokens | Tailwind use |
|---|---|---|
| Surfaces | `background`, `card`, `popover`, `muted`, each with `-foreground` | `bg-card`, `text-muted-foreground` |
| Actions | `primary`, `secondary`, `accent`, `destructive`, with `-hover` and `-foreground` where used | `bg-primary hover:bg-primary-hover` |
| Status | `destructive`, `success`, `warning`, each with `-soft` | `bg-success-soft text-success` |
| Lines | `border` (decoration), `input` (control edge), `ring` (focus), `overlay` | `border-input` |
| Stage | `stage`, `stage-foreground`, `stage-muted-foreground`: camera and viewer, dark in both themes | `bg-stage` |
| Type | one family; `xs sm base lg xl 2xl 3xl` and `body` (follows density); weights `normal semibold bold extrabold` | `text-body font-bold` |
| Spacing | 4 px step; `control-sm`, `control`, `control-lg`, `gutter`, `stack`, `section` | `h-control`, `px-gutter`, `gap-stack` |
| Photos | `--tile-gap`, `--tile-row-height` (read by the grid) | none |
| Shape | `sm`, `md`, `tile`, `control`, `surface`, `capture` | `rounded-surface` |
| Depth | `raised`, `overlay` | `shadow-overlay` |
| Motion | `--motion-fast 120ms`, `-base 200ms`, `-slow 320ms`; `ease-standard`, `ease-exit` | `duration-base ease-standard` |
| Focus | `--focus-width`, `--focus-offset`, applied globally | none |

Tailwind's default colours, fonts, type sizes, radii and shadows are removed, so `bg-red-500` or `rounded-2xl`
produce nothing.

### Density
| | Guest, and every phone | Studio from 768 px |
|---|---|---|
| Body text | 16 px | 14 px |
| Control heights (sm / default / lg) | 44 / 48 / 56 px | 32 / 36 / 44 px (44 px on touch screens) |
| Gutter / stack / section | 20 / 16 / 32 px | 24 / 12 / 24 px |
| Corner, control / surface | 14 / 20 px | 10 / 14 px |

Guest is the default. The studio layout sets `data-surface="studio"` on its wrapper; that also reaches dialogs
and toasts. `data-density="guest|studio"` changes only a subtree.

## Components
`components/ui` (shadcn, restyled): alert, badge, button, card, checkbox, dialog, empty, field, input, label,
progress, separator, skeleton, sonner (toast), spinner, switch, table, tabs, textarea.

| `components/photo` | Does | Key props |
|---|---|---|
| `PhotoGrid` | Justified rows; loading, empty, error, loaded, load more | `photos`, `status`, `onOpen`, `onRetry`, empty copy |
| `PhotoViewer` | Full screen, swipe, zoom, Download, Not me | `photos`, `index`, `onDownload`, `onNotMe` |
| `SelfieCapture` | Live camera with file fallback, review, rejections | `onSubmit`, `isSearching`, `rejection`, `onRetake` |

## Add a component
1. Check `components/ui` first. Then `cd apps/web && pnpm dlx shadcn@latest add <name>`.
2. The CLI writes `import { cn } from "cn"` and may add the `cn` and `next-themes` packages. Change the import
   to `@/lib/utils` and `pnpm remove` them.
3. Restyle with tokens: replace `font-medium`, `rounded-lg`, `text-sm`, `dark:` variants, opacity tints such as
   `bg-primary/10` and per-component focus rings. Check it at both densities.
4. Add every state to `app/design/_components/`, then check `/design` at 360 px and 1280 px, light and dark.
5. Add its preview and guideline to the reference artifact (`components/<Name>/preview.html` and `README.md`).

## Add or change a token
Edit `tokens.css` (light and **both** dark blocks for a colour), map it in `globals.css` if it needs a utility,
register new spacing, radius or shadow names in `lib/utils.ts`, add contrast pairs to `styles/tokens.test.ts`,
show it on `/design`, and update this page and the artifact.

## What is checked automatically
`pnpm test` checks AA contrast for every text pair in both themes and 3:1 for control edges and focus.
`pnpm lint` rejects `asChild`, raw colours in code, Tailwind default colours and `next/image`.
