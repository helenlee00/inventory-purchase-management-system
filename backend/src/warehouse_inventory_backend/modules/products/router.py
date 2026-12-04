from fastapi import APIRouter, Depends, status

from warehouse_inventory_backend.common.models import RecordStatus
from warehouse_inventory_backend.common.schemas import Page, Pagination, SortOrder
from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.auth.dependencies import (
    get_active_user,
    require_permission,
)
from warehouse_inventory_backend.modules.products import service
from warehouse_inventory_backend.modules.products.schemas import (
    ProductCreate,
    ProductRead,
    ProductSortField,
    ProductUpdate,
)

# Any logged-in user can read (WH picks products on receipts and issues);
# changes need MASTER_DATA_MANAGE. There is no DELETE: products are deactivated (BR-08).
router = APIRouter(prefix="/products", tags=["products"], dependencies=[Depends(get_active_user)])
can_manage = [Depends(require_permission("MASTER_DATA_MANAGE"))]


@router.get("", response_model=Page[ProductRead], summary="List products")
def list_products(
    db: DbSession,
    pagination: Pagination,
    search: str | None = None,
    category_id: int | None = None,
    status: RecordStatus | None = None,
    sort_by: ProductSortField = "name",
    sort_order: SortOrder = SortOrder.ASC,
) -> Page[ProductRead]:
    items, total = service.list_products(
        db, pagination, search, category_id, status, sort_by, sort_order
    )
    return Page[ProductRead].create(items, total, pagination)


@router.get("/{product_id}", response_model=ProductRead, summary="Get one product")
def get_product(product_id: int, db: DbSession) -> ProductRead:
    return ProductRead.model_validate(service.get_product(db, product_id))


@router.post(
    "",
    response_model=ProductRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=can_manage,
    summary="Create a product",
)
def create_product(data: ProductCreate, db: DbSession) -> ProductRead:
    return ProductRead.model_validate(service.create_product(db, data))


@router.patch(
    "/{product_id}",
    response_model=ProductRead,
    dependencies=can_manage,
    summary="Edit a product",
)
def update_product(product_id: int, data: ProductUpdate, db: DbSession) -> ProductRead:
    return ProductRead.model_validate(service.update_product(db, product_id, data))


@router.post(
    "/{product_id}/deactivate",
    response_model=ProductRead,
    dependencies=can_manage,
    summary="Deactivate (products are never deleted - BR-08)",
)
def deactivate_product(product_id: int, db: DbSession) -> ProductRead:
    product = service.set_product_status(db, product_id, RecordStatus.INACTIVE)
    return ProductRead.model_validate(product)


@router.post(
    "/{product_id}/activate",
    response_model=ProductRead,
    dependencies=can_manage,
    summary="Activate again",
)
def activate_product(product_id: int, db: DbSession) -> ProductRead:
    product = service.set_product_status(db, product_id, RecordStatus.ACTIVE)
    return ProductRead.model_validate(product)
