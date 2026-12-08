from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from warehouse_inventory_backend.core.database import Base
from warehouse_inventory_backend.modules.users.models import User


class ResetRequestStatus(StrEnum):
    PENDING = "PENDING"  # waiting for an administrator
    RESOLVED = "RESOLVED"  # a temporary password was set
    REJECTED = "REJECTED"  # dropped by an administrator (e.g. not asked by that person)


class PasswordResetRequest(Base):
    """'Forgot password' sent from the login page. An administrator sets a temporary
    password and tells the person directly (there is no email)."""

    __tablename__ = "password_reset_requests"
    __table_args__ = (
        CheckConstraint("status IN ('PENDING', 'RESOLVED', 'REJECTED')", name="status_valid"),
        # At most one waiting request per user: asking again does not add another.
        Index(
            "uq_password_reset_requests_user_pending",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'PENDING'"),
            sqlite_where=text("status = 'PENDING'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(
        String(10),
        default=ResetRequestStatus.PENDING,
        server_default=ResetRequestStatus.PENDING.value,
    )
    note: Mapped[str | None] = mapped_column(String(200))  # e.g. how to reach the person
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(foreign_keys=[user_id], lazy="joined")
    resolver: Mapped[User | None] = relationship(foreign_keys=[resolved_by], lazy="joined")

    @property
    def username(self) -> str:  # also the label of the request in the audit log
        return self.user.username

    @property
    def full_name(self) -> str:
        return self.user.full_name

    @property
    def role(self) -> str:
        return self.user.role.code

    @property
    def user_status(self) -> str:
        return self.user.status

    @property
    def resolved_by_name(self) -> str | None:
        return self.resolver.full_name if self.resolver else None
