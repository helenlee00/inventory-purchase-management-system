from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, status

from warehouse_inventory_backend.common.schemas import Page, Pagination
from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.auth.dependencies import require_permission
from warehouse_inventory_backend.modules.stock_issues import service
from warehouse_inventory_backend.modules.stock_issues.models import IssueStatus, IssueType
from warehouse_inventory_backend.modules.stock_issues.schemas import (
    StockIssueCreate,
    StockIssueRead,
    StockIssueUpdate,
)
from warehouse_inventory_backend.modules.users.models import User

# Reading needs INVENTORY_VIEW (WH and MGR). Creating, editing, confirming and
# cancelling need STOCK_ISSUE_MANAGE (WH). There is no DELETE (BR-02).
router = APIRouter(
    prefix="/stock-issues",
    tags=["stock-issues"],
    dependencies=[Depends(require_permission("INVENTORY_VIEW"))],
)
IssueManager = Annotated[User, Depends(require_permission("STOCK_ISSUE_MANAGE"))]


@router.get("", response_model=Page[StockIssueRead], summary="List stock issues")
def list_issues(
    db: DbSession,
    pagination: Pagination,
    issue_type: IssueType | None = None,
    product_id: int | None = None,
    status: IssueStatus | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> Page[StockIssueRead]:
    items, total = service.list_issues(
        db, pagination, issue_type, product_id, status, date_from, date_to
    )
    return Page[StockIssueRead].create(items, total, pagination)


@router.get("/{issue_id}", response_model=StockIssueRead, summary="Get one stock issue")
def get_issue(issue_id: int, db: DbSession) -> StockIssueRead:
    return StockIssueRead.model_validate(service.get_issue(db, issue_id))


@router.post(
    "",
    response_model=StockIssueRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a draft issue (stock does not change yet)",
)
def create_issue(data: StockIssueCreate, db: DbSession, user: IssueManager) -> StockIssueRead:
    return StockIssueRead.model_validate(service.create_issue(db, data, user.id))


@router.patch("/{issue_id}", response_model=StockIssueRead, summary="Edit a draft issue")
def update_issue(
    issue_id: int, data: StockIssueUpdate, db: DbSession, _: IssueManager
) -> StockIssueRead:
    return StockIssueRead.model_validate(service.update_issue(db, issue_id, data))


@router.post(
    "/{issue_id}/confirm",
    response_model=StockIssueRead,
    summary="Confirm: take every line out of stock",
)
def confirm_issue(issue_id: int, db: DbSession, user: IssueManager) -> StockIssueRead:
    return StockIssueRead.model_validate(service.confirm_issue(db, issue_id, user.id))


@router.post(
    "/{issue_id}/cancel",
    response_model=StockIssueRead,
    summary="Cancel a draft issue",
)
def cancel_issue(issue_id: int, db: DbSession, _: IssueManager) -> StockIssueRead:
    return StockIssueRead.model_validate(service.cancel_issue(db, issue_id))
