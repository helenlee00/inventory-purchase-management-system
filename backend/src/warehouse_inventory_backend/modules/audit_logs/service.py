import re
from datetime import datetime
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import func, inspect, or_, select
from sqlalchemy.orm import Session

from warehouse_inventory_backend.common.models import RecordStatus
from warehouse_inventory_backend.common.schemas import PageParams
from warehouse_inventory_backend.modules.audit_logs.models import AuditAction, AuditLog

# Never copied into the log: secrets, and values that change on their own.
_SKIPPED_FIELDS = {"id", "password_hash", "created_at", "updated_at", "last_login_at"}
# Not logged when nothing changed. Password actions are always logged.
_SKIPPED_WHEN_UNCHANGED = {AuditAction.UPDATE, AuditAction.ACTIVATE, AuditAction.DEACTIVATE}


def status_action(status: RecordStatus) -> AuditAction:
    return AuditAction.ACTIVATE if status == RecordStatus.ACTIVE else AuditAction.DEACTIVATE


def _label(obj: Any) -> str:
    """Short readable name of a record: its code, SKU, username or name."""
    for attribute in ("code", "sku", "username", "name"):
        value = getattr(obj, attribute, None)
        if value:
            return str(value)[:255]
    return str(obj.id)


# Fields shown for each line of a document, when the line has them.
_LINE_FIELDS = ("sku", "quantity", "system_quantity", "counted_quantity")


def _line(obj: Any) -> dict[str, Any]:
    """One line of a document, e.g. {"sku": "COCA", "quantity": 24}."""
    return {field: getattr(obj, field) for field in _LINE_FIELDS if hasattr(obj, field)}


def _changes(entity: Any) -> dict[str, Any]:
    """Old and new value of every field changed since the record was loaded.

    Must run BEFORE flush: flushing writes the changes and forgets the old values.
    For a new record every field it was given counts as a change from nothing.
    """
    state = inspect(entity)
    changes: dict[str, Any] = {}
    for attr in state.mapper.column_attrs:
        history = state.attrs[attr.key].history
        if attr.key not in _SKIPPED_FIELDS and history.has_changes():
            old = history.deleted[0] if history.deleted else None
            new = history.added[0] if history.added else None
            changes[attr.key] = {"old": old, "new": new}
    for rel in state.mapper.relationships:
        history = state.attrs[rel.key].history
        if not history.has_changes():
            continue
        if rel.uselist:  # e.g. the lines of a receipt
            old = [_line(item) for item in [*history.unchanged, *history.deleted]]
            new = [_line(item) for item in [*history.unchanged, *history.added]]
        else:  # e.g. the category of a product: store its name, not just an id
            old = _label(history.deleted[0]) if history.deleted else None
            new = _label(history.added[0]) if history.added else None
        changes[rel.key] = {"old": old, "new": new}
    return jsonable_encoder(changes)  # Decimal, date, enum... -> plain JSON values


def _entity_type(entity: Any) -> str:
    """GoodsReceipt -> GOODS_RECEIPT."""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", type(entity).__name__).upper()


def record_audit(
    db: Session,
    action: AuditAction,
    entity: Any,
    *,
    reason: str | None = None,
    extra_changes: dict[str, Any] | None = None,
) -> AuditLog | None:
    """Add an audit entry for `entity`. Call it just before the service commits.

    It does NOT commit: the entry is saved in the same transaction as the change
    itself, so there is never a change without its log, or a log without its change.
    The actor is the logged-in user (put on the session by get_current_user).
    """
    changes = _changes(entity) | jsonable_encoder(extra_changes or {})
    if not changes and action in _SKIPPED_WHEN_UNCHANGED:
        return None  # e.g. saving a form without changing anything
    db.flush()  # a new record gets its id here
    log = AuditLog(
        actor_id=db.info.get("actor_id"),
        action=action,
        entity_type=_entity_type(entity),
        entity_id=entity.id,
        entity_label=_label(entity),
        reason=reason,
        changes=changes or None,
    )
    db.add(log)
    return log


def list_audit_logs(
    db: Session,
    params: PageParams,
    search: str | None,
    action: AuditAction | None,
    entity_type: str | None,
    entity_id: int | None,
    actor_id: int | None,
    date_from: datetime | None,
    date_to: datetime | None,
) -> tuple[list[AuditLog], int]:
    """Newest first. `search` looks in the record label and the reason."""
    stmt = select(AuditLog)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(AuditLog.entity_label.ilike(pattern), AuditLog.reason.ilike(pattern)))
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type.upper())
    if entity_id is not None:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    if actor_id is not None:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    if date_from:
        stmt = stmt.where(AuditLog.created_at >= date_from)
    if date_to:
        stmt = stmt.where(AuditLog.created_at <= date_to)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = stmt.order_by(AuditLog.id.desc()).offset(params.offset).limit(params.limit)
    return list(db.scalars(stmt).unique()), total
