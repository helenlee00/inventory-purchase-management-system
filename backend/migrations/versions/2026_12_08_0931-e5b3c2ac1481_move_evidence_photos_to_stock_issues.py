"""move evidence photos from stock counts to stock issues

Revision ID: e5b3c2ac1481
Revises: 361abbbc78d6
Create Date: 2026-12-08 09:31:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e5b3c2ac1481"
down_revision: str | Sequence[str] | None = "361abbbc78d6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "stock_issue_attachments",
        sa.Column("id", ID, nullable=False),
        sa.Column("issue_id", ID, nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=50), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("caption", sa.String(length=200), nullable=True),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("uploaded_by", ID, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "size_bytes > 0", name=op.f("ck_stock_issue_attachments_size_bytes_positive")
        ),
        sa.ForeignKeyConstraint(
            ["issue_id"],
            ["stock_issues.id"],
            name=op.f("fk_stock_issue_attachments_issue_id_stock_issues"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by"], ["users.id"], name=op.f("fk_stock_issue_attachments_uploaded_by_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stock_issue_attachments")),
    )
    op.create_index(
        op.f("ix_stock_issue_attachments_issue_id"),
        "stock_issue_attachments",
        ["issue_id"],
        unique=False,
    )
    # Stock counts no longer take photos: the photos stored there are dropped.
    op.drop_index(op.f("ix_stock_count_attachments_count_id"), table_name="stock_count_attachments")
    op.drop_table("stock_count_attachments")


def downgrade() -> None:
    """Downgrade schema. The table of stock count photos comes back empty."""
    op.create_table(
        "stock_count_attachments",
        sa.Column("id", ID, nullable=False),
        sa.Column("count_id", ID, nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=50), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("caption", sa.String(length=200), nullable=True),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("uploaded_by", ID, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "size_bytes > 0", name=op.f("ck_stock_count_attachments_size_bytes_positive")
        ),
        sa.ForeignKeyConstraint(
            ["count_id"],
            ["stock_counts.id"],
            name=op.f("fk_stock_count_attachments_count_id_stock_counts"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by"], ["users.id"], name=op.f("fk_stock_count_attachments_uploaded_by_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stock_count_attachments")),
    )
    op.create_index(
        op.f("ix_stock_count_attachments_count_id"),
        "stock_count_attachments",
        ["count_id"],
        unique=False,
    )
    op.drop_index(op.f("ix_stock_issue_attachments_issue_id"), table_name="stock_issue_attachments")
    op.drop_table("stock_issue_attachments")
