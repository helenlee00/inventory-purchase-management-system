from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, StringConstraints, field_validator

SupplierName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
]
ContactPerson = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
# Digits, spaces and + - . ( ) only, e.g. "0901 234 567" or "+84 28 3822 1234".
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9+()\-. ]{6,20}$")]
Address = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
SupplierSortField = Literal["name", "created_at"]

OPTIONAL_FIELDS = ("contact_person", "phone", "email", "address")


def _blank_to_none(value: object) -> object:
    """Forms often send "" for an empty optional field; store it as null."""
    return None if isinstance(value, str) and not value.strip() else value


class SupplierCreate(BaseModel):
    name: SupplierName
    contact_person: ContactPerson | None = None
    phone: Phone | None = None
    email: EmailStr | None = None
    address: Address | None = None

    _blank_optional = field_validator(*OPTIONAL_FIELDS, mode="before")(_blank_to_none)


class SupplierUpdate(BaseModel):
    """PATCH: only the fields that are sent change. `null` name means "no change";
    `null` (or "") for an optional field clears it."""

    name: SupplierName | None = None
    contact_person: ContactPerson | None = None
    phone: Phone | None = None
    email: EmailStr | None = None
    address: Address | None = None

    _blank_optional = field_validator(*OPTIONAL_FIELDS, mode="before")(_blank_to_none)


class SupplierRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    contact_person: str | None
    phone: str | None
    email: str | None
    address: str | None
    status: str
    created_at: datetime
    updated_at: datetime
