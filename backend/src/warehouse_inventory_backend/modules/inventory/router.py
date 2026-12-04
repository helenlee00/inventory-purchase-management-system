from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime

from warehouse_inventory_backend.common.models import RecordStatus
from warehouse_inventory_backend.common.schemas import Page, Pagination, SortOrder
from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.auth.dependencies import require_permission
from warehouse_inventory_backend.modules.inventory import service
from warehouse_inventory_backend.modules.inventory.models import MovementType
from warehouse_inventory_backend.modules.inventory.schemas import (
    InventoryItemRead,
    InventorySortField,
    StockMovementRead,
    StockStatus,
)

# Read only: stock changes through receipts, issues and adjustments, never through
# this router (BR-01). WH and MGR have INVENTORY_VIEW; ADM does not.
router = APIRouter(
    prefix="/inventory",
    tags=["inventory"],
    dependencies=[Depends(require_permission("INVENTORY_VIEW"))],
)


@router.get("", response_model=Page[InventoryItemRead], summary="Current stock of every product")
def list_inventory(
    db: DbSession,
    pagination: Pagination,
    search: str | None = None,
    category_id: int | None = None,
    stock_status: StockStatus | None = None,
    product_status: RecordStatus | None = None,
    sort_by: InventorySortField = "name",
    sort_order: SortOrder = SortOrder.ASC,
) -> Page[InventoryItemRead]:
    items, total = service.list_inventory(
        db, pagination, search, category_id, stock_status, product_status, sort_by, sort_order
    )
    return Page[InventoryItemRead].create(items, total, pagination)


# Declared before "/{product_id}" so that "movements" is not read as a product id.
@router.get(
    "/movements",
    response_model=Page[StockMovementRead],
    summary="Stock movement history, newest first",
)
def list_movements(
    db: DbSession,
    pagination: Pagination,
    product_id: int | None = None,
    movement_type: MovementType | None = None,
    date_from: Annotated[
        AwareDatetime | None,
        Query(description="From this moment (inclusive), e.g. 2026-12-01T00:00:00+07:00"),
    ] = None,
    date_to: Annotated[
        AwareDatetime | None,
        Query(description="Up to this moment (exclusive), e.g. 2026-12-02T00:00:00+07:00"),
    ] = None,
) -> Page[StockMovementRead]:
    items, total = service.list_movements(
        db, pagination, product_id, movement_type, date_from, date_to
    )
    return Page[StockMovementRead].create(items, total, pagination)


@router.get(
    "/{product_id}", response_model=InventoryItemRead, summary="Current stock of one product"
)
def get_inventory_item(product_id: int, db: DbSession) -> InventoryItemRead:
    return InventoryItemRead.model_validate(service.get_inventory_item(db, product_id))
