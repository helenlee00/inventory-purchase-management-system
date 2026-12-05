from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, status

from warehouse_inventory_backend.common.schemas import Page, Pagination
from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.auth.dependencies import require_permission
from warehouse_inventory_backend.modules.stock_counts import service
from warehouse_inventory_backend.modules.stock_counts.models import CountStatus
from warehouse_inventory_backend.modules.stock_counts.schemas import (
    StockCountCreate,
    StockCountRead,
    StockCountUpdate,
)
from warehouse_inventory_backend.modules.users.models import User

# Reading needs INVENTORY_VIEW (WH and MGR: the manager adjusts stock from counts).
# Creating, counting, submitting and cancelling need STOCK_COUNT_MANAGE (WH).
router = APIRouter(
    prefix="/stock-counts",
    tags=["stock-counts"],
    dependencies=[Depends(require_permission("INVENTORY_VIEW"))],
)
CountManager = Annotated[User, Depends(require_permission("STOCK_COUNT_MANAGE"))]


@router.get("", response_model=Page[StockCountRead], summary="List stock counts")
def list_counts(
    db: DbSession,
    pagination: Pagination,
    product_id: int | None = None,
    status: CountStatus | None = None,
    adjusted: bool | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> Page[StockCountRead]:
    items, total = service.list_counts(
        db, pagination, product_id, status, adjusted, date_from, date_to
    )
    return Page[StockCountRead].create(items, total, pagination)


@router.get("/{count_id}", response_model=StockCountRead, summary="Get one stock count")
def get_count(count_id: int, db: DbSession) -> StockCountRead:
    return StockCountRead.model_validate(service.get_count(db, count_id))


@router.post(
    "",
    response_model=StockCountRead,
    status_code=status.HTTP_201_CREATED,
    summary="Start a count (one line per product, nothing counted yet)",
)
def create_count(data: StockCountCreate, db: DbSession, user: CountManager) -> StockCountRead:
    return StockCountRead.model_validate(service.create_count(db, data, user.id))


@router.patch(
    "/{count_id}",
    response_model=StockCountRead,
    summary="Save counted quantities of a draft count",
)
def update_count(
    count_id: int, data: StockCountUpdate, db: DbSession, _: CountManager
) -> StockCountRead:
    return StockCountRead.model_validate(service.update_count(db, count_id, data))


@router.post(
    "/{count_id}/complete",
    response_model=StockCountRead,
    summary="Submit the count (stock does not change)",
)
def complete_count(count_id: int, db: DbSession, user: CountManager) -> StockCountRead:
    return StockCountRead.model_validate(service.complete_count(db, count_id, user.id))


@router.post(
    "/{count_id}/cancel",
    response_model=StockCountRead,
    summary="Cancel a draft count",
)
def cancel_count(count_id: int, db: DbSession, _: CountManager) -> StockCountRead:
    return StockCountRead.model_validate(service.cancel_count(db, count_id))
