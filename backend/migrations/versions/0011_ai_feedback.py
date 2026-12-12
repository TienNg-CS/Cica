"""thumbs up/down feedback on AI replies

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-12
"""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Idempotent like 0010: a database set up with create_all may already have the table.
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("ai_feedback"):
        op.create_table(
            "ai_feedback",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("chat_id", sa.String(64), nullable=True),
            sa.Column("message_id", sa.String(64), nullable=True),
            sa.Column("user_message", sa.Text(), nullable=False, server_default=""),
            sa.Column("assistant_reply", sa.Text(), nullable=False, server_default=""),
            sa.Column("rating", sa.Integer(), nullable=False),
            sa.Column("reason", sa.String(64), nullable=True),
            sa.Column("comment", sa.String(500), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
    existing = {ix["name"] for ix in sa.inspect(op.get_bind()).get_indexes("ai_feedback")}
    for column in ("user_id", "chat_id", "created_at"):
        if f"ix_ai_feedback_{column}" not in existing:
            op.create_index(f"ix_ai_feedback_{column}", "ai_feedback", [column])


def downgrade() -> None:
    for column in ("created_at", "chat_id", "user_id"):
        op.drop_index(f"ix_ai_feedback_{column}", table_name="ai_feedback")
    op.drop_table("ai_feedback")
