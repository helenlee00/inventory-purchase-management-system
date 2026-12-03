"""seed roles and permissions

Revision ID: c9e73f4e26a9
Revises: 050395b7f900
Create Date: 2026-12-02 16:13:26.997202

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c9e73f4e26a9"
down_revision: str | Sequence[str] | None = "050395b7f900"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Data is written out here (not imported from app code) so this migration
# always produces the same result, even after the app code changes.
ROLES = [
    ("WH", "Warehouse Staff", "Receive goods, record stock issues, view stock, stock count"),
    ("MGR", "Manager", "Monitor stock and reports, manage master data, adjust stock"),
    ("ADM", "System Administrator", "Manage user accounts and permissions, view audit log"),
]

PERMISSIONS = [
    ("USER_MANAGE", "Create, edit and lock user accounts"),
    ("AUDIT_LOG_VIEW", "View the audit log"),
    ("MASTER_DATA_MANAGE", "Manage categories, products, suppliers and warehouses"),
    ("INVENTORY_VIEW", "View stock balances and movement history"),
    ("GOODS_RECEIPT_MANAGE", "Create and confirm goods receipts"),
    ("STOCK_ISSUE_MANAGE", "Create and confirm stock issues"),
    ("STOCK_COUNT_MANAGE", "Create and submit stock counts"),
    ("STOCK_ADJUST", "Create and confirm stock adjustments"),
    ("REPORT_VIEW", "View reports and export data"),
]

# Proposal based on BUSINESS_RULES.md section 1 - confirm against the BA RBAC matrix.
ROLE_PERMISSIONS = {
    "WH": ["INVENTORY_VIEW", "GOODS_RECEIPT_MANAGE", "STOCK_ISSUE_MANAGE", "STOCK_COUNT_MANAGE"],
    "MGR": ["INVENTORY_VIEW", "MASTER_DATA_MANAGE", "STOCK_ADJUST", "REPORT_VIEW"],
    "ADM": ["USER_MANAGE", "AUDIT_LOG_VIEW"],
}

roles_table = sa.table(
    "roles",
    sa.column("id", sa.BigInteger),
    sa.column("code", sa.String),
    sa.column("name", sa.String),
    sa.column("description", sa.Text),
)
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
    """Insert the 3 roles, the permissions and which role has which permission."""
    op.bulk_insert(roles_table, [{"code": c, "name": n, "description": d} for c, n, d in ROLES])
    op.bulk_insert(permissions_table, [{"code": c, "name": n} for c, n in PERMISSIONS])

    conn = op.get_bind()
    role_ids = dict(conn.execute(sa.select(roles_table.c.code, roles_table.c.id)).all())
    permission_ids = dict(
        conn.execute(sa.select(permissions_table.c.code, permissions_table.c.id)).all()
    )
    op.bulk_insert(
        role_permissions_table,
        [
            {"role_id": role_ids[role], "permission_id": permission_ids[permission]}
            for role, permissions in ROLE_PERMISSIONS.items()
            for permission in permissions
        ],
    )


def downgrade() -> None:
    """Remove the seeded data (role_permissions rows go too, via ON DELETE CASCADE)."""
    op.execute(
        permissions_table.delete().where(
            permissions_table.c.code.in_([code for code, _ in PERMISSIONS])
        )
    )
    op.execute(roles_table.delete().where(roles_table.c.code.in_([code for code, _, _ in ROLES])))
