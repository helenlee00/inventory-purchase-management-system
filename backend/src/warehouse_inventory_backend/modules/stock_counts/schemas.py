from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from warehouse_inventory_backend.common.schemas import JsonNumber
from warehouse_inventory_backend.modules.stock_counts.models import CountStatus

CountedQuantity = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=3)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Number = Annotated[Decimal, JsonNumber]


def _blank_to_none(value: object) -> object:
    """Forms often send "" for an empty note; store it as null."""
    return None if isinstance(value, str) and not value.strip() else value


class StockCountCreate(BaseModel):
    count_date: date | None = Field(default=None, description="Defaults to today")
    note: Note | None = None
    product_ids: list[int] | None = Field(
        default=None,
        min_length=1,
        description="Products to count. Leave out to count every active product "
        "and every product that still has stock.",
    )

    _blank_note = field_validator("note", mode="before")(_blank_to_none)


class CountLineIn(BaseModel):
    product_id: int = Field(gt=0)
    counted_quantity: CountedQuantity | None = Field(description="null = not counted yet")


class StockCountUpdate(BaseModel):
    """PATCH a DRAFT count. `null` count_date means "no change"; `null` (or "") note
    clears it. `lines` only changes the products it lists - send what was counted
    since the last save."""

    count_date: date | None = None
    note: Note | None = None
    lines: list[CountLineIn] | None = None

    _blank_note = field_validator("note", mode="before")(_blank_to_none)


class CountLineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    sku: str
    product_name: str
    base_unit: str
    system_quantity: Number
    counted_quantity: Number | None
    variance: Number | None


class AttachmentRead(BaseModel):
    """A photo attached to a count. The image itself:
    GET /stock-counts/{count_id}/attachments/{id}."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    file_name: str
    content_type: str
    size_bytes: int
    caption: str | None
    uploaded_by: int
    uploaded_by_name: str
    created_at: datetime


class StockCountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    warehouse_id: int
    count_date: date
    note: str | None
    status: CountStatus
    counted_lines: int
    variance_lines: int
    created_by: int
    created_by_name: str
    completed_by: int | None
    completed_at: datetime | None
    adjustment_id: int | None
    created_at: datetime
    updated_at: datetime
    lines: list[CountLineRead]
    attachments: list[AttachmentRead]
