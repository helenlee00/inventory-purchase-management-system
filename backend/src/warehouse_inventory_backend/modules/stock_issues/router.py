from datetime import date
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status

from warehouse_inventory_backend.common.schemas import Page, Pagination
from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.auth.dependencies import require_permission
from warehouse_inventory_backend.modules.stock_issues import service
from warehouse_inventory_backend.modules.stock_issues.models import IssueStatus, IssueType
from warehouse_inventory_backend.modules.stock_issues.schemas import (
    AttachmentRead,
    StockIssueCreate,
    StockIssueRead,
    StockIssueReject,
    StockIssueUpdate,
)
from warehouse_inventory_backend.modules.users.models import User

# Reading (photos included) needs INVENTORY_VIEW (WH and MGR). Creating, editing,
# photos, confirming a sale, submitting the other types and cancelling need
# STOCK_ISSUE_MANAGE (WH). Approving and rejecting need STOCK_ISSUE_APPROVE (MGR).
# There is no DELETE of an issue (BR-02).
router = APIRouter(
    prefix="/stock-issues",
    tags=["stock-issues"],
    dependencies=[Depends(require_permission("INVENTORY_VIEW"))],
)
IssueManager = Annotated[User, Depends(require_permission("STOCK_ISSUE_MANAGE"))]
IssueApprover = Annotated[User, Depends(require_permission("STOCK_ISSUE_APPROVE"))]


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
    summary="Confirm a sale: take every line out of stock",
)
def confirm_issue(issue_id: int, db: DbSession, user: IssueManager) -> StockIssueRead:
    return StockIssueRead.model_validate(service.confirm_issue(db, issue_id, user.id))


@router.post(
    "/{issue_id}/submit",
    response_model=StockIssueRead,
    summary="Submit an issue that is not a sale for a manager's approval (stock unchanged)",
)
def submit_issue(issue_id: int, db: DbSession, _: IssueManager) -> StockIssueRead:
    return StockIssueRead.model_validate(service.submit_issue(db, issue_id))


@router.post(
    "/{issue_id}/approve",
    response_model=StockIssueRead,
    summary="Approve a pending issue: take every line out of stock",
)
def approve_issue(issue_id: int, db: DbSession, user: IssueApprover) -> StockIssueRead:
    return StockIssueRead.model_validate(service.approve_issue(db, issue_id, user.id))


@router.post(
    "/{issue_id}/reject",
    response_model=StockIssueRead,
    summary="Reject a pending issue (final, stock unchanged)",
)
def reject_issue(
    issue_id: int, data: StockIssueReject, db: DbSession, user: IssueApprover
) -> StockIssueRead:
    return StockIssueRead.model_validate(service.reject_issue(db, issue_id, data.reason, user.id))


@router.post(
    "/{issue_id}/cancel",
    response_model=StockIssueRead,
    summary="Cancel a draft issue",
)
def cancel_issue(issue_id: int, db: DbSession, _: IssueManager) -> StockIssueRead:
    return StockIssueRead.model_validate(service.cancel_issue(db, issue_id))


@router.post(
    "/{issue_id}/attachments",
    response_model=AttachmentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Attach a photo as evidence to a draft issue (PNG, JPEG or WebP, max 5 MB)",
)
def add_attachment(
    issue_id: int,
    db: DbSession,
    user: IssueManager,
    file: Annotated[UploadFile, File(description="PNG, JPEG or WebP photo, up to 5 MB")],
    caption: Annotated[str | None, Form(max_length=200)] = None,
) -> AttachmentRead:
    # Read one byte more than allowed: enough to know the file is too big.
    data = file.file.read(service.MAX_ATTACHMENT_BYTES + 1)
    attachment = service.add_attachment(db, issue_id, data, file.filename, caption, user.id)
    return AttachmentRead.model_validate(attachment)


@router.get(
    "/{issue_id}/attachments/{attachment_id}",
    response_class=Response,
    responses={200: {"content": {"image/*": {}}, "description": "The photo"}},
    summary="Download a photo of an issue",
)
def get_attachment(issue_id: int, attachment_id: int, db: DbSession) -> Response:
    attachment = service.get_attachment(db, issue_id, attachment_id)
    return Response(
        content=attachment.data,
        media_type=attachment.content_type,
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(attachment.file_name)}",
            "Cache-Control": "private, max-age=3600",
            # Only ever shown as an image, never run as a page.
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'",
        },
    )


@router.delete(
    "/{issue_id}/attachments/{attachment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a photo from a draft issue",
)
def delete_attachment(issue_id: int, attachment_id: int, db: DbSession, _: IssueManager) -> None:
    service.delete_attachment(db, issue_id, attachment_id)
