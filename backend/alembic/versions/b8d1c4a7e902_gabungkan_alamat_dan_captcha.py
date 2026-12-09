"""Satukan cabang alamat tersimpan pelanggan dan CAPTCHA.

Revision ID: b8d1c4a7e902
Revises: a31f7c9e2d54, f2a4c8d1e906
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op  # noqa: F401 (merge revision tidak menjalankan DDL)


revision: str = "b8d1c4a7e902"
down_revision: Union[str, Sequence[str], None] = ("a31f7c9e2d54", "f2a4c8d1e906")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Tidak ada perubahan skema; migrasi induk sudah menerapkan seluruh kolom dan tabel."""
    pass


def downgrade() -> None:
    """Tidak ada perubahan skema yang dibatalkan oleh revisi penggabung."""
    pass
