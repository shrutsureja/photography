# Design system

**Base:** shadcn/ui on Base UI with Tailwind. Component source lives in our repo, so an agent can read and
edit it, and the official skill gives agents the right commands. shadcn has defaulted to Base UI since
July 2026, so use `render`, not `asChild`. Comparison: [research](../product/research-2026-11.md).

**Tokens:** `apps/web/src/styles/tokens.css`. **Rules:** `.claude/rules/design-system.md`.
**Reference artifact:** added by the design system PR.

## Principles
1. Photos bring the colour. Surfaces are neutral, with one accent.
2. The guest side is warm and calm; the studio side is plain and dense. Same tokens, different density.
3. One primary action per screen, in thumb reach.
4. Never crop a photo in the grid. Preserve aspect ratio, tight gutters.
5. Legible outdoors on a cheap phone: body text at least 16 px, contrast AA or better.
