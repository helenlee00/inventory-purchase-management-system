from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict

from warehouse_inventory_backend.common.schemas import JsonNumber
from warehouse_inventory_backend.modules.inventory.models import MovementType

Quantity = Annotated[Decimal, JsonNumber]
InventorySortField = Literal["sku", "name", "quantity"]


class StockStatus(StrEnum):
    """Worked out from quantity and minimum stock; never stored (BR-MD03)."""

    IN_STOCK = "IN_STOCK"
    LOW_STOCK = "LOW_STOCK"  # 0 < quantity < minimum_stock (FR-054)
    OUT_OF_STOCK = "OUT_OF_STOCK"  # quantity == 0


class InventoryItemRead(BaseModel):
    product_id: int
    sku: str
    name: str
    category_id: int
    category_name: str
    base_unit: str
    product_status: str
    minimum_stock: Quantity
    quantity: Quantity
    stock_status: StockStatus


class StockMovementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    sku: str
    product_name: str
    warehouse_id: int
    movement_type: MovementType
    quantity_change: Quantity
    balance_after: Quantity
    document_id: int | None
    note: str | None
    created_by: int
    created_by_name: str
    created_at: datetime
