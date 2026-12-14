"""Tambah status aktif untuk akun pelanggan.

Revision ID: c6e2a9f4b781
Revises: b8d1c4a7e902
Create Date: 2026-12-10
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c6e2a9f4b781"
down_revision: Union[str, Sequence[str], None] = "b8d1c4a7e902"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "pelanggan",
        sa.Column("aktif", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    op.drop_column("pelanggan", "aktif")
