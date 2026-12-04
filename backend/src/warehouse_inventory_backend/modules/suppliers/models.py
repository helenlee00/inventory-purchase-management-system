from sqlalchemy import CheckConstraint, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from warehouse_inventory_backend.common.models import RecordStatus, TimestampMixin
from warehouse_inventory_backend.core.database import Base


class Supplier(TimestampMixin, Base):
    """Master data used on goods receipts - not a login account (BR-MD04)."""

    __tablename__ = "suppliers"
    __table_args__ = (CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="status_valid"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    contact_person: Mapped[str | None] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(10), default=RecordStatus.ACTIVE, server_default=RecordStatus.ACTIVE.value
    )
