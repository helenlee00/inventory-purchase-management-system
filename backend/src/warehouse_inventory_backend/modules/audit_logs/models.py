from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from warehouse_inventory_backend.core.database import Base
from warehouse_inventory_backend.modules.users.models import User


class AuditAction(StrEnum):
    CREATE = "CREATE"
    UPDATE = "UPDATE"
    ACTIVATE = "ACTIVATE"
    DEACTIVATE = "DEACTIVATE"
    CONFIRM = "CONFIRM"
    SUBMIT = "SUBMIT"  # sent for approval
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    CANCEL = "CANCEL"
    COMPLETE = "COMPLETE"
    RESET_PASSWORD = "RESET_PASSWORD"
    CHANGE_PASSWORD = "CHANGE_PASSWORD"


class AuditLog(Base):
    """Who did what to which record, and what changed (FR-070).

    Rows are only ever added: there is no API to edit or delete them (NFR-015).
    """

    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_entity", "entity_type", "entity_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(String(30), index=True)
    entity_type: Mapped[str] = mapped_column(String(30))  # e.g. PRODUCT, STOCK_ISSUE
    entity_id: Mapped[int]
    entity_label: Mapped[str | None] = mapped_column(String(255))  # e.g. COCA, GR-000012
    reason: Mapped[str | None] = mapped_column(Text)
    # {"field": {"old": ..., "new": ...}} - passwords are never stored here.
    changes: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    actor: Mapped[User | None] = relationship(lazy="joined")

    @property
    def actor_name(self) -> str | None:
        return self.actor.full_name if self.actor else None
