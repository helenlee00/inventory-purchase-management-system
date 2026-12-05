from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from warehouse_inventory_backend.common.models import TimestampMixin
from warehouse_inventory_backend.core.database import Base
from warehouse_inventory_backend.modules.inventory.models import QUANTITY
from warehouse_inventory_backend.modules.products.models import Product
from warehouse_inventory_backend.modules.suppliers.models import Supplier
from warehouse_inventory_backend.modules.users.models import User

MONEY = Numeric(14, 2)  # currency and precision still to be confirmed by BA


class ReceiptStatus(StrEnum):
    DRAFT = "DRAFT"  # can be edited or cancelled; does not touch stock
    CONFIRMED = "CONFIRMED"  # stock was added; cannot be changed any more (BR-02)
    CANCELLED = "CANCELLED"  # draft that was dropped; kept for history


class GoodsReceipt(TimestampMixin, Base):
    """Goods received directly from a supplier - there is no purchase order in the MVP."""

    __tablename__ = "goods_receipts"
    __table_args__ = (
        CheckConstraint("status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')", name="status_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), index=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    receipt_date: Mapped[date] = mapped_column(Date, index=True)
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(10), default=ReceiptStatus.DRAFT, server_default=ReceiptStatus.DRAFT.value
    )
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    confirmed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    supplier: Mapped[Supplier] = relationship(lazy="joined")
    creator: Mapped[User] = relationship(foreign_keys=[created_by], lazy="joined")
    lines: Mapped[list["GoodsReceiptLine"]] = relationship(
        cascade="all, delete-orphan", order_by="GoodsReceiptLine.id", lazy="selectin"
    )

    @property
    def code(self) -> str:
        """Human-friendly number shown on screen and on paper, e.g. GR-000042."""
        return f"GR-{self.id:06d}"

    @property
    def supplier_name(self) -> str:
        return self.supplier.name

    @property
    def created_by_name(self) -> str:
        return self.creator.full_name

    @property
    def total_amount(self) -> Decimal:
        return sum((line.line_total for line in self.lines), Decimal(0))


class GoodsReceiptLine(Base):
    __tablename__ = "goods_receipt_lines"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),  # BR-07
        CheckConstraint("unit_price >= 0", name="unit_price_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_id: Mapped[int] = mapped_column(
        ForeignKey("goods_receipts.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    unit_price: Mapped[Decimal] = mapped_column(MONEY)  # purchase price per base unit
    # Shortage, excess or damaged goods noticed on delivery (FR-042).
    note: Mapped[str | None] = mapped_column(Text)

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

    @property
    def line_total(self) -> Decimal:
        return self.quantity * self.unit_price
