from fastapi import APIRouter, Depends, status

from warehouse_inventory_backend.common.schemas import Page, Pagination
from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.auth.dependencies import require_permission
from warehouse_inventory_backend.modules.password_resets import service
from warehouse_inventory_backend.modules.password_resets.models import ResetRequestStatus
from warehouse_inventory_backend.modules.password_resets.schemas import (
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    PasswordResetRequestRead,
    ResolveResetRequest,
)

FORGOT_PASSWORD_MESSAGE = (
    "If this account exists, the administrator has been notified. "
    "They will contact you with a temporary password."
)

# Login page, no token: anyone can ask, the answer never says whether the user exists.
public_router = APIRouter(prefix="/auth", tags=["auth"])


@public_router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Ask an administrator to reset your password",
)
def forgot_password(data: ForgotPasswordRequest, db: DbSession) -> ForgotPasswordResponse:
    service.request_reset(db, data.username, data.note)
    return ForgotPasswordResponse(message=FORGOT_PASSWORD_MESSAGE)


# Handling the requests: USER_MANAGE (ADM), like resetting a password from Users.
router = APIRouter(
    prefix="/password-reset-requests",
    tags=["password-reset-requests"],
    dependencies=[Depends(require_permission("USER_MANAGE"))],
)


@router.get(
    "",
    response_model=Page[PasswordResetRequestRead],
    summary="List 'forgot password' requests (waiting ones: oldest first)",
)
def list_requests(
    db: DbSession, pagination: Pagination, status: ResetRequestStatus | None = None
) -> Page[PasswordResetRequestRead]:
    items, total = service.list_requests(db, pagination, status)
    return Page[PasswordResetRequestRead].create(items, total, pagination)


@router.post(
    "/{request_id}/resolve",
    response_model=PasswordResetRequestRead,
    summary="Set a temporary password for the person who asked",
)
def resolve_request(
    request_id: int, data: ResolveResetRequest, db: DbSession
) -> PasswordResetRequestRead:
    request = service.resolve_request(db, request_id, data.temporary_password)
    return PasswordResetRequestRead.model_validate(request)


@router.post(
    "/{request_id}/reject",
    response_model=PasswordResetRequestRead,
    summary="Drop a request (e.g. the person did not ask for it)",
)
def reject_request(request_id: int, db: DbSession) -> PasswordResetRequestRead:
    return PasswordResetRequestRead.model_validate(service.reject_request(db, request_id))
