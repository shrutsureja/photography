from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from photo_api.http.deps import ContainerDep

router = APIRouter(tags=["operations"])


class Health(BaseModel):
    status: Literal["ok"] = "ok"


@router.get("/ready")
def ready(container: ContainerDep) -> Health:
    """The database and the bucket answer. 503 `not_ready` otherwise."""
    container.readiness.check()
    return Health()


@router.get("/health")
async def health() -> Health:
    """Liveness: the process answers."""
    return Health()
