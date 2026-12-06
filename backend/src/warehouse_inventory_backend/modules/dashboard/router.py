from fastapi import APIRouter, Depends

from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.auth.dependencies import require_permission
from warehouse_inventory_backend.modules.dashboard import service
from warehouse_inventory_backend.modules.dashboard.schemas import DashboardSummary

# The dashboard shows stock, so it needs INVENTORY_VIEW (WH and MGR).
router = APIRouter(
    prefix="/dashboard",
    tags=["dashboard"],
    dependencies=[Depends(require_permission("INVENTORY_VIEW"))],
)


@router.get("/summary", response_model=DashboardSummary, summary="Home page figures")
def get_summary(db: DbSession) -> DashboardSummary:
    return DashboardSummary.model_validate(service.get_summary(db), from_attributes=True)
