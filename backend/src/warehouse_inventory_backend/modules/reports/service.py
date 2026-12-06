from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from warehouse_inventory_backend.common.exceptions import BadRequestError
from warehouse_inventory_backend.common.schemas import PageParams, SortOrder
from warehouse_inventory_backend.modules.goods_receipts.models import ReceiptStatus
from warehouse_inventory_backend.modules.goods_receipts.service import list_receipts
from warehouse_inventory_backend.modules.inventory.models import MovementType
from warehouse_inventory_backend.modules.inventory.schemas import StockStatus
from warehouse_inventory_backend.modules.inventory.service import list_inventory, list_movements
from warehouse_inventory_backend.modules.products.models import Product
from warehouse_inventory_backend.modules.reports.schemas import SalesGroupBy
from warehouse_inventory_backend.modules.stock_issues.models import (
    IssueStatus,
    IssueType,
    StockIssue,
    StockIssueLine,
)

# A report is read in one go (no pages). Above this the filters must be narrowed,
# so one request can never load the whole database (NFR-002: ~10,000 transactions).
MAX_ROWS = 10_000
_ALL_ROWS = PageParams(page=1, limit=MAX_ROWS + 1)  # +1 tells us there are too many


def _check_size(rows: list[Any]) -> list[Any]:
    if len(rows) > MAX_ROWS:
        raise BadRequestError(
            f"The report has more than {MAX_ROWS} rows: narrow the filters (e.g. dates)"
        )
    return rows


def inventory_report(
    db: Session, category_id: int | None, stock_status: StockStatus | None
) -> list[dict[str, Any]]:
    """Stock of every product, by SKU."""
    items, _ = list_inventory(
        db,
        _ALL_ROWS,
        search=None,
        category_id=category_id,
        stock_status=stock_status,
        product_status=None,
        sort_by="sku",
        sort_order=SortOrder.ASC,
    )
    return _check_size(items)


def movement_report(
    db: Session,
    product_id: int | None,
    movement_type: MovementType | None,
    date_from: datetime | None,
    date_to: datetime | None,
) -> list[dict[str, Any]]:
    """Every stock movement, newest first, split into quantity in / out."""
    movements, _ = list_movements(db, _ALL_ROWS, product_id, movement_type, date_from, date_to)
    return [
        {
            "created_at": movement.created_at,
            "movement_type": movement.movement_type,
            "reference": movement.note,
            "sku": movement.sku,
            "product_name": movement.product_name,
            "quantity_in": max(movement.quantity_change, Decimal(0)),
            "quantity_out": max(-movement.quantity_change, Decimal(0)),
            "balance_after": movement.balance_after,
            "created_by_name": movement.created_by_name,
        }
        for movement in _check_size(movements)
    ]


def _period(day: date, group_by: SalesGroupBy) -> str:
    if group_by == SalesGroupBy.WEEK:
        return (day - timedelta(days=day.weekday())).isoformat()  # Monday of that week
    if group_by == SalesGroupBy.MONTH:
        return day.strftime("%Y-%m")
    return day.isoformat()


def sales_report(
    db: Session, group_by: SalesGroupBy, date_from: date | None, date_to: date | None
) -> list[dict[str, Any]]:
    """Quantity sold per product and period, from confirmed SALE issues (BR-06:
    quantities only, no customer). Newest period first."""
    stmt = (
        select(
            StockIssue.issue_date,
            Product.sku,
            Product.name,
            Product.base_unit,
            func.sum(StockIssueLine.quantity),
        )
        .join(StockIssue, StockIssue.id == StockIssueLine.issue_id)
        .join(Product, Product.id == StockIssueLine.product_id)
        .where(StockIssue.status == IssueStatus.CONFIRMED, StockIssue.issue_type == IssueType.SALE)
        .group_by(StockIssue.issue_date, Product.sku, Product.name, Product.base_unit)
    )
    if date_from:
        stmt = stmt.where(StockIssue.issue_date >= date_from)
    if date_to:
        stmt = stmt.where(StockIssue.issue_date <= date_to)

    # The database adds up each day; weeks and months are added up here, because
    # SQLite (tests) and PostgreSQL have different date functions.
    totals: dict[tuple[str, str, str, str], Decimal] = defaultdict(Decimal)
    for issue_date, sku, name, base_unit, quantity in db.execute(stmt):
        totals[(_period(issue_date, group_by), sku, name, base_unit)] += quantity
    rows = [
        {"period": period, "sku": sku, "product_name": name, "base_unit": unit, "quantity": qty}
        for (period, sku, name, unit), qty in totals.items()
    ]
    rows.sort(key=lambda row: row["sku"])
    rows.sort(key=lambda row: row["period"], reverse=True)
    return _check_size(rows)


def receipt_report(
    db: Session, supplier_id: int | None, date_from: date | None, date_to: date | None
) -> list[dict[str, Any]]:
    """Confirmed goods receipts, newest first, with their totals (FR-061)."""
    receipts, _ = list_receipts(
        db, _ALL_ROWS, supplier_id, None, ReceiptStatus.CONFIRMED, date_from, date_to
    )
    return [
        {
            "receipt_date": receipt.receipt_date,
            "code": receipt.code,
            "supplier_name": receipt.supplier_name,
            "line_count": len(receipt.lines),
            "total_quantity": sum((line.quantity for line in receipt.lines), Decimal(0)),
            "total_amount": receipt.total_amount,
        }
        for receipt in _check_size(receipts)
    ]
