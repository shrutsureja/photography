# Local testing

`make setup`, `make up`, `make migrate`, `make seed`, then `make api`, `make worker` and `make web`.

Everything local lives in `testing/`: Docker Compose, bucket setup, seed, smoke test, reset. Compose runs Postgres
with pgvector on 5433 and RustFS on 9100. MinIO is not used: the project was archived in April 2026 and its
Docker Hub images are gone. RustFS is S3-compatible, so the same adapter works; run `photo doctor` against the real
bucket too, because a local server may accept things R2 rejects.

Seed data uses generated images and the fake face engine, so it needs no model download and no real people.
To test real matching, put your own photos in `testing/photos/` (git-ignored) and run the ingest CLI with
`FACE_ENGINE=insightface`.
