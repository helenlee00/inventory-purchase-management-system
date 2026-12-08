from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from warehouse_inventory_backend.common.exceptions import ConflictError, NotFoundError
from warehouse_inventory_backend.common.schemas import PageParams
from warehouse_inventory_backend.modules.audit_logs.models import AuditAction
from warehouse_inventory_backend.modules.audit_logs.service import record_audit
from warehouse_inventory_backend.modules.password_resets.models import (
    PasswordResetRequest,
    ResetRequestStatus,
)
from warehouse_inventory_backend.modules.users import service as users
from warehouse_inventory_backend.modules.users.models import User

# Administrators cannot ask: another administrator resets their password from Users.
ROLES_THAT_CAN_ASK = {"WH", "MGR"}


class RequestNotPendingError(ConflictError):
    code = "RESET_REQUEST_NOT_PENDING"
    message = "This request was already handled"


def request_reset(db: Session, username: str, note: str | None) -> None:
    """Record a 'forgot password' request. Says nothing back about the account: the
    answer is the same whether the username exists or not, so nobody can use this
    page to find out which usernames exist."""
    user = db.scalar(select(User).where(User.username == username.strip().lower()))
    if user is None or user.role.code not in ROLES_THAT_CAN_ASK:
        return
    pending = db.scalar(
        select(PasswordResetRequest).where(
            PasswordResetRequest.user_id == user.id,
            PasswordResetRequest.status == ResetRequestStatus.PENDING,
        )
    )
    if pending is not None:  # asking twice keeps one request; a new note replaces the old one
        if note and note != pending.note:
            pending.note = note
            record_audit(db, AuditAction.UPDATE, pending)
            db.commit()
        return

    request = PasswordResetRequest(user_id=user.id, note=note)
    db.add(request)
    try:
        record_audit(db, AuditAction.CREATE, request)  # actor: nobody (not logged in)
        db.commit()
    except IntegrityError:  # the same person asked twice at the same moment
        db.rollback()


def list_requests(
    db: Session, params: PageParams, status: ResetRequestStatus | None
) -> tuple[list[PasswordResetRequest], int]:
    """Oldest waiting request first, so the administrator handles them in order."""
    stmt = select(PasswordResetRequest)
    if status:
        stmt = stmt.where(PasswordResetRequest.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order = (
        PasswordResetRequest.created_at.asc()
        if status == ResetRequestStatus.PENDING
        else PasswordResetRequest.created_at.desc()
    )
    stmt = stmt.order_by(order, PasswordResetRequest.id).offset(params.offset).limit(params.limit)
    return list(db.scalars(stmt).unique()), total


def _lock_pending(db: Session, request_id: int) -> PasswordResetRequest:
    locked = db.scalar(
        select(PasswordResetRequest.id)
        .where(PasswordResetRequest.id == request_id)
        .with_for_update()
    )
    if locked is None:
        raise NotFoundError("Password reset request not found", details={"id": request_id})
    request = db.get(PasswordResetRequest, request_id, populate_existing=True)
    if request.status != ResetRequestStatus.PENDING:
        raise RequestNotPendingError(details={"status": request.status})
    return request


def resolve_request(db: Session, request_id: int, temporary_password: str) -> PasswordResetRequest:
    """Set a temporary password for the person who asked. They must change it at
    their next login. Resetting from Users also resolves the request (users.service)."""
    request = _lock_pending(db, request_id)
    users.reset_password(db, request.user_id, temporary_password)
    db.refresh(request)
    return request


def reject_request(db: Session, request_id: int) -> PasswordResetRequest:
    request = _lock_pending(db, request_id)
    request.status = ResetRequestStatus.REJECTED
    request.resolved_by = db.info.get("actor_id")
    request.resolved_at = datetime.now(UTC)
    record_audit(db, AuditAction.CANCEL, request)
    db.commit()
    return request
