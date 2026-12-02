from fastapi import APIRouter

from warehouse_inventory_backend import __version__
from warehouse_inventory_backend.modules.health.schemas import HealthResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse, summary="Liveness check")
def get_health() -> HealthResponse:
    return HealthResponse(status="ok", version=__version__)
