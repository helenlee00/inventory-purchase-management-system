import re
from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from warehouse_inventory_backend.common.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
)
from warehouse_inventory_backend.common.models import RecordStatus
from warehouse_inventory_backend.common.schemas import PageParams
from warehouse_inventory_backend.modules.audit_logs.models import AuditAction
from warehouse_inventory_backend.modules.audit_logs.service import record_audit
from warehouse_inventory_backend.modules.inventory.models import MovementType
from warehouse_inventory_backend.modules.inventory.service import (
    InsufficientStockError,
    apply_stock_change,
)
from warehouse_inventory_backend.modules.products.models import Product
from warehouse_inventory_backend.modules.stock_issues.models import (
    IssueStatus,
    IssueType,
    StockIssue,
    StockIssueAttachment,
    StockIssueLine,
)
from warehouse_inventory_backend.modules.stock_issues.schemas import (
    IssueLineIn,
    StockIssueCreate,
    StockIssueUpdate,
)
from warehouse_inventory_backend.modules.warehouses.service import get_default_warehouse


class IssueNotDraftError(ConflictError):
    code = "ISSUE_NOT_DRAFT"
    message = "Only a draft issue can be changed"


class IssueNotPendingError(ConflictError):
    code = "ISSUE_NOT_PENDING"
    message = "Only an issue waiting for approval can be approved or rejected"


class ApprovalRequiredError(BadRequestError):
    code = "APPROVAL_REQUIRED"
    message = "Only a sale is confirmed directly: submit this issue for a manager's approval"


class SaleNeedsNoApprovalError(BadRequestError):
    code = "SALE_NEEDS_NO_APPROVAL"
    message = "A sale is confirmed directly by warehouse staff, not sent for approval"


class EvidenceRequiredError(BadRequestError):
    code = "EVIDENCE_REQUIRED"
    message = "Attach at least one photo: it is required for every issue that is not a sale"


# Evidence photos (owner decision: kept in the database; required before an issue that
# is not a sale is submitted for approval, optional on a sale).
PHOTO_REQUIRED_TYPES = frozenset(IssueType) - {IssueType.SALE}
MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024
MAX_ATTACHMENTS = 10


def _check_issue_date(value: date) -> date:
    if value > date.today():
        raise BadRequestError("Issue date cannot be in the future", details={"field": "issue_date"})
    return value


def _check_product(product: Product | None, index: int) -> Product:
    field = f"lines.{index}.product_id"  # same path style as 422 errors
    if product is None:
        raise BadRequestError("Product does not exist", details={"field": field})
    if product.status != RecordStatus.ACTIVE:
        raise BadRequestError("Product is inactive", details={"field": field})
    return product


def _build_lines(db: Session, lines: list[IssueLineIn]) -> list[StockIssueLine]:
    seen: set[int] = set()
    result = []
    for index, line in enumerate(lines):
        if line.product_id in seen:
            raise BadRequestError(
                "This product is already on another line",
                details={"field": f"lines.{index}.product_id"},
            )
        seen.add(line.product_id)
        result.append(
            StockIssueLine(
                product=_check_product(db.get(Product, line.product_id), index),
                quantity=line.quantity,
                selling_price=line.selling_price,
            )
        )
    return result


def _check_type_rules(issue: StockIssue) -> None:
    """Rules that depend on the issue type. Checked after every create/edit, because
    an edit may change the type without touching the reason or the lines."""
    if issue.issue_type == IssueType.SALE:
        return
    if issue.reason is None:  # BR-05
        raise BadRequestError(
            "A reason is required unless the issue is a sale", details={"field": "reason"}
        )
    for index, line in enumerate(issue.lines):
        if line.selling_price is not None:
            raise BadRequestError(
                "Selling price applies only to sales",
                details={"field": f"lines.{index}.selling_price"},
            )


def _lock(
    db: Session, issue_id: int, status: IssueStatus, error: type[ConflictError]
) -> StockIssue:
    """Lock the issue until commit, then check its status. Two clicks on "Confirm" (or
    "Approve") at the same time run one after the other: the second one gets 409, so
    stock is never taken out twice."""
    locked = db.scalar(select(StockIssue.id).where(StockIssue.id == issue_id).with_for_update())
    if locked is None:
        raise NotFoundError("Stock issue not found", details={"id": issue_id})
    issue = db.get(StockIssue, issue_id, populate_existing=True)
    if issue.status != status:
        raise error(details={"status": issue.status})
    return issue


def _lock_draft(db: Session, issue_id: int) -> StockIssue:
    return _lock(db, issue_id, IssueStatus.DRAFT, IssueNotDraftError)


def _lock_pending(db: Session, issue_id: int) -> StockIssue:
    return _lock(db, issue_id, IssueStatus.PENDING_APPROVAL, IssueNotPendingError)


def _take_out_stock(db: Session, issue: StockIssue, user_id: int) -> dict[str, dict]:
    """Take every line out of stock. If any line has not enough stock, the error rolls
    back the whole transaction: nothing is taken out (BR-03, NFR-020). Returns the stock
    before/after of every product, for the audit log."""
    stock = {}
    for index, line in enumerate(issue.lines):
        # A product may have been deactivated since the draft was saved.
        _check_product(line.product, index)
        try:
            movement = apply_stock_change(
                db,
                product_id=line.product_id,
                warehouse_id=issue.warehouse_id,
                quantity_change=-line.quantity,
                movement_type=MovementType.ISSUE,
                created_by=user_id,
                document_id=issue.id,
                note=issue.code,
            )
        except InsufficientStockError as error:
            # Say which line failed, so the form can highlight it.
            raise InsufficientStockError(
                f"Not enough stock for {line.sku}: {error.details['available']:g} available,"
                f" {error.details['requested']:g} requested",
                details={**error.details, "field": f"lines.{index}.quantity"},
            ) from error
        stock[f"stock.{line.sku}"] = {
            "old": movement.balance_after - movement.quantity_change,
            "new": movement.balance_after,
        }
    return stock


def list_issues(
    db: Session,
    params: PageParams,
    issue_type: IssueType | None,
    product_id: int | None,
    status: IssueStatus | None,
    date_from: date | None,
    date_to: date | None,
) -> tuple[list[StockIssue], int]:
    """Search by date, type and product, newest first."""
    stmt = select(StockIssue)
    if issue_type:
        stmt = stmt.where(StockIssue.issue_type == issue_type)
    if product_id is not None:
        stmt = stmt.where(StockIssue.lines.any(StockIssueLine.product_id == product_id))
    if status:
        stmt = stmt.where(StockIssue.status == status)
    if date_from:
        stmt = stmt.where(StockIssue.issue_date >= date_from)
    if date_to:
        stmt = stmt.where(StockIssue.issue_date <= date_to)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = (
        stmt.order_by(StockIssue.issue_date.desc(), StockIssue.id.desc())
        .offset(params.offset)
        .limit(params.limit)
    )
    return list(db.scalars(stmt).unique()), total


def get_issue(db: Session, issue_id: int) -> StockIssue:
    issue = db.get(StockIssue, issue_id)
    if issue is None:
        raise NotFoundError("Stock issue not found", details={"id": issue_id})
    return issue


def create_issue(db: Session, data: StockIssueCreate, user_id: int) -> StockIssue:
    """Save a DRAFT. Stock does not change until the issue is confirmed (sale) or
    approved (other types), so stock is only checked then (BR-03)."""
    issue = StockIssue(
        warehouse_id=get_default_warehouse(db).id,
        issue_type=data.issue_type,
        issue_date=_check_issue_date(data.issue_date or date.today()),
        reason=data.reason,
        note=data.note,
        created_by=user_id,
        lines=_build_lines(db, data.lines),
    )
    _check_type_rules(issue)
    db.add(issue)
    record_audit(db, AuditAction.CREATE, issue, reason=issue.reason)
    db.commit()
    return issue


def update_issue(db: Session, issue_id: int, data: StockIssueUpdate) -> StockIssue:
    issue = _lock_draft(db, issue_id)
    changes = data.model_dump(exclude_unset=True)

    if changes.get("issue_type") is not None:
        issue.issue_type = changes["issue_type"]
    if changes.get("issue_date") is not None:
        issue.issue_date = _check_issue_date(changes["issue_date"])
    if "reason" in changes:
        issue.reason = data.reason
    if "note" in changes:
        issue.note = data.note
    if data.lines is not None:
        issue.lines = _build_lines(db, data.lines)  # old lines are deleted
    _check_type_rules(issue)
    record_audit(db, AuditAction.UPDATE, issue, reason=issue.reason)
    db.commit()
    return issue


def confirm_issue(db: Session, issue_id: int, user_id: int) -> StockIssue:
    """Sales only: take every line out of stock and lock the issue, all in one
    transaction (NFR-020). Other types are submitted for approval instead."""
    issue = _lock_draft(db, issue_id)
    if issue.issue_type != IssueType.SALE:
        raise ApprovalRequiredError(details={"issue_type": issue.issue_type})
    stock = _take_out_stock(db, issue, user_id)
    issue.status = IssueStatus.CONFIRMED
    issue.confirmed_by = user_id
    issue.confirmed_at = datetime.now(UTC)
    record_audit(db, AuditAction.CONFIRM, issue, reason=issue.reason, extra_changes=stock)
    db.commit()
    return issue


def submit_issue(db: Session, issue_id: int) -> StockIssue:
    """Send an issue that is not a sale to the managers. It needs a reason and at least
    one photo. Stock does not change: it is taken out only when a manager approves."""
    issue = _lock_draft(db, issue_id)
    if issue.issue_type == IssueType.SALE:
        raise SaleNeedsNoApprovalError()
    _check_type_rules(issue)  # the reason
    if not issue.attachments:
        raise EvidenceRequiredError(details={"field": "attachments"})
    issue.status = IssueStatus.PENDING_APPROVAL
    issue.submitted_at = datetime.now(UTC)
    record_audit(db, AuditAction.SUBMIT, issue, reason=issue.reason)
    db.commit()
    return issue


def approve_issue(db: Session, issue_id: int, user_id: int) -> StockIssue:
    """Manager: check the stock again and take every line out, all or nothing. If a
    line has not enough stock now, the approval fails and the issue stays pending."""
    issue = _lock_pending(db, issue_id)
    stock = _take_out_stock(db, issue, user_id)
    issue.status = IssueStatus.APPROVED
    issue.approved_by = user_id
    issue.approved_at = datetime.now(UTC)
    record_audit(db, AuditAction.APPROVE, issue, reason=issue.reason, extra_changes=stock)
    db.commit()
    db.expire(issue, ["approver"])  # load the manager's name for the response
    return issue


def reject_issue(db: Session, issue_id: int, reason: str, user_id: int) -> StockIssue:
    """Manager: refuse the issue. Final: stock never changes and no movement is made.
    Warehouse staff create a new issue if the goods still have to leave."""
    issue = _lock_pending(db, issue_id)
    issue.status = IssueStatus.REJECTED
    issue.rejected_by = user_id
    issue.rejected_at = datetime.now(UTC)
    issue.rejection_reason = reason
    record_audit(db, AuditAction.REJECT, issue, reason=reason)
    db.commit()
    db.expire(issue, ["rejecter"])  # load the manager's name for the response
    return issue


def cancel_issue(db: Session, issue_id: int) -> StockIssue:
    """Drop a draft. It is kept (not deleted) so the history stays complete."""
    issue = _lock_draft(db, issue_id)
    issue.status = IssueStatus.CANCELLED
    record_audit(db, AuditAction.CANCEL, issue, reason=issue.reason)
    db.commit()
    return issue


# ---- evidence photos ---------------------------------------------------------------
def _image_type(data: bytes) -> str | None:
    """The real type, from the first bytes: the file name and the browser can lie."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _safe_file_name(name: str | None) -> str:
    """Keep only the last part of the name (no folders) and drop control characters."""
    base = re.split(r"[\\/]", name or "")[-1]
    base = re.sub(r"[\x00-\x1f\x7f]", "", base).strip()
    return base[:255] or "photo"


def add_attachment(
    db: Session,
    issue_id: int,
    data: bytes,
    file_name: str | None,
    caption: str | None,
    user_id: int,
) -> StockIssueAttachment:
    """Attach a photo to a draft issue. `data` may hold one byte more than the limit:
    that is how the caller tells us the file is too big without reading all of it."""
    issue = _lock_draft(db, issue_id)
    if not data:
        raise BadRequestError("The file is empty", details={"field": "file"})
    if len(data) > MAX_ATTACHMENT_BYTES:
        raise BadRequestError(
            f"The photo is larger than {MAX_ATTACHMENT_BYTES // (1024 * 1024)} MB",
            details={"field": "file"},
        )
    content_type = _image_type(data)
    if content_type is None:
        raise BadRequestError("Only PNG, JPEG or WebP photos", details={"field": "file"})
    if len(issue.attachments) >= MAX_ATTACHMENTS:
        raise BadRequestError(
            f"An issue can have at most {MAX_ATTACHMENTS} photos", details={"field": "file"}
        )

    attachment = StockIssueAttachment(
        issue_id=issue.id,
        file_name=_safe_file_name(file_name),
        content_type=content_type,
        size_bytes=len(data),
        caption=(caption or "").strip() or None,
        data=data,
        uploaded_by=user_id,
    )
    db.add(attachment)
    record_audit(
        db,
        AuditAction.UPDATE,
        issue,
        reason=issue.reason,
        extra_changes={"attachment": {"old": None, "new": attachment.file_name}},
    )
    db.commit()
    return attachment


def get_attachment(db: Session, issue_id: int, attachment_id: int) -> StockIssueAttachment:
    attachment = db.get(StockIssueAttachment, attachment_id)
    if attachment is None or attachment.issue_id != issue_id:
        raise NotFoundError("Photo not found", details={"id": attachment_id})
    return attachment


def delete_attachment(db: Session, issue_id: int, attachment_id: int) -> None:
    """Remove a photo from a draft issue. Photos of a confirmed issue are evidence
    and stay forever."""
    issue = _lock_draft(db, issue_id)
    attachment = get_attachment(db, issue_id, attachment_id)
    db.delete(attachment)
    record_audit(
        db,
        AuditAction.UPDATE,
        issue,
        reason=issue.reason,
        extra_changes={"attachment": {"old": attachment.file_name, "new": None}},
    )
    db.commit()
