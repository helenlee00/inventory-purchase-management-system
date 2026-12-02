from fastapi import APIRouter

from warehouse_inventory_backend.common.schemas import ErrorResponse
from warehouse_inventory_backend.modules.health.router import router as health_router

# Every v1 endpoint documents the shared error shape in OpenAPI.
api_router = APIRouter(
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    }
)

# Register each feature module's router here.
api_router.include_router(health_router)
