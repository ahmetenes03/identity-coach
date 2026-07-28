"""create strategy_feedback table (with RLS)

Kullanıcının önerilen stratejilere verdiği 👍/👎 geri bildirimi; retriever'ın
kişiselleştirme döngüsünün veri kaynağı.

Revision ID: 20260728_0006
Revises: 20260728_0005
Create Date: 2026-07-28
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260728_0006"
down_revision: Union[str, None] = "20260728_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "strategy_feedback",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("interaction_id", sa.String(length=36), nullable=False),
        sa.Column("strategy_id", sa.String(length=36), nullable=False),
        sa.Column("helpful", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["interaction_id"], ["coach_interactions.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["strategy_id"], ["strategies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "interaction_id", "strategy_id", name="uq_feedback_interaction_strategy"
        ),
    )
    op.create_index(
        op.f("ix_strategy_feedback_user_id"), "strategy_feedback", ["user_id"]
    )
    op.create_index(
        op.f("ix_strategy_feedback_interaction_id"), "strategy_feedback", ["interaction_id"]
    )
    op.create_index(
        op.f("ix_strategy_feedback_strategy_id"), "strategy_feedback", ["strategy_id"]
    )

    # RLS bir Postgres özelliği; SQLite'ta (lokal/test) atlanır.
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE public.strategy_feedback ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE public.strategy_feedback DISABLE ROW LEVEL SECURITY")
    op.drop_index(op.f("ix_strategy_feedback_strategy_id"), table_name="strategy_feedback")
    op.drop_index(op.f("ix_strategy_feedback_interaction_id"), table_name="strategy_feedback")
    op.drop_index(op.f("ix_strategy_feedback_user_id"), table_name="strategy_feedback")
    op.drop_table("strategy_feedback")
