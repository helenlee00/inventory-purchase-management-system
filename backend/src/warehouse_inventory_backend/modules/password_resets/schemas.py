from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

from warehouse_inventory_backend.modules.password_resets.models import ResetRequestStatus
from warehouse_inventory_backend.modules.users.schemas import Password


class ForgotPasswordRequest(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None

    @field_validator("note", mode="before")
    @classmethod
    def _blank_note(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value


class ForgotPasswordResponse(BaseModel):
    message: str


class ResolveResetRequest(BaseModel):
    temporary_password: Password


class PasswordResetRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    username: str
    full_name: str
    role: str
    user_status: str
    status: ResetRequestStatus
    note: str | None
    created_at: datetime
    resolved_by: int | None
    resolved_by_name: str | None
    resolved_at: datetime | None
