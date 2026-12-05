from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from warehouse_inventory_backend.common.exceptions import (
    BadRequestError,
    ForbiddenError,
    UnauthorizedError,
)
from warehouse_inventory_backend.core.security import hash_password, verify_password
from warehouse_inventory_backend.modules.audit_logs.models import AuditAction
from warehouse_inventory_backend.modules.audit_logs.service import record_audit
from warehouse_inventory_backend.modules.users.models import User, UserStatus


def authenticate(db: Session, username: str, password: str) -> User:
    user = db.scalar(select(User).where(User.username == username.strip().lower()))
    # Same message for "no such user" and "wrong password": don't reveal which usernames exist.
    if user is None or not verify_password(password, user.password_hash):
        raise UnauthorizedError("Invalid username or password")
    if user.status != UserStatus.ACTIVE:
        raise ForbiddenError("This account is locked")

    user.last_login_at = datetime.now(UTC)
    db.commit()
    return user


def change_password(db: Session, user: User, current_password: str, new_password: str) -> None:
    if not verify_password(current_password, user.password_hash):
        raise BadRequestError(
            "Current password is incorrect", details={"field": "current_password"}
        )
    if current_password == new_password:
        raise BadRequestError(
            "New password must be different from the current one",
            details={"field": "new_password"},
        )

    user.password_hash = hash_password(new_password)
    user.must_change_password = False
    record_audit(db, AuditAction.CHANGE_PASSWORD, user)
    db.commit()
