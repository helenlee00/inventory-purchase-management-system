from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from warehouse_inventory_backend.common.schemas import JsonNumber
from warehouse_inventory_backend.modules.goods_receipts.models import ReceiptStatus

ReceivedQuantity = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=3)]
UnitPrice = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Number = Annotated[Decimal, JsonNumber]


def _blank_to_none(value: object) -> object:
    """Forms often send "" for an empty note; store it as null."""
    return None if isinstance(value, str) and not value.strip() else value


class ReceiptLineIn(BaseModel):
    product_id: int = Field(gt=0)
    quantity: ReceivedQuantity
    unit_price: UnitPrice
    note: Note | None = None

    _blank_note = field_validator("note", mode="before")(_blank_to_none)


class GoodsReceiptCreate(BaseModel):
    supplier_id: int = Field(gt=0)
    receipt_date: date | None = Field(default=None, description="Defaults to today")
    note: Note | None = None
    lines: list[ReceiptLineIn] = Field(min_length=1)  # BR-07: at least one line

    _blank_note = field_validator("note", mode="before")(_blank_to_none)


class GoodsReceiptUpdate(BaseModel):
    """PATCH a DRAFT receipt. `null` supplier_id / receipt_date / lines means "no change";
    `null` (or "") note clears it. Sending `lines` replaces all lines."""

    supplier_id: int | None = Field(default=None, gt=0)
    receipt_date: date | None = None
    note: Note | None = None
    lines: list[ReceiptLineIn] | None = Field(default=None, min_length=1)

    _blank_note = field_validator("note", mode="before")(_blank_to_none)


class ReceiptLineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    sku: str
    product_name: str
    base_unit: str
    quantity: Number
    unit_price: Number
    line_total: Number
    note: str | None


class GoodsReceiptRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    supplier_id: int
    supplier_name: str
    warehouse_id: int
    receipt_date: date
    note: str | None
    status: ReceiptStatus
    total_amount: Number
    created_by: int
    created_by_name: str
    confirmed_by: int | None
    confirmed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    lines: list[ReceiptLineRead]
