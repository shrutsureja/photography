# Docs index

| Read this | For |
|---|---|
| [product/overview.md](product/overview.md) | What the product is and who uses it |
| [product/phase-1.md](product/phase-1.md) | **Scope.** What we build, what we do not, what we measure |
| [product/research-2026-11.md](product/research-2026-11.md) | Market, law, libraries, sources |
| [architecture/overview.md](architecture/overview.md) | System picture and feature to component map |
| [architecture/backend.md](architecture/backend.md) | API and worker structure |
| [architecture/frontend.md](architecture/frontend.md) | Web app structure |
| [architecture/api-contract.md](architecture/api-contract.md) | Endpoints and shapes |
| [architecture/data-model.md](architecture/data-model.md) | Tables and migrations |
| [architecture/storage.md](architecture/storage.md) | S3, R2 and local storage, and cost |
| [architecture/deployment.md](architecture/deployment.md) | Server, database, Workers |
| [architecture/design-system.md](architecture/design-system.md) | Tokens, components, principles |
| [features/events-sharing.md](features/events-sharing.md) | Login, events, folders, guests, unlock |
| [features/upload-processing.md](features/upload-processing.md) | Upload, jobs, thumbnails |
| [features/face-search.md](features/face-search.md) | Selfie search and biometric rules |
| [features/gallery-download.md](features/gallery-download.md) | Browsing and downloading |
| [features/analytics.md](features/analytics.md) | Events and statistics |
| [workflow/git.md](workflow/git.md) | Branches and PRs |
| [workflow/sessions.md](workflow/sessions.md) | Who owns which paths, environment names |
| [workflow/local-testing.md](workflow/local-testing.md) | Running everything locally |
| [decisions/0001-stack.md](decisions/0001-stack.md) | Why Python, Next.js and Postgres |
| [decisions/0002-exact-vector-search.md](decisions/0002-exact-vector-search.md) | Why there is no vector index |
| [decisions/0003-no-otp.md](decisions/0003-no-otp.md) | Why guests do not verify their phone |
| [decisions/0004-face-model.md](decisions/0004-face-model.md) | Face model licence. **Open** |

Every doc is listed here and mapped in `.claude/doc-routes.json`. `python3 .claude/scripts/check_docs.py` verifies both.
