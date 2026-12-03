from fastapi import APIRouter, status

from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.core.security import create_access_token
from warehouse_inventory_backend.modules.auth import service
from warehouse_inventory_backend.modules.auth.dependencies import CurrentUser
from warehouse_inventory_backend.modules.auth.schemas import (
    ChangePasswordRequest,
    CurrentUserRead,
    LoginRequest,
    TokenResponse,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse, summary="Log in and get an access token")
def login(data: LoginRequest, db: DbSession) -> TokenResponse:
    user = service.authenticate(db, data.username, data.password)
    token, expires_in = create_access_token(user.id)
    return TokenResponse(
        access_token=token, expires_in=expires_in, user=CurrentUserRead.from_user(user)
    )


@router.get("/me", response_model=CurrentUserRead, summary="Who is logged in")
def read_me(user: CurrentUser) -> CurrentUserRead:
    return CurrentUserRead.from_user(user)


@router.post(
    "/change-password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Change your own password",
)
def change_password(data: ChangePasswordRequest, user: CurrentUser, db: DbSession) -> None:
    service.change_password(db, user, data.current_password, data.new_password)
