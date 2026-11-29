---
paths:
  - 'apps/web/**'
---

# Design system rules

`apps/web/src/styles/tokens.css` is the single source of truth. Token list, density and how to add things:
`docs/architecture/design-system.md`. Live states: `/design` in development.

## Phone first
- Every screen, **studio included**, is designed and checked at 360px first, then at 1280px, light and dark.
- Nothing scrolls sideways. A table with more than three columns becomes a list of rows under 768px.
- One primary action per screen, `size="lg"`, at the bottom above `env(safe-area-inset-bottom)`.
- Body text is 16px on phones and inputs are always `text-base`. Touch targets are 44px or more.
- Use `dvh`, not `vh`, for full-height screens.

## Tokens
- No hex, rgb or oklch value, raw px spacing or font name in a component. No `dark:` variants.
- Tailwind's default colours, type sizes, radii and shadows are removed: use `bg-primary`, `text-body`,
  `h-control`, `px-gutter`, `gap-stack`, `rounded-surface`, `shadow-overlay`.
- No arbitrary values (`p-[13px]`) when a token or a Tailwind step exists.
- Solid tokens, not opacity tints (`bg-primary/10`): only the solid pairs are contrast tested.
- Text goes on its paired ground (`text-success` on `bg-success-soft`). A new pair gets a test in
  `styles/tokens.test.ts`.
- Need a token that does not exist? Stop and ask in the PR. Do not invent one.

## Components
- Use `components/ui` and `components/photo` before writing markup. Callouts are `Alert`, nothing-to-show is
  `Empty`, loading is `Skeleton`, a busy button is `disabled` plus `<Spinner data-icon="inline-start" />`.
- shadcn here is the **Base UI** flavour: compose with `render`, never `asChild`. A link styled as a button is
  `<Link className={buttonVariants()}>`; `render={<a />}` on `Button` also needs `nativeButton={false}`.
- Add shadcn components with its CLI, then follow "Add a component" in the doc. Import `cn` from `@/lib/utils`.
- `className` on a component is for layout. A new look is a variant in the component.
- Forms use `Field`, `FieldLabel` and `FieldError`, with `data-invalid` and `aria-invalid`.
- Do not remove focus outlines. On camera or viewer surfaces mark the container `data-stage`.
- Studio layout wraps its pages in `data-surface="studio"`. Guest pages set nothing.
- A new component shows every state on `/design`: default, hover, focus, disabled, loading, error.

## Photos and look
- Photos are the content. Chrome stays quiet: no gradients behind photos, no decoration over them, no cropping
  in a grid.
- Status is never colour alone; pair it with text or an icon.
- Copy is short, plain, sentence case, from the user's side: say what a button does and how to fix an error.
- We take principles from other gallery products, never their layouts, names, artwork or copy.
- No photos of real people in fixtures: generated gradients stand in.
