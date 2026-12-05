from sqlalchemy import func, select
from sqlalchemy.orm import Session

from warehouse_inventory_backend.common.exceptions import ConflictError, NotFoundError
from warehouse_inventory_backend.common.models import RecordStatus
from warehouse_inventory_backend.common.schemas import PageParams, SortOrder
from warehouse_inventory_backend.modules.audit_logs.models import AuditAction
from warehouse_inventory_backend.modules.audit_logs.service import record_audit, status_action
from warehouse_inventory_backend.modules.categories.models import Category
from warehouse_inventory_backend.modules.categories.schemas import (
    CategoryCreate,
    CategorySortField,
    CategoryUpdate,
)


def _ensure_unique_name(db: Session, name: str, exclude_id: int | None = None) -> None:
    stmt = select(Category.id).where(func.lower(Category.name) == name.lower())
    if exclude_id is not None:
        stmt = stmt.where(Category.id != exclude_id)
    if db.scalar(stmt) is not None:
        raise ConflictError("Category name already exists", details={"field": "name"})


def list_categories(
    db: Session,
    params: PageParams,
    search: str | None,
    status: str | None,
    sort_by: CategorySortField,
    sort_order: SortOrder,
) -> tuple[list[Category], int]:
    stmt = select(Category)
    if search:
        stmt = stmt.where(Category.name.ilike(f"%{search.strip()}%"))
    if status:
        stmt = stmt.where(Category.status == status)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    column = getattr(Category, sort_by)
    order = column.desc() if sort_order is SortOrder.DESC else column.asc()
    stmt = stmt.order_by(order, Category.id).offset(params.offset).limit(params.limit)
    return list(db.scalars(stmt)), total


def get_category(db: Session, category_id: int) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise NotFoundError("Category not found", details={"id": category_id})
    return category


def create_category(db: Session, data: CategoryCreate) -> Category:
    _ensure_unique_name(db, data.name)
    category = Category(name=data.name, description=data.description or None)
    db.add(category)
    record_audit(db, AuditAction.CREATE, category)
    db.commit()
    return category


def update_category(db: Session, category_id: int, data: CategoryUpdate) -> Category:
    category = get_category(db, category_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("name") is not None:
        _ensure_unique_name(db, changes["name"], exclude_id=category.id)
        category.name = changes["name"]
    if "description" in changes:
        category.description = changes["description"] or None  # null or "" clears it
    record_audit(db, AuditAction.UPDATE, category)
    db.commit()
    return category


def set_category_status(db: Session, category_id: int, status: RecordStatus) -> Category:
    category = get_category(db, category_id)
    category.status = status
    record_audit(db, status_action(status), category)
    db.commit()
    return category
