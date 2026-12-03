from typing import Self

from pydantic import BaseModel, Field

from warehouse_inventory_backend.core.security import MIN_PASSWORD_LENGTH
from warehouse_inventory_backend.modules.users.models import User


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class CurrentUserRead(BaseModel):
    """The logged-in user, as the frontend needs it for role-aware navigation."""

    id: int
    username: str
    full_name: str
    email: str | None
    role: str = Field(examples=["WH"])
    permissions: list[str] = Field(examples=[["INVENTORY_VIEW", "GOODS_RECEIPT_MANAGE"]])
    must_change_password: bool

    @classmethod
    def from_user(cls, user: User) -> Self:
        return cls(
            id=user.id,
            username=user.username,
            full_name=user.full_name,
            email=user.email,
            role=user.role.code,
            permissions=sorted(user.permission_codes),
            must_change_password=user.must_change_password,
        )


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Seconds until the token expires")
    user: CurrentUserRead


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=128)
