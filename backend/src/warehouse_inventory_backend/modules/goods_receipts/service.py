from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from warehouse_inventory_backend.common.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
)
from warehouse_inventory_backend.common.models import RecordStatus
from warehouse_inventory_backend.common.schemas import PageParams
from warehouse_inventory_backend.modules.audit_logs.models import AuditAction
from warehouse_inventory_backend.modules.audit_logs.service import record_audit
from warehouse_inventory_backend.modules.goods_receipts.models import (
    GoodsReceipt,
    GoodsReceiptLine,
    ReceiptStatus,
)
from warehouse_inventory_backend.modules.goods_receipts.schemas import (
    GoodsReceiptCreate,
    GoodsReceiptUpdate,
    ReceiptLineIn,
)
from warehouse_inventory_backend.modules.inventory.models import MovementType
from warehouse_inventory_backend.modules.inventory.service import apply_stock_change
from warehouse_inventory_backend.modules.products.models import Product
from warehouse_inventory_backend.modules.suppliers.models import Supplier
from warehouse_inventory_backend.modules.warehouses.service import get_default_warehouse


class ReceiptNotDraftError(ConflictError):
    code = "RECEIPT_NOT_DRAFT"
    message = "Only a draft receipt can be changed"


def _get_usable_supplier(db: Session, supplier_id: int) -> Supplier:
    supplier = db.get(Supplier, supplier_id)
    if supplier is None:
        raise BadRequestError("Supplier does not exist", details={"field": "supplier_id"})
    if supplier.status != RecordStatus.ACTIVE:
        raise BadRequestError("Supplier is inactive", details={"field": "supplier_id"})
    return supplier


def _check_receipt_date(value: date) -> date:
    if value > date.today():
        raise BadRequestError(
            "Receipt date cannot be in the future", details={"field": "receipt_date"}
        )
    return value


def _check_product(product: Product | None, index: int) -> Product:
    field = f"lines.{index}.product_id"  # same path style as 422 errors
    if product is None:
        raise BadRequestError("Product does not exist", details={"field": field})
    if product.status != RecordStatus.ACTIVE:
        raise BadRequestError("Product is inactive", details={"field": field})
    return product


def _build_lines(db: Session, lines: list[ReceiptLineIn]) -> list[GoodsReceiptLine]:
    seen: set[int] = set()
    result = []
    for index, line in enumerate(lines):
        if line.product_id in seen:
            raise BadRequestError(
                "This product is already on another line",
                details={"field": f"lines.{index}.product_id"},
            )
        seen.add(line.product_id)
        result.append(
            GoodsReceiptLine(
                product=_check_product(db.get(Product, line.product_id), index),
                quantity=line.quantity,
                unit_price=line.unit_price,
                note=line.note,
            )
        )
    return result


def _lock_draft(db: Session, receipt_id: int) -> GoodsReceipt:
    """Lock the receipt until commit, then check it is still a draft. Two clicks on
    "Confirm" at the same time run one after the other: the second one gets 409."""
    locked = db.scalar(
        select(GoodsReceipt.id).where(GoodsReceipt.id == receipt_id).with_for_update()
    )
    if locked is None:
        raise NotFoundError("Goods receipt not found", details={"id": receipt_id})
    receipt = db.get(GoodsReceipt, receipt_id, populate_existing=True)
    if receipt.status != ReceiptStatus.DRAFT:
        raise ReceiptNotDraftError(details={"status": receipt.status})
    return receipt


def list_receipts(
    db: Session,
    params: PageParams,
    supplier_id: int | None,
    product_id: int | None,
    status: ReceiptStatus | None,
    date_from: date | None,
    date_to: date | None,
) -> tuple[list[GoodsReceipt], int]:
    """Search by date, supplier and product (FR-041), newest first."""
    stmt = select(GoodsReceipt)
    if supplier_id is not None:
        stmt = stmt.where(GoodsReceipt.supplier_id == supplier_id)
    if product_id is not None:
        stmt = stmt.where(GoodsReceipt.lines.any(GoodsReceiptLine.product_id == product_id))
    if status:
        stmt = stmt.where(GoodsReceipt.status == status)
    if date_from:
        stmt = stmt.where(GoodsReceipt.receipt_date >= date_from)
    if date_to:
        stmt = stmt.where(GoodsReceipt.receipt_date <= date_to)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = (
        stmt.order_by(GoodsReceipt.receipt_date.desc(), GoodsReceipt.id.desc())
        .offset(params.offset)
        .limit(params.limit)
    )
    return list(db.scalars(stmt).unique()), total


def get_receipt(db: Session, receipt_id: int) -> GoodsReceipt:
    receipt = db.get(GoodsReceipt, receipt_id)
    if receipt is None:
        raise NotFoundError("Goods receipt not found", details={"id": receipt_id})
    return receipt


def create_receipt(db: Session, data: GoodsReceiptCreate, user_id: int) -> GoodsReceipt:
    """Save a DRAFT. Stock does not change until the receipt is confirmed."""
    receipt = GoodsReceipt(
        supplier=_get_usable_supplier(db, data.supplier_id),
        warehouse_id=get_default_warehouse(db).id,
        receipt_date=_check_receipt_date(data.receipt_date or date.today()),
        note=data.note,
        created_by=user_id,
        lines=_build_lines(db, data.lines),
    )
    db.add(receipt)
    record_audit(db, AuditAction.CREATE, receipt)
    db.commit()
    return receipt


def update_receipt(db: Session, receipt_id: int, data: GoodsReceiptUpdate) -> GoodsReceipt:
    receipt = _lock_draft(db, receipt_id)
    changes = data.model_dump(exclude_unset=True)

    if changes.get("supplier_id") is not None:
        receipt.supplier = _get_usable_supplier(db, changes["supplier_id"])
    if changes.get("receipt_date") is not None:
        receipt.receipt_date = _check_receipt_date(changes["receipt_date"])
    if "note" in changes:
        receipt.note = data.note
    if data.lines is not None:
        receipt.lines = _build_lines(db, data.lines)  # old lines are deleted
    record_audit(db, AuditAction.UPDATE, receipt)
    db.commit()
    return receipt


def confirm_receipt(db: Session, receipt_id: int, user_id: int) -> GoodsReceipt:
    """Add every line to stock and lock the receipt, all in one transaction (NFR-020)."""
    receipt = _lock_draft(db, receipt_id)
    # The supplier or a product may have been deactivated since the draft was saved.
    _get_usable_supplier(db, receipt.supplier_id)
    stock = {}  # stock before/after of every product, for the audit log
    for index, line in enumerate(receipt.lines):
        _check_product(line.product, index)
        movement = apply_stock_change(
            db,
            product_id=line.product_id,
            warehouse_id=receipt.warehouse_id,
            quantity_change=line.quantity,
            movement_type=MovementType.RECEIPT,
            created_by=user_id,
            document_id=receipt.id,
            note=receipt.code,
        )
        stock[f"stock.{line.sku}"] = {
            "old": movement.balance_after - movement.quantity_change,
            "new": movement.balance_after,
        }

    receipt.status = ReceiptStatus.CONFIRMED
    receipt.confirmed_by = user_id
    receipt.confirmed_at = datetime.now(UTC)
    record_audit(db, AuditAction.CONFIRM, receipt, extra_changes=stock)
    db.commit()
    return receipt


def cancel_receipt(db: Session, receipt_id: int) -> GoodsReceipt:
    """Drop a draft. It is kept (not deleted) so the history stays complete."""
    receipt = _lock_draft(db, receipt_id)
    receipt.status = ReceiptStatus.CANCELLED
    record_audit(db, AuditAction.CANCEL, receipt)
    db.commit()
    return receipt
