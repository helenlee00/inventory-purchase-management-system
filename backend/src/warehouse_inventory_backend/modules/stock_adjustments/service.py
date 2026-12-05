from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from warehouse_inventory_backend.common.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
)
from warehouse_inventory_backend.common.schemas import PageParams
from warehouse_inventory_backend.modules.audit_logs.models import AuditAction
from warehouse_inventory_backend.modules.audit_logs.service import record_audit
from warehouse_inventory_backend.modules.inventory.models import MovementType
from warehouse_inventory_backend.modules.inventory.service import apply_stock_change
from warehouse_inventory_backend.modules.stock_adjustments.models import (
    StockAdjustment,
    StockAdjustmentLine,
)
from warehouse_inventory_backend.modules.stock_adjustments.schemas import StockAdjustmentCreate
from warehouse_inventory_backend.modules.stock_counts.models import CountStatus, StockCount


class CountAlreadyAdjustedError(ConflictError):
    code = "COUNT_ALREADY_ADJUSTED"
    message = "This count has already been adjusted"


class StockChangedSinceCountError(ConflictError):
    code = "STOCK_CHANGED_SINCE_COUNT"
    message = "Stock changed after the count was submitted - count again before adjusting"


def _lock_count(db: Session, count_id: int) -> StockCount:
    """Lock the count until commit, so the same count cannot be adjusted twice at once."""
    locked = db.scalar(select(StockCount.id).where(StockCount.id == count_id).with_for_update())
    if locked is None:
        raise BadRequestError("Stock count does not exist", details={"field": "count_id"})
    count = db.get(StockCount, count_id, populate_existing=True)
    if count.status != CountStatus.COMPLETED:
        raise BadRequestError(
            "Only a completed count can be adjusted", details={"field": "count_id"}
        )
    if db.scalar(select(StockAdjustment.id).where(StockAdjustment.count_id == count_id)):
        raise CountAlreadyAdjustedError(details={"field": "count_id"})
    return count


def list_adjustments(
    db: Session,
    params: PageParams,
    product_id: int | None,
    count_id: int | None,
    date_from: date | None,
    date_to: date | None,
) -> tuple[list[StockAdjustment], int]:
    """Newest first."""
    stmt = select(StockAdjustment)
    if product_id is not None:
        stmt = stmt.where(StockAdjustment.lines.any(StockAdjustmentLine.product_id == product_id))
    if count_id is not None:
        stmt = stmt.where(StockAdjustment.count_id == count_id)
    if date_from:
        stmt = stmt.where(StockAdjustment.adjustment_date >= date_from)
    if date_to:
        stmt = stmt.where(StockAdjustment.adjustment_date <= date_to)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = (
        stmt.order_by(StockAdjustment.adjustment_date.desc(), StockAdjustment.id.desc())
        .offset(params.offset)
        .limit(params.limit)
    )
    return list(db.scalars(stmt).unique()), total


def get_adjustment(db: Session, adjustment_id: int) -> StockAdjustment:
    adjustment = db.get(StockAdjustment, adjustment_id)
    if adjustment is None:
        raise NotFoundError("Stock adjustment not found", details={"id": adjustment_id})
    return adjustment


def create_adjustment(db: Session, data: StockAdjustmentCreate, user_id: int) -> StockAdjustment:
    """Set stock to the counted quantity of every product whose count differed.

    Everything happens in one transaction (NFR-020): the adjustment, its lines,
    the stock changes, the movements and the audit entry - or nothing at all.
    """
    adjustment_date = data.adjustment_date or date.today()
    if adjustment_date > date.today():
        raise BadRequestError(
            "Adjustment date cannot be in the future", details={"field": "adjustment_date"}
        )
    count = _lock_count(db, data.count_id)
    to_adjust = [line for line in count.lines if line.variance]
    if not to_adjust:
        raise BadRequestError(
            "The count found no differences: nothing to adjust", details={"field": "count_id"}
        )

    adjustment = StockAdjustment(
        count=count,
        warehouse_id=count.warehouse_id,
        adjustment_date=adjustment_date,
        reason=data.reason,
        created_by=user_id,
    )
    db.add(adjustment)
    db.flush()  # the movements below need the adjustment id

    stock = {}  # stock before/after of every product, for the audit log
    for count_line in to_adjust:
        movement = apply_stock_change(
            db,
            product_id=count_line.product_id,
            warehouse_id=count.warehouse_id,
            quantity_change=count_line.variance,
            movement_type=MovementType.ADJUSTMENT,
            created_by=user_id,
            document_id=adjustment.id,
            note=f"{adjustment.code}: {data.reason}",
        )
        before = movement.balance_after - movement.quantity_change
        # The count compared with the stock of that moment. If stock moved since
        # then, the difference is no longer right: refuse and roll everything back.
        if before != count_line.system_quantity:
            raise StockChangedSinceCountError(
                details={
                    "product_id": count_line.product_id,
                    "sku": count_line.sku,
                    "counted_against": float(count_line.system_quantity),
                    "current": float(before),
                }
            )
        adjustment.lines.append(
            StockAdjustmentLine(
                product_id=count_line.product_id,
                quantity_before=before,
                quantity_change=movement.quantity_change,
                quantity_after=movement.balance_after,
            )
        )
        stock[f"stock.{count_line.sku}"] = {"old": before, "new": movement.balance_after}

    record_audit(db, AuditAction.CREATE, adjustment, reason=data.reason, extra_changes=stock)
    db.commit()
    return adjustment
