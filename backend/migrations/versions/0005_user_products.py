"""products customers add themselves, and label-reading quota

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-09
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

JSONType = sa.JSON().with_variant(JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "user_products",
        sa.Column("id", sa.String(120), primary_key=True),
        sa.Column("owner_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("brand", sa.String(120), nullable=False),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("texture", sa.String(20), nullable=True),
        sa.Column("price_vnd", sa.Integer, nullable=True),
        sa.Column("size", sa.String(40), nullable=True),
        sa.Column("skin_types", JSONType, nullable=False),
        sa.Column("ingredients", JSONType, nullable=False),
        sa.Column("actives", JSONType, nullable=False),
        sa.Column("search_text", sa.Text, nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_user_products_owner_id", "user_products", ["owner_id"])
    op.create_table(
        "label_reads",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_label_reads_user_id", "label_reads", ["user_id"])
    op.create_index("ix_label_reads_created_at", "label_reads", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_label_reads_created_at", table_name="label_reads")
    op.drop_index("ix_label_reads_user_id", table_name="label_reads")
    op.drop_table("label_reads")
    op.drop_index("ix_user_products_owner_id", table_name="user_products")
    op.drop_table("user_products")
