from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from warehouse_inventory_backend.common.schemas import JsonNumber
from warehouse_inventory_backend.modules.stock_issues.models import IssueStatus, IssueType

IssuedQuantity = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=3)]
SellingPrice = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
RejectionReason = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)
]
Number = Annotated[Decimal, JsonNumber]


def _blank_to_none(value: object) -> object:
    """Forms often send "" for an empty text field; store it as null."""
    return None if isinstance(value, str) and not value.strip() else value


class IssueLineIn(BaseModel):
    product_id: int = Field(gt=0)
    quantity: IssuedQuantity
    selling_price: SellingPrice | None = Field(default=None, description="Sales only, optional")


class StockIssueCreate(BaseModel):
    issue_type: IssueType
    issue_date: date | None = Field(default=None, description="Defaults to today")
    reason: Reason | None = Field(default=None, description="Required unless issue_type is SALE")
    note: Note | None = None
    lines: list[IssueLineIn] = Field(min_length=1)

    _blank_text = field_validator("reason", "note", mode="before")(_blank_to_none)


class StockIssueUpdate(BaseModel):
    """PATCH a DRAFT issue. `null` issue_type / issue_date / lines means "no change";
    `null` (or "") reason / note clears it. Sending `lines` replaces all lines."""

    issue_type: IssueType | None = None
    issue_date: date | None = None
    reason: Reason | None = None
    note: Note | None = None
    lines: list[IssueLineIn] | None = Field(default=None, min_length=1)

    _blank_text = field_validator("reason", "note", mode="before")(_blank_to_none)


class IssueLineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    sku: str
    product_name: str
    base_unit: str
    quantity: Number
    selling_price: Number | None


class StockIssueReject(BaseModel):
    reason: RejectionReason = Field(description="Why the manager refuses the issue")


class AttachmentRead(BaseModel):
    """A photo attached to an issue. The image itself:
    GET /stock-issues/{issue_id}/attachments/{id}."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    file_name: str
    content_type: str
    size_bytes: int
    caption: str | None
    uploaded_by: int
    uploaded_by_name: str
    created_at: datetime


class StockIssueRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    warehouse_id: int
    issue_date: date
    issue_type: IssueType
    reason: str | None
    note: str | None
    status: IssueStatus
    total_quantity: Number
    created_by: int
    created_by_name: str
    confirmed_by: int | None
    confirmed_at: datetime | None
    submitted_at: datetime | None
    approved_by: int | None
    approved_by_name: str | None
    approved_at: datetime | None
    rejected_by: int | None
    rejected_by_name: str | None
    rejected_at: datetime | None
    rejection_reason: str | None
    created_at: datetime
    updated_at: datetime
    lines: list[IssueLineRead]
    attachments: list[AttachmentRead]
