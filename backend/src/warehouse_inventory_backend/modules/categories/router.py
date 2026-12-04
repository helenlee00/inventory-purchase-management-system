from fastapi import APIRouter, Depends, status

from warehouse_inventory_backend.common.models import RecordStatus
from warehouse_inventory_backend.common.schemas import Page, Pagination, SortOrder
from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.auth.dependencies import (
    get_active_user,
    require_permission,
)
from warehouse_inventory_backend.modules.categories import service
from warehouse_inventory_backend.modules.categories.schemas import (
    CategoryCreate,
    CategoryRead,
    CategorySortField,
    CategoryUpdate,
)

# Any logged-in user can read (WH picks categories on forms); changes need MASTER_DATA_MANAGE.
router = APIRouter(
    prefix="/categories", tags=["categories"], dependencies=[Depends(get_active_user)]
)
can_manage = [Depends(require_permission("MASTER_DATA_MANAGE"))]


@router.get("", response_model=Page[CategoryRead], summary="List categories")
def list_categories(
    db: DbSession,
    pagination: Pagination,
    search: str | None = None,
    status: RecordStatus | None = None,
    sort_by: CategorySortField = "name",
    sort_order: SortOrder = SortOrder.ASC,
) -> Page[CategoryRead]:
    items, total = service.list_categories(db, pagination, search, status, sort_by, sort_order)
    return Page[CategoryRead].create(items, total, pagination)


@router.get("/{category_id}", response_model=CategoryRead, summary="Get one category")
def get_category(category_id: int, db: DbSession) -> CategoryRead:
    return CategoryRead.model_validate(service.get_category(db, category_id))


@router.post(
    "",
    response_model=CategoryRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=can_manage,
    summary="Create a category",
)
def create_category(data: CategoryCreate, db: DbSession) -> CategoryRead:
    return CategoryRead.model_validate(service.create_category(db, data))


@router.patch(
    "/{category_id}",
    response_model=CategoryRead,
    dependencies=can_manage,
    summary="Edit a category",
)
def update_category(category_id: int, data: CategoryUpdate, db: DbSession) -> CategoryRead:
    return CategoryRead.model_validate(service.update_category(db, category_id, data))


@router.post(
    "/{category_id}/deactivate",
    response_model=CategoryRead,
    dependencies=can_manage,
    summary="Deactivate (categories are never deleted)",
)
def deactivate_category(category_id: int, db: DbSession) -> CategoryRead:
    category = service.set_category_status(db, category_id, RecordStatus.INACTIVE)
    return CategoryRead.model_validate(category)


@router.post(
    "/{category_id}/activate",
    response_model=CategoryRead,
    dependencies=can_manage,
    summary="Activate again",
)
def activate_category(category_id: int, db: DbSession) -> CategoryRead:
    category = service.set_category_status(db, category_id, RecordStatus.ACTIVE)
    return CategoryRead.model_validate(category)
