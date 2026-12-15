"""DB-backed active learning overrides and persisted ML model artifacts

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-16
"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("ai_active_learning_overrides"):
        op.create_table(
            "ai_active_learning_overrides",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("kind", sa.String(32), nullable=False),
            sa.Column("query", sa.Text(), nullable=False),
            sa.Column("target", sa.String(64), nullable=False),
            sa.Column("source", sa.String(32), nullable=False, server_default="human"),
            sa.Column("confidence", sa.Float(), nullable=False, server_default="1.0"),
            sa.Column(
                "feedback_id",
                sa.Integer(),
                sa.ForeignKey("ai_feedback.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("approved", sa.Boolean(), nullable=False, server_default="1"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
    existing_ov = {
        ix["name"] for ix in sa.inspect(op.get_bind()).get_indexes("ai_active_learning_overrides")
    }
    for column in ("kind", "feedback_id", "created_at"):
        if f"ix_ai_active_learning_overrides_{column}" not in existing_ov:
            op.create_index(
                f"ix_ai_active_learning_overrides_{column}",
                "ai_active_learning_overrides",
                [column],
            )

    if not inspector.has_table("ai_ml_artifacts"):
        op.create_table(
            "ai_ml_artifacts",
            sa.Column("name", sa.String(64), primary_key=True),
            sa.Column("payload", sa.JSON(), nullable=False),
            sa.Column("metrics", sa.JSON(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )


def downgrade() -> None:
    op.drop_table("ai_ml_artifacts")
    for column in ("created_at", "feedback_id", "kind"):
        op.drop_index(
            f"ix_ai_active_learning_overrides_{column}",
            table_name="ai_active_learning_overrides",
        )
    op.drop_table("ai_active_learning_overrides")
