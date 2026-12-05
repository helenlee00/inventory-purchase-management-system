from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from warehouse_inventory_backend.core.database import Base
from warehouse_inventory_backend.modules.inventory.models import QUANTITY
from warehouse_inventory_backend.modules.products.models import Product
from warehouse_inventory_backend.modules.stock_counts.models import StockCount
from warehouse_inventory_backend.modules.users.models import User


class StockAdjustment(Base):
    """Corrects stock to what a completed count found (BR-04, FR-055).

    It is saved and applied in one step, and can never be changed or deleted.
    Each count can be adjusted only once (unique count_id).
    """

    __tablename__ = "stock_adjustments"

    id: Mapped[int] = mapped_column(primary_key=True)
    count_id: Mapped[int] = mapped_column(ForeignKey("stock_counts.id"), unique=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    adjustment_date: Mapped[date] = mapped_column(Date, index=True)
    reason: Mapped[str] = mapped_column(String(300))  # required (BR-04)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    count: Mapped[StockCount] = relationship(lazy="joined")
    creator: Mapped[User] = relationship(lazy="joined")
    lines: Mapped[list["StockAdjustmentLine"]] = relationship(
        cascade="all, delete-orphan", order_by="StockAdjustmentLine.id", lazy="selectin"
    )

    @property
    def code(self) -> str:
        """Human-friendly number shown on screen and on paper, e.g. SA-000042."""
        return f"SA-{self.id:06d}"

    @property
    def count_code(self) -> str:
        return self.count.code

    @property
    def created_by_name(self) -> str:
        return self.creator.full_name


class StockAdjustmentLine(Base):
    __tablename__ = "stock_adjustment_lines"
    __table_args__ = (
        CheckConstraint("quantity_change <> 0", name="quantity_change_not_zero"),
        CheckConstraint("quantity_after >= 0", name="quantity_after_non_negative"),
        CheckConstraint(
            "quantity_after = quantity_before + quantity_change", name="quantity_after_valid"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    adjustment_id: Mapped[int] = mapped_column(
        ForeignKey("stock_adjustments.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    quantity_before: Mapped[Decimal] = mapped_column(QUANTITY)
    quantity_change: Mapped[Decimal] = mapped_column(QUANTITY)  # negative = goods missing
    quantity_after: Mapped[Decimal] = mapped_column(QUANTITY)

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
