from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, status

from warehouse_inventory_backend.common.schemas import Page, Pagination
from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.auth.dependencies import require_permission
from warehouse_inventory_backend.modules.goods_receipts import service
from warehouse_inventory_backend.modules.goods_receipts.models import ReceiptStatus
from warehouse_inventory_backend.modules.goods_receipts.schemas import (
    GoodsReceiptCreate,
    GoodsReceiptRead,
    GoodsReceiptUpdate,
)
from warehouse_inventory_backend.modules.users.models import User

# Reading needs INVENTORY_VIEW (WH and MGR). Creating, editing, confirming and
# cancelling need GOODS_RECEIPT_MANAGE (WH). There is no DELETE (BR-02).
router = APIRouter(
    prefix="/goods-receipts",
    tags=["goods-receipts"],
    dependencies=[Depends(require_permission("INVENTORY_VIEW"))],
)
ReceiptManager = Annotated[User, Depends(require_permission("GOODS_RECEIPT_MANAGE"))]


@router.get("", response_model=Page[GoodsReceiptRead], summary="List goods receipts")
def list_receipts(
    db: DbSession,
    pagination: Pagination,
    supplier_id: int | None = None,
    product_id: int | None = None,
    status: ReceiptStatus | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> Page[GoodsReceiptRead]:
    items, total = service.list_receipts(
        db, pagination, supplier_id, product_id, status, date_from, date_to
    )
    return Page[GoodsReceiptRead].create(items, total, pagination)


@router.get("/{receipt_id}", response_model=GoodsReceiptRead, summary="Get one goods receipt")
def get_receipt(receipt_id: int, db: DbSession) -> GoodsReceiptRead:
    return GoodsReceiptRead.model_validate(service.get_receipt(db, receipt_id))


@router.post(
    "",
    response_model=GoodsReceiptRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a draft receipt (stock does not change yet)",
)
def create_receipt(
    data: GoodsReceiptCreate, db: DbSession, user: ReceiptManager
) -> GoodsReceiptRead:
    return GoodsReceiptRead.model_validate(service.create_receipt(db, data, user.id))


@router.patch("/{receipt_id}", response_model=GoodsReceiptRead, summary="Edit a draft receipt")
def update_receipt(
    receipt_id: int, data: GoodsReceiptUpdate, db: DbSession, _: ReceiptManager
) -> GoodsReceiptRead:
    return GoodsReceiptRead.model_validate(service.update_receipt(db, receipt_id, data))


@router.post(
    "/{receipt_id}/confirm",
    response_model=GoodsReceiptRead,
    summary="Confirm: add every line to stock",
)
def confirm_receipt(receipt_id: int, db: DbSession, user: ReceiptManager) -> GoodsReceiptRead:
    return GoodsReceiptRead.model_validate(service.confirm_receipt(db, receipt_id, user.id))


@router.post(
    "/{receipt_id}/cancel",
    response_model=GoodsReceiptRead,
    summary="Cancel a draft receipt",
)
def cancel_receipt(receipt_id: int, db: DbSession, _: ReceiptManager) -> GoodsReceiptRead:
    return GoodsReceiptRead.model_validate(service.cancel_receipt(db, receipt_id))
