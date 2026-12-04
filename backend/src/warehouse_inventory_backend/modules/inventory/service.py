from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Select, and_, case, func, or_, select
from sqlalchemy.orm import Session

from warehouse_inventory_backend.common.exceptions import ConflictError, NotFoundError
from warehouse_inventory_backend.common.models import RecordStatus
from warehouse_inventory_backend.common.schemas import PageParams, SortOrder
from warehouse_inventory_backend.modules.inventory.models import (
    InventoryBalance,
    MovementType,
    StockMovement,
)
from warehouse_inventory_backend.modules.inventory.schemas import InventorySortField, StockStatus
from warehouse_inventory_backend.modules.products.models import Product
from warehouse_inventory_backend.modules.warehouses.service import get_default_warehouse


class InsufficientStockError(ConflictError):
    code = "INSUFFICIENT_STOCK"
    message = "Not enough stock"


def apply_stock_change(
    db: Session,
    *,
    product_id: int,
    warehouse_id: int,
    quantity_change: Decimal,
    movement_type: MovementType,
    created_by: int,
    document_id: int | None = None,
    note: str | None = None,
) -> StockMovement:
    """The only way stock may change (BR-01): adds `quantity_change` (negative takes
    stock out) and records the movement.

    It does NOT commit. The caller (receipt, issue, adjustment) commits once every line
    of its document is applied, so a failure on any line rolls them all back (NFR-020).
    """
    if quantity_change == 0:
        raise ValueError("quantity_change must not be zero")
    if (movement_type == MovementType.RECEIPT and quantity_change < 0) or (
        movement_type == MovementType.ISSUE and quantity_change > 0
    ):
        raise ValueError("A receipt must add stock and an issue must remove it")

    # Lock the product row until commit, so two requests changing the same product run
    # one after the other and neither works from an outdated quantity.
    # (SQLite, used by the tests, simply ignores FOR UPDATE.)
    locked = db.scalar(select(Product.id).where(Product.id == product_id).with_for_update())
    if locked is None:
        raise NotFoundError("Product not found", details={"id": product_id})

    # populate_existing: always read the quantity from the database, never a cached copy.
    balance = db.get(InventoryBalance, (product_id, warehouse_id), populate_existing=True)
    if balance is None:  # first time this product enters this warehouse
        balance = InventoryBalance(
            product_id=product_id, warehouse_id=warehouse_id, quantity=Decimal(0)
        )
        db.add(balance)

    new_quantity = balance.quantity + quantity_change
    if new_quantity < 0:  # BR-03: never issue more than what is in stock
        raise InsufficientStockError(
            details={
                "product_id": product_id,
                "available": float(balance.quantity),
                "requested": float(-quantity_change),
            }
        )

    balance.quantity = new_quantity
    movement = StockMovement(
        product_id=product_id,
        warehouse_id=warehouse_id,
        movement_type=movement_type,
        quantity_change=quantity_change,
        balance_after=new_quantity,
        document_id=document_id,
        note=note,
        created_by=created_by,
    )
    db.add(movement)
    # Write now (still inside the transaction): if the same product appears again on
    # the next line of the document, it must see this new quantity.
    db.flush()
    return movement


def _inventory_query(db: Session) -> tuple[Select[Any], Any, Any]:
    """Every product with its stock in the default warehouse. Products that never had
    stock have no balance row: the outer join gives them quantity 0."""
    warehouse = get_default_warehouse(db)
    quantity = func.coalesce(InventoryBalance.quantity, 0)
    stock_status = case(
        (quantity <= 0, StockStatus.OUT_OF_STOCK.value),
        (quantity < Product.minimum_stock, StockStatus.LOW_STOCK.value),
        else_=StockStatus.IN_STOCK.value,
    )
    stmt = select(
        Product, quantity.label("quantity"), stock_status.label("stock_status")
    ).outerjoin(
        InventoryBalance,
        and_(
            InventoryBalance.product_id == Product.id,
            InventoryBalance.warehouse_id == warehouse.id,
        ),
    )
    return stmt, quantity, stock_status


def _to_item(product: Product, quantity: Decimal, stock_status: str) -> dict[str, Any]:
    return {
        "product_id": product.id,
        "sku": product.sku,
        "name": product.name,
        "category_id": product.category_id,
        "category_name": product.category_name,
        "base_unit": product.base_unit,
        "product_status": product.status,
        "minimum_stock": product.minimum_stock,
        "quantity": quantity,
        "stock_status": stock_status,
    }


def list_inventory(
    db: Session,
    params: PageParams,
    search: str | None,
    category_id: int | None,
    stock_status: StockStatus | None,
    product_status: RecordStatus | None,
    sort_by: InventorySortField,
    sort_order: SortOrder,
) -> tuple[list[dict[str, Any]], int]:
    stmt, quantity, status_column = _inventory_query(db)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(Product.sku.ilike(pattern), Product.name.ilike(pattern)))
    if category_id is not None:
        stmt = stmt.where(Product.category_id == category_id)
    if stock_status:
        stmt = stmt.where(status_column == stock_status)
    if product_status:
        stmt = stmt.where(Product.status == product_status)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    column = {"sku": Product.sku, "name": Product.name, "quantity": quantity}[sort_by]
    order = column.desc() if sort_order is SortOrder.DESC else column.asc()
    stmt = stmt.order_by(order, Product.id).offset(params.offset).limit(params.limit)
    return [_to_item(*row) for row in db.execute(stmt)], total


def get_inventory_item(db: Session, product_id: int) -> dict[str, Any]:
    stmt, _, _ = _inventory_query(db)
    row = db.execute(stmt.where(Product.id == product_id)).first()
    if row is None:
        raise NotFoundError("Product not found", details={"id": product_id})
    return _to_item(*row)


def list_movements(
    db: Session,
    params: PageParams,
    product_id: int | None,
    movement_type: MovementType | None,
    date_from: datetime | None,
    date_to: datetime | None,
) -> tuple[list[StockMovement], int]:
    stmt = select(StockMovement)
    if product_id is not None:
        stmt = stmt.where(StockMovement.product_id == product_id)
    if movement_type:
        stmt = stmt.where(StockMovement.movement_type == movement_type)
    if date_from:
        stmt = stmt.where(StockMovement.created_at >= date_from)
    if date_to:
        stmt = stmt.where(StockMovement.created_at < date_to)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    # Newest first; ids grow with time, and lines of one document keep their order.
    stmt = stmt.order_by(StockMovement.id.desc()).offset(params.offset).limit(params.limit)
    return list(db.scalars(stmt)), total
