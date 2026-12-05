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


def _lock_draft(db: Session, issue_id: int) -> StockIssue:
    """Lock the issue until commit, then check it is still a draft. Two clicks on
    "Confirm" at the same time run one after the other: the second one gets 409."""
    locked = db.scalar(select(StockIssue.id).where(StockIssue.id == issue_id).with_for_update())
    if locked is None:
        raise NotFoundError("Stock issue not found", details={"id": issue_id})
    issue = db.get(StockIssue, issue_id, populate_existing=True)
    if issue.status != IssueStatus.DRAFT:
        raise IssueNotDraftError(details={"status": issue.status})
    return issue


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
    """Save a DRAFT. Stock does not change until the issue is confirmed, so stock is
    only checked then (BR-03)."""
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
    """Take every line out of stock and lock the issue, all in one transaction
    (NFR-020). If any line has not enough stock, nothing is taken out (BR-03)."""
    issue = _lock_draft(db, issue_id)
    stock = {}  # stock before/after of every product, for the audit log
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

    issue.status = IssueStatus.CONFIRMED
    issue.confirmed_by = user_id
    issue.confirmed_at = datetime.now(UTC)
    record_audit(db, AuditAction.CONFIRM, issue, reason=issue.reason, extra_changes=stock)
    db.commit()
    return issue


def cancel_issue(db: Session, issue_id: int) -> StockIssue:
    """Drop a draft. It is kept (not deleted) so the history stays complete."""
    issue = _lock_draft(db, issue_id)
    issue.status = IssueStatus.CANCELLED
    record_audit(db, AuditAction.CANCEL, issue, reason=issue.reason)
    db.commit()
    return issue
