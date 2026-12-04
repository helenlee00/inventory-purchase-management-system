from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from warehouse_inventory_backend.core.database import Base
from warehouse_inventory_backend.modules.products.models import Product
from warehouse_inventory_backend.modules.users.models import User

# Same precision as Product.minimum_stock.
QUANTITY = Numeric(14, 3)


class MovementType(StrEnum):
    RECEIPT = "RECEIPT"  # confirmed goods receipt: always adds stock
    ISSUE = "ISSUE"  # confirmed stock issue: always removes stock
    ADJUSTMENT = "ADJUSTMENT"  # adjustment after a stock count: adds or removes


class InventoryBalance(Base):
    """Current quantity of one product in one warehouse.
    Only `inventory.service.apply_stock_change` writes to this table (BR-01)."""

    __tablename__ = "inventory_balances"
    __table_args__ = (CheckConstraint("quantity >=0", name="quantity_non_negative"),)  # NFR-021

    # One row per (product, warehouse): the pair is the primary key.
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), primary_key=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"), primary_key=True)
    quantity: Mapped[Decimal] = mapped_column(QUANTITY, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class StockMovement(Base):
    """One line of stock history (FR-053). Rows are only inserted, never updated or
    deleted (BR-02): a mistake is corrected with a new adjustment."""

    __tablename__ = "stock_movements"
    __table_args__ = (
        CheckConstraint(
            "movement_type IN ('RECEIPT', 'ISSUE', 'ADJUSTMENT')", name="movement_type_valid"
        ),
        CheckConstraint(
            "(movement_type = 'RECEIPT' AND quantity_change > 0)"
            " OR (movement_type = 'ISSUE' AND quantity_change < 0)"
            " OR (movement_type = 'ADJUSTMENT' AND quantity_change <> 0)",
            name="quantity_change_sign_valid",
        ),
        CheckConstraint("balance_after >= 0", name="balance_after_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    movement_type: Mapped[str] = mapped_column(String(20))
    quantity_change: Mapped[Decimal] = mapped_column(QUANTITY)  # + in, - out
    balance_after: Mapped[Decimal] = mapped_column(QUANTITY)  # stock right after this movement
    # Id of the receipt / issue / adjustment behind it; which table depends on movement_type.
    document_id: Mapped[int | None]
    note: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    product: Mapped[Product] = relationship(lazy="joined")
    creator: Mapped[User] = relationship(lazy="joined")

    @property
    def sku(self) -> str:
        return self.product.sku

    @property
    def product_name(self) -> str:
        return self.product.name

    @property
    def created_by_name(self) -> str:
        return self.creator.full_name
