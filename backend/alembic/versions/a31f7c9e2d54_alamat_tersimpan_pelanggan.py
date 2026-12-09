"""Tambahkan alamat utama ke profil pelanggan.

Revision ID: a31f7c9e2d54
Revises: c9e2a6f1b4d8
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a31f7c9e2d54"
down_revision: Union[str, Sequence[str], None] = "c9e2a6f1b4d8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("pelanggan", sa.Column("provinsi", sa.String(length=100), nullable=True))
    op.add_column("pelanggan", sa.Column("kota", sa.String(length=100), nullable=True))
    op.add_column("pelanggan", sa.Column("kecamatan", sa.String(length=100), nullable=True))
    op.add_column("pelanggan", sa.Column("kode_pos", sa.String(length=10), nullable=True))
    op.add_column("pelanggan", sa.Column("nama_jalan", sa.String(length=255), nullable=True))
    op.add_column("pelanggan", sa.Column("detail_lainnya", sa.String(length=255), nullable=True))


def downgrade() -> None:
    op.drop_column("pelanggan", "detail_lainnya")
    op.drop_column("pelanggan", "nama_jalan")
    op.drop_column("pelanggan", "kode_pos")
    op.drop_column("pelanggan", "kecamatan")
    op.drop_column("pelanggan", "kota")
    op.drop_column("pelanggan", "provinsi")
