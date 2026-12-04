from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from warehouse_inventory_backend.common.models import RecordStatus, TimestampMixin
from warehouse_inventory_backend.core.database import Base
from warehouse_inventory_backend.modules.categories.models import Category


class Product(TimestampMixin, Base):
    """Product master data. There is no stock column: stock lives in inventory
    balances and only changes through receipts, issues and adjustments (BR-01)."""

    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="status_valid"),
        CheckConstraint("minimum_stock >= 0", name="minimum_stock_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(String(50), unique=True)  # BR-MD01
    name: Mapped[str] = mapped_column(String(255), index=True)
    # No ON DELETE CASCADE: a category that has products cannot be removed.
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), index=True)
    base_unit: Mapped[str] = mapped_column(String(20))  # one unit per product (BR-MD06)
    minimum_stock: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=0, server_default="0")
    status: Mapped[str] = mapped_column(
        String(10), default=RecordStatus.ACTIVE, server_default=RecordStatus.ACTIVE.value
    )

    category: Mapped[Category] = relationship(lazy="joined")

    @property
    def category_name(self) -> str:
        return self.category.name
