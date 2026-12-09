"""Tabel nonce sekali pakai untuk CAPTCHA lokal.

Revision ID: f2a4c8d1e906
Revises: 6a3f9c1d7b20
Create Date: 2026-11-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "f2a4c8d1e906"
down_revision: Union[str, Sequence[str], None] = "6a3f9c1d7b20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "captcha_terpakai",
        sa.Column("nonce", sa.String(length=64), nullable=False),
        sa.Column("kedaluwarsa", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("nonce"),
    )
    op.create_index("ix_captcha_terpakai_kedaluwarsa", "captcha_terpakai", ["kedaluwarsa"])


def downgrade() -> None:
    op.drop_index("ix_captcha_terpakai_kedaluwarsa", table_name="captcha_terpakai")
    op.drop_table("captcha_terpakai")
