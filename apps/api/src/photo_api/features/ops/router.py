from fastapi import APIRouter

from photo_api.features.ops.schemas import OpsStatus
from photo_api.http.deps import ContainerDep, CurrentUser

router = APIRouter(prefix="/ops", tags=["operations"])


@router.get("/status")
def ops_status(_user: CurrentUser, container: ContainerDep) -> OpsStatus:
    return OpsStatus.model_validate(container.ops.status())
