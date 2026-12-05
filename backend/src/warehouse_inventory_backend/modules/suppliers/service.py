from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from warehouse_inventory_backend.common.exceptions import NotFoundError
from warehouse_inventory_backend.common.models import RecordStatus
from warehouse_inventory_backend.common.schemas import PageParams, SortOrder
from warehouse_inventory_backend.modules.audit_logs.models import AuditAction
from warehouse_inventory_backend.modules.audit_logs.service import record_audit, status_action
from warehouse_inventory_backend.modules.suppliers.models import Supplier
from warehouse_inventory_backend.modules.suppliers.schemas import (
    OPTIONAL_FIELDS,
    SupplierCreate,
    SupplierSortField,
    SupplierUpdate,
)


def list_suppliers(
    db: Session,
    params: PageParams,
    search: str | None,
    status: str | None,
    sort_by: SupplierSortField,
    sort_order: SortOrder,
) -> tuple[list[Supplier], int]:
    stmt = select(Supplier)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Supplier.name.ilike(pattern),
                Supplier.contact_person.ilike(pattern),
                Supplier.phone.ilike(pattern),
                Supplier.email.ilike(pattern),
            )
        )
    if status:
        stmt = stmt.where(Supplier.status == status)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    column = getattr(Supplier, sort_by)
    order = column.desc() if sort_order is SortOrder.DESC else column.asc()
    stmt = stmt.order_by(order, Supplier.id).offset(params.offset).limit(params.limit)
    return list(db.scalars(stmt)), total


def get_supplier(db: Session, supplier_id: int) -> Supplier:
    supplier = db.get(Supplier, supplier_id)
    if supplier is None:
        raise NotFoundError("Supplier not found", details={"id": supplier_id})
    return supplier


def create_supplier(db: Session, data: SupplierCreate) -> Supplier:
    supplier = Supplier(**data.model_dump())
    db.add(supplier)
    record_audit(db, AuditAction.CREATE, supplier)
    db.commit()
    return supplier


def update_supplier(db: Session, supplier_id: int, data: SupplierUpdate) -> Supplier:
    supplier = get_supplier(db, supplier_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("name") is not None:
        supplier.name = changes["name"]
    for field in OPTIONAL_FIELDS:
        if field in changes:
            setattr(supplier, field, changes[field])  # None clears the value
    record_audit(db, AuditAction.UPDATE, supplier)
    db.commit()
    return supplier


def set_supplier_status(db: Session, supplier_id: int, status: RecordStatus) -> Supplier:
    supplier = get_supplier(db, supplier_id)
    supplier.status = status
    record_audit(db, status_action(status), supplier)
    db.commit()
    return supplier
