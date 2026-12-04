from sqlalchemy import CheckConstraint, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from warehouse_inventory_backend.common.models import RecordStatus, TimestampMixin
from warehouse_inventory_backend.core.database import Base

# The business runs a single warehouse (owner decision). The table is kept so that
# stock, receipts and issues already carry a warehouse_id if a second one is added.
DEFAULT_WAREHOUSE_NAME = "Main warehouse"


class Warehouse(TimestampMixin, Base):
    __tablename__ = "warehouses"
    __table_args__ = (CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="status_valid"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    address: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(10), default=RecordStatus.ACTIVE, server_default=RecordStatus.ACTIVE.value
    )
