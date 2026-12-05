from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from warehouse_inventory_backend.common.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
)
from warehouse_inventory_backend.common.models import RecordStatus
from warehouse_inventory_backend.common.schemas import PageParams, SortOrder
from warehouse_inventory_backend.modules.audit_logs.models import AuditAction
from warehouse_inventory_backend.modules.audit_logs.service import record_audit, status_action
from warehouse_inventory_backend.modules.categories.models import Category
from warehouse_inventory_backend.modules.products.models import Product
from warehouse_inventory_backend.modules.products.schemas import (
    ProductCreate,
    ProductSortField,
    ProductUpdate,
)


def _ensure_unique_sku(db: Session, sku: str, exclude_id: int | None = None) -> None:
    stmt = select(Product.id).where(Product.sku == sku)  # SKUs are stored upper-case
    if exclude_id is not None:
        stmt = stmt.where(Product.id != exclude_id)
    if db.scalar(stmt) is not None:
        raise ConflictError("SKU already exists", details={"field": "sku"})


def _get_usable_category(db: Session, category_id: int) -> Category:
    """A product must point to an existing, active category."""
    category = db.get(Category, category_id)
    if category is None:
        raise BadRequestError("Category does not exist", details={"field": "category_id"})
    if category.status != RecordStatus.ACTIVE:
        raise BadRequestError("Category is inactive", details={"field": "category_id"})
    return category


def list_products(
    db: Session,
    params: PageParams,
    search: str | None,
    category_id: int | None,
    status: str | None,
    sort_by: ProductSortField,
    sort_order: SortOrder,
) -> tuple[list[Product], int]:
    stmt = select(Product)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(Product.sku.ilike(pattern), Product.name.ilike(pattern)))
    if category_id is not None:
        stmt = stmt.where(Product.category_id == category_id)
    if status:
        stmt = stmt.where(Product.status == status)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    column = getattr(Product, sort_by)
    order = column.desc() if sort_order is SortOrder.DESC else column.asc()
    stmt = stmt.order_by(order, Product.id).offset(params.offset).limit(params.limit)
    return list(db.scalars(stmt).unique()), total


def get_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise NotFoundError("Product not found", details={"id": product_id})
    return product


def create_product(db: Session, data: ProductCreate) -> Product:
    _ensure_unique_sku(db, data.sku)
    product = Product(
        sku=data.sku,
        name=data.name,
        category=_get_usable_category(db, data.category_id),
        base_unit=data.base_unit,
        minimum_stock=data.minimum_stock,
    )
    db.add(product)
    record_audit(db, AuditAction.CREATE, product)
    db.commit()
    return product


def update_product(db: Session, product_id: int, data: ProductUpdate) -> Product:
    product = get_product(db, product_id)
    changes = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}

    if "sku" in changes:
        _ensure_unique_sku(db, changes["sku"], exclude_id=product.id)
    if "category_id" in changes and changes["category_id"] != product.category_id:
        product.category = _get_usable_category(db, changes.pop("category_id"))
    changes.pop("category_id", None)

    for field, value in changes.items():
        setattr(product, field, value)
    record_audit(db, AuditAction.UPDATE, product)
    db.commit()
    return product


def set_product_status(db: Session, product_id: int, status: RecordStatus) -> Product:
    product = get_product(db, product_id)
    product.status = status
    record_audit(db, status_action(status), product)
    db.commit()
    return product
