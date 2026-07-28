"""enable row level security on weekly_reports

weekly_reports user verisi (ai_evaluation dahil) taşır; diğer tüm kullanıcı
tablolarıyla aynı RLS taban çizgisine alınır.

Revision ID: 20260728_0005
Revises: d267f4026ac7
Create Date: 2026-07-28
"""
from typing import Sequence, Union

from alembic import op

revision: str = "20260728_0005"
down_revision: Union[str, None] = "d267f4026ac7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # RLS bir Postgres özelliği; SQLite'ta (lokal/test) atlanır.
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("ALTER TABLE public.weekly_reports ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("ALTER TABLE public.weekly_reports DISABLE ROW LEVEL SECURITY")
