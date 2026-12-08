from fastapi import APIRouter

from warehouse_inventory_backend.common.schemas import ErrorResponse
from warehouse_inventory_backend.modules.audit_logs.router import router as audit_logs_router
from warehouse_inventory_backend.modules.auth.router import router as auth_router
from warehouse_inventory_backend.modules.categories.router import router as categories_router
from warehouse_inventory_backend.modules.dashboard.router import router as dashboard_router
from warehouse_inventory_backend.modules.goods_receipts.router import (
    router as goods_receipts_router,
)
from warehouse_inventory_backend.modules.health.router import router as health_router
from warehouse_inventory_backend.modules.inventory.router import router as inventory_router
from warehouse_inventory_backend.modules.password_resets.router import (
    public_router as forgot_password_router,
)
from warehouse_inventory_backend.modules.password_resets.router import (
    router as password_resets_router,
)
from warehouse_inventory_backend.modules.products.router import router as products_router
from warehouse_inventory_backend.modules.reports.router import router as reports_router
from warehouse_inventory_backend.modules.stock_adjustments.router import (
    router as stock_adjustments_router,
)
from warehouse_inventory_backend.modules.stock_counts.router import router as stock_counts_router
from warehouse_inventory_backend.modules.stock_issues.router import router as stock_issues_router
from warehouse_inventory_backend.modules.suppliers.router import router as suppliers_router
from warehouse_inventory_backend.modules.users.router import router as users_router
from warehouse_inventory_backend.modules.warehouses.router import router as warehouses_router

# Every v1 endpoint documents the shared error shape in OpenAPI.
api_router = APIRouter(
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    }
)

# Register each feature module's router here.
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(forgot_password_router)
api_router.include_router(users_router)
api_router.include_router(password_resets_router)
api_router.include_router(categories_router)
api_router.include_router(suppliers_router)
api_router.include_router(warehouses_router)
api_router.include_router(products_router)
api_router.include_router(inventory_router)
api_router.include_router(goods_receipts_router)
api_router.include_router(stock_issues_router)
api_router.include_router(audit_logs_router)
api_router.include_router(stock_counts_router)
api_router.include_router(stock_adjustments_router)
api_router.include_router(dashboard_router)
api_router.include_router(reports_router)
