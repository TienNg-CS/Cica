"""saved AI chat conversations per user

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-11
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

JSONType = sa.JSON().with_variant(JSONB(), "postgresql")


def upgrade() -> None:
    # The backend creates this table on first use when the migration has not run yet
    # (app/ai_chats.py _ensure_table), so it may already exist: only add what is missing.
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("ai_chats"):
        op.create_table(
            "ai_chats",
            sa.Column("id", sa.String(32), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("title", sa.String(140), nullable=False),
            sa.Column("messages", JSONType, nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
    existing = {ix["name"] for ix in sa.inspect(op.get_bind()).get_indexes("ai_chats")}
    if "ix_ai_chats_user_id" not in existing:
        op.create_index("ix_ai_chats_user_id", "ai_chats", ["user_id"])
    if "ix_ai_chats_updated_at" not in existing:
        op.create_index("ix_ai_chats_updated_at", "ai_chats", ["updated_at"])


def downgrade() -> None:
    op.drop_index("ix_ai_chats_updated_at", table_name="ai_chats")
    op.drop_index("ix_ai_chats_user_id", table_name="ai_chats")
    op.drop_table("ai_chats")
