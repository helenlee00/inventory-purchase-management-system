from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

CategoryName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]

Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
CategorySortField = Literal["name", "created_at"]


class CategoryCreate(BaseModel):
    name: CategoryName
    description: Description | None = None


class CategoryUpdate(BaseModel):
    """PATCH: only the field that are sent change; `null` name means "no change"."""

    name: CategoryName | None = None
    description: Description | None = None


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    status: str
    created_at: datetime
    updated_at: datetime
