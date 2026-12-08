from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from warehouse_inventory_backend.common.models import TimestampMixin
from warehouse_inventory_backend.core.database import Base
from warehouse_inventory_backend.modules.goods_receipts.models import MONEY
from warehouse_inventory_backend.modules.inventory.models import QUANTITY
from warehouse_inventory_backend.modules.products.models import Product
from warehouse_inventory_backend.modules.users.models import User


class IssueType(StrEnum):
    SALE = "SALE"
    DAMAGED_EXPIRED = "DAMAGED_EXPIRED"
    INTERNAL_USE = "INTERNAL_USE"
    OTHER = "OTHER"


class IssueStatus(StrEnum):
    DRAFT = "DRAFT"  # can be edited or cancelled; does not touch stock
    PENDING_APPROVAL = "PENDING_APPROVAL"  # not a sale: waiting for a manager; stock unchanged
    CONFIRMED = "CONFIRMED"  # sale confirmed by WH: stock was taken out (BR-02)
    APPROVED = "APPROVED"  # not a sale, approved by a manager: stock was taken out
    REJECTED = "REJECTED"  # not a sale, refused by a manager: stock never changed; final
    CANCELLED = "CANCELLED"  # draft that was dropped; kept for history


class StockIssue(TimestampMixin, Base):
    """Goods leaving the warehouse: a sale, damaged/expired goods, internal use or other.
    No customer is stored, not even for a sale (BR-06)."""

    __tablename__ = "stock_issues"
    __table_args__ = (
        CheckConstraint(
            "status IN ('DRAFT', 'PENDING_APPROVAL', 'CONFIRMED', 'APPROVED', 'REJECTED',"
            " 'CANCELLED')",
            name="status_valid",
        ),
        # A sale is confirmed by WH; every other type goes through a manager.
        CheckConstraint(
            "CASE WHEN issue_type = 'SALE'"
            " THEN status NOT IN ('PENDING_APPROVAL', 'APPROVED', 'REJECTED')"
            " ELSE status <> 'CONFIRMED' END",
            name="status_matches_type",
        ),
        CheckConstraint(
            "status <> 'REJECTED' OR rejection_reason IS NOT NULL",
            name="rejection_reason_required",
        ),
        CheckConstraint(
            "issue_type IN ('SALE', 'DAMAGED_EXPIRED', 'INTERNAL_USE', 'OTHER')",
            name="issue_type_valid",
        ),
        # BR-05: every issue that is not a sale needs a reason.
        CheckConstraint("issue_type = 'SALE' OR reason IS NOT NULL", name="reason_required"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    issue_date: Mapped[date] = mapped_column(Date, index=True)
    issue_type: Mapped[str] = mapped_column(String(20), index=True)
    reason: Mapped[str | None] = mapped_column(String(300))
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(20), default=IssueStatus.DRAFT, server_default=IssueStatus.DRAFT.value
    )
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    # Sales: confirmed by warehouse staff.
    confirmed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Other types: submitted by warehouse staff, then approved or rejected by a manager.
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejected_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[str | None] = mapped_column(String(300))

    creator: Mapped[User] = relationship(foreign_keys=[created_by], lazy="joined")
    approver: Mapped[User | None] = relationship(foreign_keys=[approved_by], lazy="joined")
    rejecter: Mapped[User | None] = relationship(foreign_keys=[rejected_by], lazy="joined")
    lines: Mapped[list["StockIssueLine"]] = relationship(
        cascade="all, delete-orphan", order_by="StockIssueLine.id", lazy="selectin"
    )
    # Photos of the goods that leave (required unless the issue is a sale). Metadata
    # only here: the image bytes are loaded on demand.
    attachments: Mapped[list["StockIssueAttachment"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="StockIssueAttachment.id",
        lazy="selectin",
    )

    @property
    def code(self) -> str:
        """Human-friendly number shown on screen and on paper, e.g. SI-000042."""
        return f"SI-{self.id:06d}"

    @property
    def created_by_name(self) -> str:
        return self.creator.full_name

    @property
    def approved_by_name(self) -> str | None:
        return self.approver.full_name if self.approver else None

    @property
    def rejected_by_name(self) -> str | None:
        return self.rejecter.full_name if self.rejecter else None

    @property
    def total_quantity(self) -> Decimal:
        return sum((line.quantity for line in self.lines), Decimal(0))


class StockIssueLine(Base):
    __tablename__ = "stock_issue_lines"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("selling_price >= 0", name="selling_price_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    issue_id: Mapped[int] = mapped_column(
        ForeignKey("stock_issues.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    # Optional, and only for sales: price per base unit.
    selling_price: Mapped[Decimal | None] = mapped_column(MONEY)

    product: Mapped[Product] = relationship(lazy="joined")

    @property
    def sku(self) -> str:
        return self.product.sku

    @property
    def product_name(self) -> str:
        return self.product.name

    @property
    def base_unit(self) -> str:
        return self.product.base_unit


class StockIssueAttachment(Base):
    """A photo of the goods that leave the warehouse, kept as evidence for the manager
    who approves the issue (e.g. the damaged or expired goods). Stored in the database
    so it survives redeploys and is part of every database backup."""

    __tablename__ = "stock_issue_attachments"
    __table_args__ = (CheckConstraint("size_bytes > 0", name="size_bytes_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    issue_id: Mapped[int] = mapped_column(
        ForeignKey("stock_issues.id", ondelete="CASCADE"), index=True
    )
    file_name: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(50))  # detected from the bytes
    size_bytes: Mapped[int] = mapped_column(Integer)
    caption: Mapped[str | None] = mapped_column(String(200))
    # deferred: lists of issues never load the image bytes, only the file endpoint does.
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    uploader: Mapped[User] = relationship(lazy="joined")

    @property
    def uploaded_by_name(self) -> str:
        return self.uploader.full_name
