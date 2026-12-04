from fastapi import APIRouter, Depends

from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.auth.dependencies import (
    get_active_user,
    require_permission,
)
from warehouse_inventory_backend.modules.warehouses import service
from warehouse_inventory_backend.modules.warehouses.schemas import (
    WarehouseRead,
    WarehouseUpdate,
)

# Single-warehouse business: the warehouse is created by a migration, so there is
# no create/deactivate endpoint. Anyone logged in can read; editing needs
# MASTER_DATA_MANAGE.
router = APIRouter(
    prefix="/warehouses", tags=["warehouses"], dependencies=[Depends(get_active_user)]
)
can_manage = [Depends(require_permission("MASTER_DATA_MANAGE"))]


@router.get("", response_model=list[WarehouseRead], summary="List warehouses (just one)")
def list_warehouses(db: DbSession) -> list[WarehouseRead]:
    return [WarehouseRead.model_validate(w) for w in service.list_warehouses(db)]


@router.get("/{warehouse_id}", response_model=WarehouseRead, summary="Get the warehouse")
def get_warehouse(warehouse_id: int, db: DbSession) -> WarehouseRead:
    return WarehouseRead.model_validate(service.get_warehouse(db, warehouse_id))


@router.patch(
    "/{warehouse_id}",
    response_model=WarehouseRead,
    dependencies=can_manage,
    summary="Edit the warehouse name or address",
)
def update_warehouse(warehouse_id: int, data: WarehouseUpdate, db: DbSession) -> WarehouseRead:
    return WarehouseRead.model_validate(service.update_warehouse(db, warehouse_id, data))
