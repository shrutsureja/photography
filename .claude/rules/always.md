# Universal rules

Loaded in every session. Every line costs context, so keep it short.

## Scope
- Build what `docs/product/phase-1.md` lists and nothing more. Suggest extras; do not add them.
- Prefer deleting code to adding options. No abstraction until a second caller exists. The exceptions are
  the storage and face-engine ports, which exist because we know they will be swapped.

## Safety
- Selfies and face embeddings are biometric data. Never log, store or return them outside the paths in
  `docs/features/face-search.md`. A guest selfie is processed in memory and discarded.
- Never log phone numbers, share tokens, presigned URLs or cookies.
- Guests can reach only public folders unless their session is unlocked. Check on every endpoint that
  returns a photo, including search and download.
- Object keys contain random ids, never file names or guessable counters.
- No secrets in git. Config comes from the environment; every variable is in `.env.example`.
- Photos, people's faces and phone numbers never go in git, fixtures, issues or PR screenshots.

## Code
- Type every function signature. No `Any` / `any` without a comment saying why.
- Early returns over nesting. One function, one job.
- No swallowed exceptions: handle it, or log with context and re-raise.
- No commented-out code, no history comments. A comment explains why.
- Constants and enums over repeated string literals.

## Verify
- Behaviour changed means a test changed. A bug fix starts with a failing test.
- Run `make check` before opening a PR and paste the real result. Never claim a check you did not run.
- Update the mapped doc in the same PR (`make docs-check` tells you which).
