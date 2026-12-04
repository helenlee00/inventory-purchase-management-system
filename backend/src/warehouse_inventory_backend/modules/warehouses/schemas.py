from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

WarehouseName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Address = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class WarehouseUpdate(BaseModel):
    """PATCH: only the fields that are sent change; `null` name means "no change"."""

    name: WarehouseName | None = None
    address: Address | None = None


class WarehouseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    address: str | None
    status: str
    created_at: datetime
    updated_at: datetime
