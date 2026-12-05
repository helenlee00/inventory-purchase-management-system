from fastapi import APIRouter, Depends
from pydantic import AwareDatetime

from warehouse_inventory_backend.common.schemas import Page, Pagination
from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.audit_logs import service
from warehouse_inventory_backend.modules.audit_logs.models import AuditAction
from warehouse_inventory_backend.modules.audit_logs.schemas import AuditLogRead
from warehouse_inventory_backend.modules.auth.dependencies import require_permission

# Read only, for ADM (AUDIT_LOG_VIEW). There is no endpoint to edit or delete (NFR-015).
router = APIRouter(
    prefix="/audit-logs",
    tags=["audit-logs"],
    dependencies=[Depends(require_permission("AUDIT_LOG_VIEW"))],
)


@router.get("", response_model=Page[AuditLogRead], summary="List audit log entries")
def list_audit_logs(
    db: DbSession,
    pagination: Pagination,
    search: str | None = None,
    action: AuditAction | None = None,
    entity_type: str | None = None,
    entity_id: int | None = None,
    actor_id: int | None = None,
    date_from: AwareDatetime | None = None,
    date_to: AwareDatetime | None = None,
) -> Page[AuditLogRead]:
    items, total = service.list_audit_logs(
        db, pagination, search, action, entity_type, entity_id, actor_id, date_from, date_to
    )
    return Page[AuditLogRead].create(items, total, pagination)
