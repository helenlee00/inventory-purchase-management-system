from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from warehouse_inventory_backend.common.models import RecordStatus
from warehouse_inventory_backend.common.schemas import PageParams, SortOrder
from warehouse_inventory_backend.modules.goods_receipts.models import GoodsReceipt, ReceiptStatus
from warehouse_inventory_backend.modules.goods_receipts.service import list_receipts
from warehouse_inventory_backend.modules.inventory.schemas import StockStatus
from warehouse_inventory_backend.modules.inventory.service import list_inventory, list_movements
from warehouse_inventory_backend.modules.products.models import Product
from warehouse_inventory_backend.modules.stock_counts.models import (
    CountStatus,
    StockCount,
    StockCountLine,
)
from warehouse_inventory_backend.modules.stock_issues.models import (
    IssueStatus,
    IssueType,
    StockIssue,
    StockIssueLine,
)

ALERT_LIMIT = 10
RECENT_LIMIT = 5


def _count(db: Session, model: Any, *conditions: Any) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*conditions)) or 0


def _stock_alerts(db: Session, status: StockStatus) -> tuple[list[dict[str, Any]], int]:
    """Active products with this stock status, lowest quantity first."""
    return list_inventory(
        db,
        PageParams(page=1, limit=ALERT_LIMIT),
        search=None,
        category_id=None,
        stock_status=status,
        product_status=RecordStatus.ACTIVE,
        sort_by="quantity",
        sort_order=SortOrder.ASC,
    )


def get_summary(db: Session) -> dict[str, Any]:
    out_of_stock, out_of_stock_count = _stock_alerts(db, StockStatus.OUT_OF_STOCK)
    low_stock, low_stock_count = _stock_alerts(db, StockStatus.LOW_STOCK)

    today_sales = db.scalar(
        select(func.coalesce(func.sum(StockIssueLine.quantity), 0))
        .join(StockIssue, StockIssue.id == StockIssueLine.issue_id)
        .where(
            StockIssue.status == IssueStatus.CONFIRMED,
            StockIssue.issue_type == IssueType.SALE,
            StockIssue.issue_date == date.today(),
        )
    )
    has_difference = StockCount.lines.any(
        StockCountLine.counted_quantity != StockCountLine.system_quantity
    )
    recent_receipts, _ = list_receipts(
        db, PageParams(page=1, limit=RECENT_LIMIT), None, None, ReceiptStatus.CONFIRMED, None, None
    )
    recent_movements, _ = list_movements(
        db, PageParams(page=1, limit=RECENT_LIMIT), None, None, None, None
    )

    return {
        "active_products": _count(db, Product, Product.status == RecordStatus.ACTIVE),
        "low_stock_count": low_stock_count,
        "out_of_stock_count": out_of_stock_count,
        "today_sales_quantity": Decimal(today_sales),
        "draft_receipts": _count(db, GoodsReceipt, GoodsReceipt.status == ReceiptStatus.DRAFT),
        "draft_issues": _count(db, StockIssue, StockIssue.status == IssueStatus.DRAFT),
        "pending_approval_issues": _count(
            db, StockIssue, StockIssue.status == IssueStatus.PENDING_APPROVAL
        ),
        "counts_awaiting_adjustment": _count(
            db,
            StockCount,
            StockCount.status == CountStatus.COMPLETED,
            ~StockCount.adjustment.has(),
            has_difference,
        ),
        "stock_alerts": (out_of_stock + low_stock)[:ALERT_LIMIT],
        "recent_receipts": recent_receipts,
        "recent_movements": recent_movements,
    }
