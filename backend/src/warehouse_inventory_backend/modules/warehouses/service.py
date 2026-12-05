from sqlalchemy import select
from sqlalchemy.orm import Session

from warehouse_inventory_backend.common.exceptions import NotFoundError
from warehouse_inventory_backend.common.models import RecordStatus
from warehouse_inventory_backend.modules.audit_logs.models import AuditAction
from warehouse_inventory_backend.modules.audit_logs.service import record_audit
from warehouse_inventory_backend.modules.warehouses.models import Warehouse
from warehouse_inventory_backend.modules.warehouses.schemas import WarehouseUpdate


def list_warehouses(db: Session) -> list[Warehouse]:
    return list(db.scalars(select(Warehouse).order_by(Warehouse.id)))


def get_warehouse(db: Session, warehouse_id: int) -> Warehouse:
    warehouse = db.get(Warehouse, warehouse_id)
    if warehouse is None:
        raise NotFoundError("Warehouse not found", details={"id": warehouse_id})
    return warehouse


def get_default_warehouse(db: Session) -> Warehouse:
    """The warehouse that receipts, issues and stock use (there is only one)."""
    stmt = (
        select(Warehouse)
        .where(Warehouse.status == RecordStatus.ACTIVE)
        .order_by(Warehouse.id)
        .limit(1)
    )
    warehouse = db.scalar(stmt)
    if warehouse is None:
        raise NotFoundError("No active warehouse - run `uv run alembic upgrade head`")
    return warehouse


def update_warehouse(db: Session, warehouse_id: int, data: WarehouseUpdate) -> Warehouse:
    warehouse = get_warehouse(db, warehouse_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("name") is not None:
        warehouse.name = changes["name"]
    if "address" in changes:
        warehouse.address = changes["address"] or None  # null or "" clears it
    record_audit(db, AuditAction.UPDATE, warehouse)
    db.commit()
    return warehouse
