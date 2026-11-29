# Design system

shadcn/ui on Base UI (compose with `render`, not `asChild`) with Tailwind v4. Rules for agents:
`.claude/rules/design-system.md`.

| What | Where |
|---|---|
| Tokens, the source of truth | `apps/web/src/styles/tokens.css` (mapped to Tailwind in `app/globals.css`) |
| Every component state | `make web`, then `/design` (development only) |
| Reference artifact | [Photo Product Design System](https://claude.ai/artifact/UQYomLZ7uPrv3ESwVnpScq) |
| Directions and screens | [Canvas](https://claude.ai/artifact/FkSuZRrt34So4MedHiqX5C) |

## Principles
Photos bring the colour. Phone first, studio included. One primary action per screen, in thumb reach. Never
crop a photo in the grid. 16 px text, AA contrast and 44 px targets on phones.

## Look
Base look: **Daylight** (peacock accent, Atkinson Hyperlegible Next). Light and dark follow the system. Guest
sizes are the default; the studio gets denser from 768 px under `data-surface="studio"`.

## Event themes
| Id | Cover | Look |
|---|---|---|
| `classic` (default) | mosaic | Daylight, follows light and dark |
| `festive` | arch | Magenta and marigold, pill buttons, light |
| `minimal` | grid | Grey, black type, square, light |
| `evening` | full | Night blue and gold, dark |
| `corporate` | framed | White and blue, light |

A preset is one file of token values in `styles/themes/` plus its entry in `registry.ts` (`key`, `name`,
`description`, `coverLayout`); no component changes. `data-theme` themes that element; with `data-guest-root`
too it themes the whole document, dialogs and toasts included. Only the active theme's font is downloaded.
`themes.test.ts` checks AA contrast and that every preset sets every colour.

## Parts
`components/ui` holds the shadcn base. `components/photo` holds `PhotoGrid`, `PhotoViewer`, `SelfieCapture`
and `DownloadAll` (idle, queued, building, ready in parts, failed, expired).

## Adding things
- **Component:** `cd apps/web && pnpm dlx shadcn@latest add <name>`. Change its `cn` import to `@/lib/utils`,
  `pnpm remove cn next-themes`, restyle with tokens, show its states on `/design`.
- **Token:** add it to `tokens.css` (a colour in light and both dark blocks, and in every theme), map it in
  `globals.css`, register new spacing, radius, shadow or text names in `lib/utils.ts`, add contrast pairs to
  `styles/contrast.ts`.

`pnpm test` checks contrast. `pnpm lint` rejects `asChild`, raw colours, default Tailwind colours and `next/image`.
