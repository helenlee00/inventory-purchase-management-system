from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
    field_validator,
)

# Letters, digits and . _ - only; stored in upper case so "coca-330" == "COCA-330".
SKU_PATTERN = r"^[A-Z0-9][A-Z0-9._-]{0,49}$"

ProductName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
BaseUnit = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
MinimumStock = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=3)]
# Decimal is exact in Python and the database; send it to the frontend as a JSON number.
JsonNumber = PlainSerializer(float, return_type=float, when_used="json")
ProductSortField = Literal["sku", "name", "created_at"]


def _normalize_sku(value: object) -> object:
    return value.strip().upper() if isinstance(value, str) else value


class ProductCreate(BaseModel):
    sku: str = Field(pattern=SKU_PATTERN, examples=["DU-COCA-330"])
    name: ProductName
    category_id: int = Field(gt=0)
    base_unit: BaseUnit = Field(examples=["lon"])
    minimum_stock: MinimumStock = Decimal(0)

    _sku = field_validator("sku", mode="before")(_normalize_sku)


class ProductUpdate(BaseModel):
    """PATCH: only the fields that are sent change. All product fields are required,
    so `null` means "no change" for every field."""

    sku: str | None = Field(default=None, pattern=SKU_PATTERN)
    name: ProductName | None = None
    category_id: int | None = Field(default=None, gt=0)
    base_unit: BaseUnit | None = None
    minimum_stock: MinimumStock | None = None

    _sku = field_validator("sku", mode="before")(_normalize_sku)


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    category_id: int
    category_name: str
    base_unit: str
    minimum_stock: Annotated[Decimal, JsonNumber]
    status: str
    created_at: datetime
    updated_at: datetime
