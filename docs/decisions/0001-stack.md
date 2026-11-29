# 0001 Python API, Next.js web, Postgres for everything

Accepted 2026-11-29.

FastAPI with uv because the face model is Python and it already works. Next.js for WhatsApp link previews.
Postgres holds data, vectors, jobs and rate limits: one service to run, back up and move. This replaces Go,
RabbitMQ, Redis and Rekognition from the May 2026 proposal. Revisit the queue if two workers are not enough.
