"""FastAPI app factory. Importing this must not import insightface or onnxruntime."""

import logging
import threading
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute

from photo_api.container import Container, build_container
from photo_api.features.analytics import router as analytics
from photo_api.features.auth import router as auth
from photo_api.features.downloads import router as downloads
from photo_api.features.events import router as events
from photo_api.features.gallery import router as gallery
from photo_api.features.guests import router as guests
from photo_api.features.ops import router as ops
from photo_api.features.photos import router as photos
from photo_api.features.search import router as search
from photo_api.http import health
from photo_api.http.errors import ErrorResponse, register_error_handlers
from photo_api.http.face_gate import FaceGate
from photo_api.http.middleware import BodyLimitMiddleware, CsrfMiddleware, RequestLogMiddleware
from photo_api.logs import configure_logging, describe_error
from photo_api.settings import load_settings

_log = logging.getLogger(__name__)

API_PREFIX = "/api/v1"
JSON_BODY_LIMIT = 1_000_000
# A 10 MB selfie plus multipart framing.
SELFIE_BODY_LIMIT = 10 * 1024 * 1024 + 64 * 1024


def _operation_id(route: APIRoute) -> str:
    # Stable, readable names for the generated frontend types.
    return route.name


def _load_model(container: Container) -> None:
    """So the first guest does not wait. A failure here is retried by the first search."""
    try:
        container.face_engine.load()
    except Exception as error:
        _log.error("face model did not load: %s", describe_error(error))


def create_app(container: Container | None = None) -> FastAPI:
    """With no argument, reads the environment: `uvicorn photo_api.main:create_app --factory`."""
    if container is None:
        settings = load_settings()
        configure_logging(settings.log_level)
        container = build_container(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        # In the background, so health checks answer while a first start downloads the model.
        threading.Thread(target=_load_model, args=(container,), daemon=True).start()
        yield
        container.close()

    app = FastAPI(
        lifespan=lifespan,
        title="Photo API",
        version="1",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        generate_unique_id_function=_operation_id,
    )
    app.state.container = container
    app.state.face_gate = FaceGate(container.settings.face_concurrency)
    register_error_handlers(app)
    # Added innermost first: the log sees everything, CSRF runs before a body is read.
    app.add_middleware(
        BodyLimitMiddleware,
        default_limit=JSON_BODY_LIMIT,
        large_limit=SELFIE_BODY_LIMIT,
        large_suffix="/searches",
    )
    app.add_middleware(CsrfMiddleware, allowed_origin=container.settings.public_origin)
    app.add_middleware(RequestLogMiddleware)

    # FastAPI types `responses` values as dict[str, Any].
    errors: dict[int | str, dict[str, Any]] = {"4XX": {"model": ErrorResponse}}
    api = APIRouter(prefix=API_PREFIX, responses=errors)
    api.include_router(health.router)
    for feature in (auth, events, photos, guests, search, gallery, downloads, analytics, ops):
        api.include_router(feature.router)
    app.include_router(api)
    return app
