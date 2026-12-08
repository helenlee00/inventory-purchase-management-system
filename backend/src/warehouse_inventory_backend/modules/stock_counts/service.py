from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import func, or_, select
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
from warehouse_inventory_backend.modules.inventory.models import InventoryBalance
from warehouse_inventory_backend.modules.products.models import Product
from warehouse_inventory_backend.modules.stock_counts.models import (
    CountStatus,
    StockCount,
    StockCountLine,
)
from warehouse_inventory_backend.modules.stock_counts.schemas import (
    StockCountCreate,
    StockCountUpdate,
)
from warehouse_inventory_backend.modules.warehouses.service import get_default_warehouse


class CountNotDraftError(ConflictError):
    code = "COUNT_NOT_DRAFT"
    message = "Only a draft count can be changed"


def _check_count_date(value: date) -> date:
    if value > date.today():
        raise BadRequestError("Count date cannot be in the future", details={"field": "count_date"})
    return value


def _system_quantities(
    db: Session, warehouse_id: int, product_ids: list[int]
) -> dict[int, Decimal]:
    """Current stock of the given products. A product with no balance row has 0."""
    rows = db.execute(
        select(InventoryBalance.product_id, InventoryBalance.quantity).where(
            InventoryBalance.warehouse_id == warehouse_id,
            InventoryBalance.product_id.in_(product_ids),
        )
    )
    return {product_id: quantity for product_id, quantity in rows}


def _products_to_count(db: Session, warehouse_id: int) -> list[Product]:
    """Every active product, plus inactive products that still have stock."""
    with_stock = select(InventoryBalance.product_id).where(
        InventoryBalance.warehouse_id == warehouse_id, InventoryBalance.quantity != 0
    )
    stmt = select(Product).where(
        or_(Product.status == RecordStatus.ACTIVE, Product.id.in_(with_stock))
    )
    return list(db.scalars(stmt.order_by(Product.sku)).unique())


def _chosen_products(db: Session, product_ids: list[int]) -> list[Product]:
    products: list[Product] = []
    for index, product_id in enumerate(product_ids):
        field = f"product_ids.{index}"
        if product_id in product_ids[:index]:
            raise BadRequestError("This product is listed twice", details={"field": field})
        product = db.get(Product, product_id)
        if product is None:
            raise BadRequestError("Product does not exist", details={"field": field})
        products.append(product)
    return products


def _lock_draft(db: Session, count_id: int) -> StockCount:
    """Lock the count until commit, then check it is still a draft."""
    locked = db.scalar(select(StockCount.id).where(StockCount.id == count_id).with_for_update())
    if locked is None:
        raise NotFoundError("Stock count not found", details={"id": count_id})
    count = db.get(StockCount, count_id, populate_existing=True)
    if count.status != CountStatus.DRAFT:
        raise CountNotDraftError(details={"status": count.status})
    return count


def list_counts(
    db: Session,
    params: PageParams,
    product_id: int | None,
    status: CountStatus | None,
    adjusted: bool | None,
    date_from: date | None,
    date_to: date | None,
) -> tuple[list[StockCount], int]:
    """Newest first. `adjusted=false` with `status=COMPLETED` lists the counts that
    still wait for a stock adjustment."""
    stmt = select(StockCount)
    if product_id is not None:
        stmt = stmt.where(StockCount.lines.any(StockCountLine.product_id == product_id))
    if status:
        stmt = stmt.where(StockCount.status == status)
    if adjusted is not None:
        has_adjustment = StockCount.adjustment.has()
        stmt = stmt.where(has_adjustment if adjusted else ~has_adjustment)
    if date_from:
        stmt = stmt.where(StockCount.count_date >= date_from)
    if date_to:
        stmt = stmt.where(StockCount.count_date <= date_to)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = (
        stmt.order_by(StockCount.count_date.desc(), StockCount.id.desc())
        .offset(params.offset)
        .limit(params.limit)
    )
    return list(db.scalars(stmt).unique()), total


def get_count(db: Session, count_id: int) -> StockCount:
    count = db.get(StockCount, count_id)
    if count is None:
        raise NotFoundError("Stock count not found", details={"id": count_id})
    return count


def create_count(db: Session, data: StockCountCreate, user_id: int) -> StockCount:
    """Start a count: one line per product, with its current system quantity and
    no counted quantity yet."""
    warehouse = get_default_warehouse(db)
    if data.product_ids:
        products = _chosen_products(db, data.product_ids)
    else:
        products = _products_to_count(db, warehouse.id)
    if not products:
        raise BadRequestError("There are no products to count")

    quantities = _system_quantities(db, warehouse.id, [product.id for product in products])
    count = StockCount(
        warehouse_id=warehouse.id,
        count_date=_check_count_date(data.count_date or date.today()),
        note=data.note,
        created_by=user_id,
        lines=[
            StockCountLine(product=product, system_quantity=quantities.get(product.id, Decimal(0)))
            for product in products
        ],
    )
    db.add(count)
    record_audit(db, AuditAction.CREATE, count)
    db.commit()
    return count


def update_count(db: Session, count_id: int, data: StockCountUpdate) -> StockCount:
    count = _lock_draft(db, count_id)
    changes = data.model_dump(exclude_unset=True)

    if changes.get("count_date") is not None:
        count.count_date = _check_count_date(changes["count_date"])
    if "note" in changes:
        count.note = data.note
    lines_by_product = {line.product_id: line for line in count.lines}
    for index, item in enumerate(data.lines or []):
        line = lines_by_product.pop(item.product_id, None)  # pop: listed twice -> error
        if line is None:
            raise BadRequestError(
                "This product is not on the count, or is listed twice",
                details={"field": f"lines.{index}.product_id"},
            )
        line.counted_quantity = item.counted_quantity
    record_audit(db, AuditAction.UPDATE, count)
    db.commit()
    return count


def complete_count(db: Session, count_id: int, user_id: int) -> StockCount:
    """Submit the count. Every product must be counted. Stock does NOT change: the
    differences are corrected by a stock adjustment (BR-04)."""
    count = _lock_draft(db, count_id)
    missing = [line for line in count.lines if line.counted_quantity is None]
    if missing:
        raise BadRequestError(
            f"{len(missing)} product(s) not counted yet: "
            + ", ".join(line.sku for line in missing[:5]),
            details={"product_ids": [line.product_id for line in missing]},
        )

    # Save the system quantity of this moment, so receipts and issues confirmed
    # while people were counting are included in the comparison.
    product_ids = [line.product_id for line in count.lines]
    quantities = _system_quantities(db, count.warehouse_id, product_ids)
    variances = {}  # for the audit log
    for line in count.lines:
        line.system_quantity = quantities.get(line.product_id, Decimal(0))
        if line.variance:
            variances[f"count.{line.sku}"] = {
                "old": line.system_quantity,
                "new": line.counted_quantity,
            }

    count.status = CountStatus.COMPLETED
    count.completed_by = user_id
    count.completed_at = datetime.now(UTC)
    record_audit(db, AuditAction.COMPLETE, count, extra_changes=variances)
    db.commit()
    return count


def cancel_count(db: Session, count_id: int) -> StockCount:
    """Drop a draft. It is kept (not deleted) so the history stays complete."""
    count = _lock_draft(db, count_id)
    count.status = CountStatus.CANCELLED
    record_audit(db, AuditAction.CANCEL, count)
    db.commit()
    return count
