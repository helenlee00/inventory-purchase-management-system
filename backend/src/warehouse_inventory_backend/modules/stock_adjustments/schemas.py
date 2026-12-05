from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from warehouse_inventory_backend.common.schemas import JsonNumber

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Number = Annotated[Decimal, JsonNumber]


class StockAdjustmentCreate(BaseModel):
    count_id: int = Field(gt=0, description="A completed stock count with differences")
    reason: Reason = Field(description="Why stock differs, e.g. damaged goods found (BR-04)")
    adjustment_date: date | None = Field(default=None, description="Defaults to today")


class AdjustmentLineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    sku: str
    product_name: str
    base_unit: str
    quantity_before: Number
    quantity_change: Number
    quantity_after: Number


class StockAdjustmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    count_id: int
    count_code: str
    warehouse_id: int
    adjustment_date: date
    reason: str
    created_by: int
    created_by_name: str
    created_at: datetime
    lines: list[AdjustmentLineRead]
