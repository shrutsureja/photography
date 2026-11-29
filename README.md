# Event photos by selfie

A photographer uploads a wedding, shares one link, and each guest finds their own photos with a selfie.

Start with [CLAUDE.md](CLAUDE.md), the map of the repository, and [docs/](docs/README.md): product scope,
architecture, features and decisions. The API, worker and CLI live in [apps/api](apps/api); every command
goes through the root `Makefile` ([local testing](docs/workflow/local-testing.md)).

Faces are biometric data. Read [face search](docs/features/face-search.md) before touching selfies or
embeddings. The face model is licensed for non-commercial use only: see [decisions](docs/decisions.md).
