from collections.abc import Sequence
from enum import StrEnum
from math import ceil
from typing import Annotated, Any, Self

from fastapi import Depends, Query
from pydantic import BaseModel, Field, PlainSerializer

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


# Decimal is exact in Python and the database; send it to the frontend as a JSON number.
JsonNumber = PlainSerializer(float, return_type=float, when_used="json")


class ErrorBody(BaseModel):
    code: str = Field(examples=["NOT_FOUND"])
    message: str = Field(examples=["Product not found"])
    details: Any | None = None


class ErrorResponse(BaseModel):
    """Shape of every error response returned by the API."""

    error: ErrorBody


class SortOrder(StrEnum):
    """Allowed values of the `sort_order` query parameter."""

    ASC = "asc"
    DESC = "desc"


class PageParams(BaseModel):
    page: int
    limit: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.limit


class Page[T](BaseModel):
    """Shape of every paginated list response."""

    items: list[T]
    total: int = Field(description="Total number of matching items")
    page: int
    limit: int
    total_pages: int

    @classmethod
    def create(cls, items: Sequence[Any], total: int, params: PageParams) -> Self:
        """Build a page; `items` may be ORM objects (read via `from_attributes`)."""
        return cls.model_validate(
            {
                "items": list(items),
                "total": total,
                "page": params.page,
                "limit": params.limit,
                "total_pages": ceil(total / params.limit) if total else 0,
            },
            from_attributes=True,
        )


def get_page_params(
    page: Annotated[int, Query(ge=1, description="1-based page number")] = 1,
    limit: Annotated[
        int, Query(ge=1, le=MAX_PAGE_SIZE, description="Items per page")
    ] = DEFAULT_PAGE_SIZE,
) -> PageParams:
    return PageParams(page=page, limit=limit)


Pagination = Annotated[PageParams, Depends(get_page_params)]
