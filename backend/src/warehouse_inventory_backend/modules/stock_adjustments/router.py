from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, status

from warehouse_inventory_backend.common.schemas import Page, Pagination
from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.auth.dependencies import require_permission
from warehouse_inventory_backend.modules.stock_adjustments import service
from warehouse_inventory_backend.modules.stock_adjustments.schemas import (
    StockAdjustmentCreate,
    StockAdjustmentRead,
)
from warehouse_inventory_backend.modules.users.models import User

# Reading needs INVENTORY_VIEW (WH and MGR). Adjusting needs STOCK_ADJUST, which only
# MGR has by default (FR-055). Adjustments can never be edited or deleted.
router = APIRouter(
    prefix="/stock-adjustments",
    tags=["stock-adjustments"],
    dependencies=[Depends(require_permission("INVENTORY_VIEW"))],
)
Adjuster = Annotated[User, Depends(require_permission("STOCK_ADJUST"))]


@router.get("", response_model=Page[StockAdjustmentRead], summary="List stock adjustments")
def list_adjustments(
    db: DbSession,
    pagination: Pagination,
    product_id: int | None = None,
    count_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> Page[StockAdjustmentRead]:
    items, total = service.list_adjustments(
        db, pagination, product_id, count_id, date_from, date_to
    )
    return Page[StockAdjustmentRead].create(items, total, pagination)


@router.get(
    "/{adjustment_id}", response_model=StockAdjustmentRead, summary="Get one stock adjustment"
)
def get_adjustment(adjustment_id: int, db: DbSession) -> StockAdjustmentRead:
    return StockAdjustmentRead.model_validate(service.get_adjustment(db, adjustment_id))


@router.post(
    "",
    response_model=StockAdjustmentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Adjust stock to a completed count (applied at once)",
)
def create_adjustment(
    data: StockAdjustmentCreate, db: DbSession, user: Adjuster
) -> StockAdjustmentRead:
    return StockAdjustmentRead.model_validate(service.create_adjustment(db, data, user.id))
