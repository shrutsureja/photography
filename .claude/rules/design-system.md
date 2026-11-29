---
paths:
  - 'apps/web/**'
---

# Design system rules

The tokens in `apps/web/src/styles/tokens.css` are the single source of truth. The reference page is
the design system artifact linked in `docs/architecture/design-system.md`.

- Never write a hex, rgb or oklch value, a raw px spacing, or a font name in a component. Use tokens.
- No arbitrary Tailwind values (`p-[13px]`, `text-[#333]`) when a token exists.
- Need a token that does not exist? Stop and ask in the PR. Do not invent one.
- shadcn/ui here is the **Base UI** flavour: compose with `render`, never `asChild` (that is Radix).
- Use a component from `components/ui` before writing one. Add shadcn components through its CLI, then
  restyle with tokens only. Composite photo components live in `components/photo`.
- Photos are the content. Chrome stays quiet: no gradients behind photos, no decoration over them.
- Status is never colour alone; pair it with text or an icon.
- A new component needs every state shown: default, hover, focus, disabled, loading, error.
- We take principles from other gallery products, never their layouts, names, artwork or copy.
