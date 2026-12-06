from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import AwareDatetime

from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.auth.dependencies import require_permission
from warehouse_inventory_backend.modules.inventory.models import MovementType
from warehouse_inventory_backend.modules.inventory.schemas import StockStatus
from warehouse_inventory_backend.modules.reports import service
from warehouse_inventory_backend.modules.reports.csv_export import csv_response
from warehouse_inventory_backend.modules.reports.schemas import (
    InventoryReportRow,
    MovementReportRow,
    ReceiptReportRow,
    SalesGroupBy,
    SalesReportRow,
)

# Reports need REPORT_VIEW (MGR). Every report returns JSON rows, or a CSV file for
# Excel/accounting with ?format=csv.
router = APIRouter(
    prefix="/reports",
    tags=["reports"],
    dependencies=[Depends(require_permission("REPORT_VIEW"))],
)
Format = Annotated[Literal["json", "csv"], Query(alias="format", description="json or csv")]
CSV_RESPONSE = {200: {"content": {"text/csv": {}}, "description": "JSON rows, or a CSV file"}}


@router.get(
    "/inventory",
    response_model=list[InventoryReportRow],
    responses=CSV_RESPONSE,
    summary="Stock of every product",
)
def inventory_report(
    db: DbSession,
    category_id: int | None = None,
    stock_status: StockStatus | None = None,
    file_format: Format = "json",
) -> list[InventoryReportRow] | Response:
    rows = [
        InventoryReportRow.model_validate(row)
        for row in service.inventory_report(db, category_id, stock_status)
    ]
    if file_format == "csv":
        return csv_response(rows, InventoryReportRow, "inventory-report")
    return rows


@router.get(
    "/movements",
    response_model=list[MovementReportRow],
    responses=CSV_RESPONSE,
    summary="Stock movements (in / out) over a period",
)
def movement_report(
    db: DbSession,
    product_id: int | None = None,
    movement_type: MovementType | None = None,
    date_from: AwareDatetime | None = None,
    date_to: AwareDatetime | None = None,
    file_format: Format = "json",
) -> list[MovementReportRow] | Response:
    rows = [
        MovementReportRow.model_validate(row)
        for row in service.movement_report(db, product_id, movement_type, date_from, date_to)
    ]
    if file_format == "csv":
        return csv_response(rows, MovementReportRow, "movement-report")
    return rows


@router.get(
    "/sales",
    response_model=list[SalesReportRow],
    responses=CSV_RESPONSE,
    summary="Quantity sold per product and day / week / month",
)
def sales_report(
    db: DbSession,
    group_by: SalesGroupBy = SalesGroupBy.DAY,
    date_from: date | None = None,
    date_to: date | None = None,
    file_format: Format = "json",
) -> list[SalesReportRow] | Response:
    rows = [
        SalesReportRow.model_validate(row)
        for row in service.sales_report(db, group_by, date_from, date_to)
    ]
    if file_format == "csv":
        return csv_response(rows, SalesReportRow, "sales-report")
    return rows


@router.get(
    "/goods-receipts",
    response_model=list[ReceiptReportRow],
    responses=CSV_RESPONSE,
    summary="Confirmed goods receipts by supplier and period",
)
def receipt_report(
    db: DbSession,
    supplier_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    file_format: Format = "json",
) -> list[ReceiptReportRow] | Response:
    rows = [
        ReceiptReportRow.model_validate(row)
        for row in service.receipt_report(db, supplier_id, date_from, date_to)
    ]
    if file_format == "csv":
        return csv_response(rows, ReceiptReportRow, "goods-receipt-report")
    return rows
