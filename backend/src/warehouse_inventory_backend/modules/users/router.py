from fastapi import APIRouter, Depends, status

from warehouse_inventory_backend.common.schemas import Page, Pagination, SortOrder
from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.auth.dependencies import ActiveUser, require_permission
from warehouse_inventory_backend.modules.users import service
from warehouse_inventory_backend.modules.users.schemas import (
    ResetPasswordRequest,
    RoleCode,
    UserCreate,
    UserRead,
    UserSortField,
    UserStatusValue,
    UserUpdate,
)

# Every endpoint here needs the USER_MANAGE permission (only ADM has it - FR-002).
router = APIRouter(
    prefix="/users",
    tags=["users"],
    dependencies=[Depends(require_permission("USER_MANAGE"))],
)


@router.get("", response_model=Page[UserRead], summary="List user accounts")
def list_users(
    db: DbSession,
    pagination: Pagination,
    search: str | None = None,
    role: RoleCode | None = None,
    status: UserStatusValue | None = None,
    sort_by: UserSortField = "created_at",
    sort_order: SortOrder = SortOrder.DESC,
) -> Page[UserRead]:
    items, total = service.list_users(db, pagination, search, role, status, sort_by, sort_order)
    return Page[UserRead].create([UserRead.from_user(u) for u in items], total, pagination)


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create an account with a temporary password",
)
def create_user(data: UserCreate, db: DbSession) -> UserRead:
    return UserRead.from_user(service.create_user(db, data))


@router.get("/{user_id}", response_model=UserRead, summary="Get one account")
def get_user(user_id: int, db: DbSession) -> UserRead:
    return UserRead.from_user(service.get_user(db, user_id))


@router.patch("/{user_id}", response_model=UserRead, summary="Edit, change role, lock or unlock")
def update_user(user_id: int, data: UserUpdate, db: DbSession, actor: ActiveUser) -> UserRead:
    return UserRead.from_user(service.update_user(db, user_id, data, actor))


@router.post(
    "/{user_id}/reset-password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Set a new temporary password",
)
def reset_password(user_id: int, data: ResetPasswordRequest, db: DbSession) -> None:
    service.reset_password(db, user_id, data.temporary_password)
