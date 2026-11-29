# One image for the API, the worker and the CLI. Build context: apps/api.
FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.10.12 /uv /bin/uv
# insightface 0.7.3 ships as source and compiles a C++ extension.
RUN apt-get update && apt-get install -y --no-install-recommends build-essential && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
COPY migrations ./migrations
RUN uv sync --frozen --no-dev

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libgomp1 && rm -rf /var/lib/apt/lists/*
# /models is where a deployment mounts a volume and points HOME, so the face model download survives.
RUN useradd --create-home --uid 10001 app && install -d -o app -g app /home/app/.insightface /models
COPY --from=build /app /app
WORKDIR /app
# Two malloc arenas: by default each busy thread keeps its own pile of freed picture memory, which with two
# selfies at once put the API about 110 MB higher.
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 MALLOC_ARENA_MAX=2
USER app
# Imports everything the app needs, so a package missing from the image fails the build, not the deploy.
RUN photo openapi --out /dev/null \
    && python -c "import photo_api.adapters.face.insightface, onnxruntime, insightface.app"
EXPOSE 8000
# Worker: `photo worker`. Migrations: `photo migrate up`.
# --no-access-log because request paths contain the event's share token.
CMD ["uvicorn", "photo_api.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
