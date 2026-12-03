from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, EmailStr, Field, StringConstraints, field_validator

from warehouse_inventory_backend.core.security import MIN_PASSWORD_LENGTH
from warehouse_inventory_backend.modules.users.models import User

# 3-50 characters: lowercase letters, digits, dot, underscore, hyphen. No spaces.
USERNAME_PATTERN = r"^[a-z0-9._-]{3,50}$"
RoleCode = Literal["WH", "MGR", "ADM"]
UserStatusValue = Literal["ACTIVE", "LOCKED"]
UserSortField = Literal["username", "full_name", "created_at"]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Password = Annotated[str, Field(min_length=MIN_PASSWORD_LENGTH, max_length=128)]


class UserCreate(BaseModel):
    username: str = Field(pattern=USERNAME_PATTERN, examples=["an.nguyen"])
    full_name: FullName
    email: EmailStr | None = None
    role: RoleCode
    temporary_password: Password

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value


class UserUpdate(BaseModel):
    """Only the fields that are sent are changed (PATCH)."""

    full_name: FullName | None = None
    email: EmailStr | None = None
    role: RoleCode | None = None
    status: UserStatusValue | None = None


class ResetPasswordRequest(BaseModel):
    temporary_password: Password


class UserRead(BaseModel):
    id: int
    username: str
    full_name: str
    email: str | None
    role: str
    status: str
    must_change_password: bool
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_user(cls, user: User) -> Self:
        return cls(
            id=user.id,
            username=user.username,
            full_name=user.full_name,
            email=user.email,
            role=user.role.code,
            status=user.status,
            must_change_password=user.must_change_password,
            last_login_at=user.last_login_at,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )
