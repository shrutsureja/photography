# CLAUDE.md

This file is the map. Keep it short; detail lives one hop away in `docs/` and `.claude/rules/`.

## What this is

An event photo product. A photographer uploads a wedding, shares one link, and each guest finds
their own photos with a selfie. Phase 1 exists to learn from **one real wedding**: do guests use it,
how good is matching, and what do storage and compute cost. Scope: `docs/product/phase-1.md`.
If something is not in that scope, do not build it.

## Layout

| Path | What lives there | Stack |
|---|---|---|
| `apps/api/` | HTTP API, worker and CLI | Python 3.12, uv, FastAPI, psycopg 3 |
| `apps/api/migrations/` | Numbered plain SQL, append-only | Postgres + pgvector |
| `apps/web/` | Guest app and photographer studio | Next.js, TypeScript, Tailwind, shadcn/ui |
| `testing/` | Local Docker stack, seed and smoke scripts | Docker Compose |
| `infra/` | Production compose, proxy, deploy scripts | Docker, Caddy |
| `docs/` | Product, architecture, features, decisions | Markdown |

The flat Python files at the repo root are the original face-search spike. They move into `apps/api`.

## Commands

Everything goes through the root `Makefile`; add a target there rather than documenting a raw command.

```bash
make setup      # install api and web dependencies
make up / down  # start / stop the local Postgres and object storage
make migrate    # apply SQL migrations
make seed       # sample photographer, event, folders and photos
make api        # API with reload        make worker   # background worker
make web        # frontend dev server
make check      # lint, types, tests, docs mapping: run before every PR
```

A target may not exist yet while phase 1 is being built. Say so instead of inventing a substitute.

## Always-on rules

@.claude/rules/always.md

Path-scoped rules load by themselves: `backend.md`, `database.md`, `frontend.md`, `design-system.md`.

## Docs first

Before reading source, read the doc for the area. The index is imported here; the `doc_router` hook
also names the right doc based on your prompt. Code wins over docs. Keep docs short; write one only if it saves the next session time.

@docs/README.md

## How work is run

- **Boss session.** The session the user talks to plans, decides, briefs and reports. It does
  not write feature code. A new session the user opens is a boss session too.
- **Sub-sessions** do the work, one task each, in their own git worktree, branch and PR.
- **Models.** Building sub-sessions and agents run on Sonnet 5.5 (`claude-sonnet-5-5`). Decisions (the boss
  session, design direction) run on Opus. Set the model explicitly when starting a session.
- **Two writers never touch the same files.** `docs/workflow/sessions.md` lists who owns which paths.
- **Agents** in `.claude/agents/` are roles used inside a session: `backend`, `frontend`, `designer`,
  `researcher`. There is no review step in phase 1; `make check` and CI are the gate.
- The API contract, `docs/architecture/api-contract.md`, is how backend and frontend work in parallel.
  Change the contract first, in its own commit, then the code.
- Every change is a branch and a PR into main, no staging. Short PR text: what, why, what was not verified.
  No force pushes.
