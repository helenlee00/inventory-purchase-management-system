from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from warehouse_inventory_backend.common.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
)
from warehouse_inventory_backend.common.schemas import PageParams, SortOrder
from warehouse_inventory_backend.core.security import hash_password
from warehouse_inventory_backend.modules.audit_logs.models import AuditAction
from warehouse_inventory_backend.modules.audit_logs.service import record_audit
from warehouse_inventory_backend.modules.password_resets.models import (
    PasswordResetRequest,
    ResetRequestStatus,
)
from warehouse_inventory_backend.modules.users.models import Role, User, UserStatus
from warehouse_inventory_backend.modules.users.schemas import (
    UserCreate,
    UserSortField,
    UserUpdate,
)


def _get_role(db: Session, code: str) -> Role:
    role = db.scalar(select(Role).where(Role.code == code))
    if role is None:
        raise BadRequestError(f"Role {code} does not exist", details={"field": "role"})
    return role


def list_users(
    db: Session,
    params: PageParams,
    search: str | None,
    role: str | None,
    status: str | None,
    sort_by: UserSortField,
    sort_order: SortOrder,
) -> tuple[list[User], int]:
    stmt = select(User)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(User.username.ilike(pattern), User.full_name.ilike(pattern)))
    if role:
        role_id = select(Role.id).where(Role.code == role).scalar_subquery()
        stmt = stmt.where(User.role_id == role_id)
    if status:
        stmt = stmt.where(User.status == status)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    column = getattr(User, sort_by)
    order = column.desc() if sort_order is SortOrder.DESC else column.asc()
    stmt = stmt.order_by(order, User.id).offset(params.offset).limit(params.limit)
    return list(db.scalars(stmt).unique()), total


def get_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)

    if user is None:
        raise NotFoundError("User not found", details={"id": user_id})
    return user


def create_user(db: Session, data: UserCreate) -> User:
    if db.scalar(select(User.id).where(User.username == data.username)) is not None:
        raise ConflictError("Username already exists", details={"field": "username"})

    user = User(
        username=data.username,
        full_name=data.full_name,
        email=data.email,
        role=_get_role(db, data.role),
        password_hash=hash_password(data.temporary_password),
        must_change_password=True,  # the employee replaces the temporary password
    )
    db.add(user)
    record_audit(db, AuditAction.CREATE, user)
    db.commit()
    return user


def update_user(db: Session, user_id: int, data: UserUpdate, actor: User) -> User:
    user = get_user(db, user_id)
    # PATCH: only fields that were sent. `null` means "no change", except for email
    # (the only optional field), where it clears the value.
    changes = {
        field: value
        for field, value in data.model_dump(exclude_unset=True).items()
        if value is not None or field == "email"
    }

    # An admin must not lock themselves out or drop their own ADM role.
    if user.id == actor.id and (
        changes.get("status") == UserStatus.LOCKED or changes.get("role", "ADM") != "ADM"
    ):
        raise BadRequestError("You cannot lock your own account or remove your own ADM role")

    if "role" in changes:
        user.role = _get_role(db, changes.pop("role"))
    for field, value in changes.items():
        setattr(user, field, value)
    record_audit(db, AuditAction.UPDATE, user)
    db.commit()
    return user


def reset_password(db: Session, user_id: int, temporary_password: str) -> None:
    """Set a temporary password; the user must change it at the next login. A
    'forgot password' request of this user that is still waiting is now handled."""
    user = get_user(db, user_id)
    user.password_hash = hash_password(temporary_password)
    user.must_change_password = True
    record_audit(db, AuditAction.RESET_PASSWORD, user)
    waiting = db.scalars(
        select(PasswordResetRequest).where(
            PasswordResetRequest.user_id == user.id,
            PasswordResetRequest.status == ResetRequestStatus.PENDING,
        )
    )
    for request in waiting:
        request.status = ResetRequestStatus.RESOLVED
        request.resolved_by = db.info.get("actor_id")
        request.resolved_at = datetime.now(UTC)
        record_audit(db, AuditAction.COMPLETE, request)
    db.commit()
