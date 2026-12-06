from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel

from warehouse_inventory_backend.common.schemas import JsonNumber
from warehouse_inventory_backend.modules.inventory.models import MovementType
from warehouse_inventory_backend.modules.inventory.schemas import StockStatus

Number = Annotated[Decimal, JsonNumber]


class SalesGroupBy(StrEnum):
    DAY = "day"
    WEEK = "week"  # a week is named by its Monday, e.g. 2026-11-30
    MONTH = "month"  # e.g. 2026-12


# One row of each report. The CSV export uses the same fields as its columns.


class InventoryReportRow(BaseModel):
    sku: str
    name: str
    category_name: str
    base_unit: str
    product_status: str
    quantity: Number
    minimum_stock: Number
    stock_status: StockStatus


class MovementReportRow(BaseModel):
    created_at: datetime
    movement_type: MovementType
    reference: str | None  # document code, e.g. GR-000012
    sku: str
    product_name: str
    quantity_in: Number
    quantity_out: Number
    balance_after: Number
    created_by_name: str


class SalesReportRow(BaseModel):
    period: str
    sku: str
    product_name: str
    base_unit: str
    quantity: Number


class ReceiptReportRow(BaseModel):
    receipt_date: date
    code: str
    supplier_name: str
    line_count: int
    total_quantity: Number
    total_amount: Number
