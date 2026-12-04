from fastapi import APIRouter, Depends, status

from warehouse_inventory_backend.common.models import RecordStatus
from warehouse_inventory_backend.common.schemas import Page, Pagination, SortOrder
from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.auth.dependencies import (
    get_active_user,
    require_permission,
)
from warehouse_inventory_backend.modules.suppliers import service
from warehouse_inventory_backend.modules.suppliers.schemas import (
    SupplierCreate,
    SupplierRead,
    SupplierSortField,
    SupplierUpdate,
)

# Any logged-in user can read (WH picks a supplier on a goods receipt);
# changes need MASTER_DATA_MANAGE.
router = APIRouter(prefix="/suppliers", tags=["suppliers"], dependencies=[Depends(get_active_user)])
can_manage = [Depends(require_permission("MASTER_DATA_MANAGE"))]


@router.get("", response_model=Page[SupplierRead], summary="List suppliers")
def list_suppliers(
    db: DbSession,
    pagination: Pagination,
    search: str | None = None,
    status: RecordStatus | None = None,
    sort_by: SupplierSortField = "name",
    sort_order: SortOrder = SortOrder.ASC,
) -> Page[SupplierRead]:
    items, total = service.list_suppliers(db, pagination, search, status, sort_by, sort_order)
    return Page[SupplierRead].create(items, total, pagination)


@router.get("/{supplier_id}", response_model=SupplierRead, summary="Get one supplier")
def get_supplier(supplier_id: int, db: DbSession) -> SupplierRead:
    return SupplierRead.model_validate(service.get_supplier(db, supplier_id))


@router.post(
    "",
    response_model=SupplierRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=can_manage,
    summary="Create a supplier",
)
def create_supplier(data: SupplierCreate, db: DbSession) -> SupplierRead:
    return SupplierRead.model_validate(service.create_supplier(db, data))


@router.patch(
    "/{supplier_id}",
    response_model=SupplierRead,
    dependencies=can_manage,
    summary="Edit a supplier",
)
def update_supplier(supplier_id: int, data: SupplierUpdate, db: DbSession) -> SupplierRead:
    return SupplierRead.model_validate(service.update_supplier(db, supplier_id, data))


@router.post(
    "/{supplier_id}/deactivate",
    response_model=SupplierRead,
    dependencies=can_manage,
    summary="Deactivate (suppliers are never deleted - BR-08)",
)
def deactivate_supplier(supplier_id: int, db: DbSession) -> SupplierRead:
    supplier = service.set_supplier_status(db, supplier_id, RecordStatus.INACTIVE)
    return SupplierRead.model_validate(supplier)


@router.post(
    "/{supplier_id}/activate",
    response_model=SupplierRead,
    dependencies=can_manage,
    summary="Activate again",
)
def activate_supplier(supplier_id: int, db: DbSession) -> SupplierRead:
    supplier = service.set_supplier_status(db, supplier_id, RecordStatus.ACTIVE)
    return SupplierRead.model_validate(supplier)
