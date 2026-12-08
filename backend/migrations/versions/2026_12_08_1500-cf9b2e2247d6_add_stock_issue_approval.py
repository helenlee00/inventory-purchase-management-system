"""add manager approval for stock issues that are not sales

Revision ID: cf9b2e2247d6
Revises: e5b3c2ac1481
Create Date: 2026-12-08 15:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "cf9b2e2247d6"
down_revision: str | Sequence[str] | None = "e5b3c2ac1481"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")

# Written out here (not imported from app code) so this migration always does the same.
PERMISSION = ("STOCK_ISSUE_APPROVE", "Approve or reject stock issues that are not sales")
PERMISSION_ROLE = "MGR"

STATUS_VALID = (
    "status IN ('DRAFT', 'PENDING_APPROVAL', 'CONFIRMED', 'APPROVED', 'REJECTED', 'CANCELLED')"
)
OLD_STATUS_VALID = "status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')"
STATUS_MATCHES_TYPE = (
    "CASE WHEN issue_type = 'SALE'"
    " THEN status NOT IN ('PENDING_APPROVAL', 'APPROVED', 'REJECTED')"
    " ELSE status <> 'CONFIRMED' END"
)
REJECTION_REASON_REQUIRED = "status <> 'REJECTED' OR rejection_reason IS NOT NULL"

roles_table = sa.table("roles", sa.column("id", sa.BigInteger), sa.column("code", sa.String))
permissions_table = sa.table(
    "permissions",
    sa.column("id", sa.BigInteger),
    sa.column("code", sa.String),
    sa.column("name", sa.String),
)
role_permissions_table = sa.table(
    "role_permissions",
    sa.column("role_id", sa.BigInteger),
    sa.column("permission_id", sa.BigInteger),
)


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_constraint(op.f("ck_stock_issues_status_valid"), "stock_issues", type_="check")
    op.alter_column(
        "stock_issues",
        "status",
        existing_type=sa.String(length=10),
        type_=sa.String(length=20),
        existing_nullable=False,
        existing_server_default="DRAFT",
    )
    op.add_column(
        "stock_issues", sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("stock_issues", sa.Column("approved_by", ID, nullable=True))
    op.add_column(
        "stock_issues", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("stock_issues", sa.Column("rejected_by", ID, nullable=True))
    op.add_column(
        "stock_issues", sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "stock_issues", sa.Column("rejection_reason", sa.String(length=300), nullable=True)
    )
    op.create_foreign_key(
        op.f("fk_stock_issues_approved_by_users"), "stock_issues", "users", ["approved_by"], ["id"]
    )
    op.create_foreign_key(
        op.f("fk_stock_issues_rejected_by_users"), "stock_issues", "users", ["rejected_by"], ["id"]
    )

    # Issues that are not sales and were confirmed before this step existed: stock was
    # already taken out, so they become APPROVED. The user who confirmed them is kept as
    # the one who approved them (there was no manager step then).
    op.execute(
        "UPDATE stock_issues SET status = 'APPROVED',"
        " submitted_at = confirmed_at, approved_by = confirmed_by, approved_at = confirmed_at,"
        " confirmed_by = NULL, confirmed_at = NULL"
        " WHERE issue_type <> 'SALE' AND status = 'CONFIRMED'"
    )

    op.create_check_constraint(op.f("ck_stock_issues_status_valid"), "stock_issues", STATUS_VALID)
    op.create_check_constraint(
        op.f("ck_stock_issues_status_matches_type"), "stock_issues", STATUS_MATCHES_TYPE
    )
    op.create_check_constraint(
        op.f("ck_stock_issues_rejection_reason_required"),
        "stock_issues",
        REJECTION_REASON_REQUIRED,
    )

    # Managers approve and reject.
    op.bulk_insert(permissions_table, [{"code": PERMISSION[0], "name": PERMISSION[1]}])
    conn = op.get_bind()
    role_id = conn.scalar(sa.select(roles_table.c.id).where(roles_table.c.code == PERMISSION_ROLE))
    permission_id = conn.scalar(
        sa.select(permissions_table.c.id).where(permissions_table.c.code == PERMISSION[0])
    )
    if role_id is not None:  # the role is seeded by c9e73f4e26a9
        op.bulk_insert(
            role_permissions_table, [{"role_id": role_id, "permission_id": permission_id}]
        )


def downgrade() -> None:
    """Downgrade schema. Pending issues go back to DRAFT and rejected ones to CANCELLED
    (stock never changed for either); approved ones go back to CONFIRMED."""
    # role_permissions rows go too, via ON DELETE CASCADE.
    op.execute(permissions_table.delete().where(permissions_table.c.code == PERMISSION[0]))

    op.drop_constraint(
        op.f("ck_stock_issues_rejection_reason_required"), "stock_issues", type_="check"
    )
    op.drop_constraint(op.f("ck_stock_issues_status_matches_type"), "stock_issues", type_="check")
    op.drop_constraint(op.f("ck_stock_issues_status_valid"), "stock_issues", type_="check")

    op.execute(
        "UPDATE stock_issues SET status = 'CONFIRMED',"
        " confirmed_by = approved_by, confirmed_at = approved_at"
        " WHERE status = 'APPROVED'"
    )
    op.execute("UPDATE stock_issues SET status = 'DRAFT' WHERE status = 'PENDING_APPROVAL'")
    op.execute("UPDATE stock_issues SET status = 'CANCELLED' WHERE status = 'REJECTED'")

    op.drop_constraint(
        op.f("fk_stock_issues_rejected_by_users"), "stock_issues", type_="foreignkey"
    )
    op.drop_constraint(
        op.f("fk_stock_issues_approved_by_users"), "stock_issues", type_="foreignkey"
    )
    op.drop_column("stock_issues", "rejection_reason")
    op.drop_column("stock_issues", "rejected_at")
    op.drop_column("stock_issues", "rejected_by")
    op.drop_column("stock_issues", "approved_at")
    op.drop_column("stock_issues", "approved_by")
    op.drop_column("stock_issues", "submitted_at")
    op.alter_column(
        "stock_issues",
        "status",
        existing_type=sa.String(length=20),
        type_=sa.String(length=10),
        existing_nullable=False,
        existing_server_default="DRAFT",
    )
    op.create_check_constraint(
        op.f("ck_stock_issues_status_valid"), "stock_issues", OLD_STATUS_VALID
    )
