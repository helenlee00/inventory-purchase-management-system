from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, String, Text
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
    CONFIRMED = "CONFIRMED"  # stock was taken out; cannot be changed any more (BR-02)
    CANCELLED = "CANCELLED"  # draft that was dropped; kept for history


class StockIssue(TimestampMixin, Base):
    """Goods leaving the warehouse: a sale, damaged/expired goods, internal use or other.
    No customer is stored, not even for a sale (BR-06)."""

    __tablename__ = "stock_issues"
    __table_args__ = (
        CheckConstraint("status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')", name="status_valid"),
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
        String(10), default=IssueStatus.DRAFT, server_default=IssueStatus.DRAFT.value
    )
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    confirmed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    creator: Mapped[User] = relationship(foreign_keys=[created_by], lazy="joined")
    lines: Mapped[list["StockIssueLine"]] = relationship(
        cascade="all, delete-orphan", order_by="StockIssueLine.id", lazy="selectin"
    )

    @property
    def code(self) -> str:
        """Human-friendly number shown on screen and on paper, e.g. SI-000042."""
        return f"SI-{self.id:06d}"

    @property
    def created_by_name(self) -> str:
        return self.creator.full_name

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
