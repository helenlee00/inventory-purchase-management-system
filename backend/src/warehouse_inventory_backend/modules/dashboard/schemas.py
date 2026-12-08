from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel

from warehouse_inventory_backend.common.schemas import JsonNumber
from warehouse_inventory_backend.modules.goods_receipts.schemas import GoodsReceiptRead
from warehouse_inventory_backend.modules.inventory.schemas import (
    InventoryItemRead,
    StockMovementRead,
)


class DashboardSummary(BaseModel):
    """Everything the home page shows, in one request (BR section 8).
    There is no stock value on purpose: valuation is out of the MVP."""

    active_products: int
    low_stock_count: int  # active products with 0 < quantity < minimum stock
    out_of_stock_count: int  # active products with quantity 0
    today_sales_quantity: Annotated[Decimal, JsonNumber]  # confirmed SALE issues of today
    draft_receipts: int
    draft_issues: int
    pending_approval_issues: int  # not sales, waiting for a manager
    counts_awaiting_adjustment: int  # completed counts with differences, not adjusted yet
    stock_alerts: list[InventoryItemRead]  # out of stock first, then low stock (max 10)
    recent_receipts: list[GoodsReceiptRead]  # last 5 confirmed
    recent_movements: list[StockMovementRead]  # last 5
