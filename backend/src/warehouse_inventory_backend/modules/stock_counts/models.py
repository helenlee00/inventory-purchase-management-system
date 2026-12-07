from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from warehouse_inventory_backend.common.models import TimestampMixin
from warehouse_inventory_backend.core.database import Base
from warehouse_inventory_backend.modules.inventory.models import QUANTITY
from warehouse_inventory_backend.modules.products.models import Product
from warehouse_inventory_backend.modules.users.models import User

if TYPE_CHECKING:
    from warehouse_inventory_backend.modules.stock_adjustments.models import StockAdjustment


class CountStatus(StrEnum):
    DRAFT = "DRAFT"  # counting in progress: counted quantities can still change
    COMPLETED = "COMPLETED"  # submitted: read only. Stock is NOT changed by a count
    CANCELLED = "CANCELLED"  # draft that was dropped; kept for history


class StockCount(TimestampMixin, Base):
    """Physical count compared with the system quantity (FR-056). A count never
    changes stock: differences are corrected later by a stock adjustment (BR-04)."""

    __tablename__ = "stock_counts"
    __table_args__ = (
        CheckConstraint("status IN ('DRAFT', 'COMPLETED', 'CANCELLED')", name="status_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    count_date: Mapped[date] = mapped_column(Date, index=True)
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(10), default=CountStatus.DRAFT, server_default=CountStatus.DRAFT.value
    )
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    completed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    creator: Mapped[User] = relationship(foreign_keys=[created_by], lazy="joined")
    lines: Mapped[list["StockCountLine"]] = relationship(
        cascade="all, delete-orphan", order_by="StockCountLine.id", lazy="selectin"
    )
    # Photos taken while counting: evidence for the differences (metadata only here,
    # the image bytes are loaded on demand).
    attachments: Mapped[list["StockCountAttachment"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="StockCountAttachment.id",
        lazy="selectin",
    )
    # The adjustment made from this count, if any (read only: set by stock_adjustments).
    adjustment: Mapped["StockAdjustment | None"] = relationship(viewonly=True, lazy="selectin")

    @property
    def code(self) -> str:
        """Human-friendly number shown on screen and on paper, e.g. SC-000042."""
        return f"SC-{self.id:06d}"

    @property
    def created_by_name(self) -> str:
        return self.creator.full_name

    @property
    def adjustment_id(self) -> int | None:
        return self.adjustment.id if self.adjustment else None

    @property
    def counted_lines(self) -> int:
        return sum(1 for line in self.lines if line.counted_quantity is not None)

    @property
    def variance_lines(self) -> int:
        """How many products were found with a different quantity."""
        return sum(1 for line in self.lines if line.variance)


class StockCountLine(Base):
    __tablename__ = "stock_count_lines"
    __table_args__ = (
        UniqueConstraint("count_id", "product_id", name="uq_stock_count_lines_count_product"),
        CheckConstraint("system_quantity >= 0", name="system_quantity_non_negative"),
        CheckConstraint("counted_quantity >= 0", name="counted_quantity_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    count_id: Mapped[int] = mapped_column(
        ForeignKey("stock_counts.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    # Stock in the system, saved again when the count is submitted (BR section 7.2).
    system_quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    counted_quantity: Mapped[Decimal | None] = mapped_column(QUANTITY)  # null = not counted yet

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
    def variance(self) -> Decimal | None:
        """Counted minus system: negative = missing goods, positive = extra goods."""
        if self.counted_quantity is None:
            return None
        return self.counted_quantity - self.system_quantity


class StockCountAttachment(Base):
    """A photo taken while counting, kept as evidence for the differences. Stored in
    the database so it survives redeploys and is part of every database backup."""

    __tablename__ = "stock_count_attachments"
    __table_args__ = (CheckConstraint("size_bytes > 0", name="size_bytes_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    count_id: Mapped[int] = mapped_column(
        ForeignKey("stock_counts.id", ondelete="CASCADE"), index=True
    )
    file_name: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(50))  # detected from the bytes
    size_bytes: Mapped[int] = mapped_column(Integer)
    caption: Mapped[str | None] = mapped_column(String(200))
    # deferred: lists of counts never load the image bytes, only the file endpoint does.
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    uploader: Mapped[User] = relationship(lazy="joined")

    @property
    def uploaded_by_name(self) -> str:
        return self.uploader.full_name
