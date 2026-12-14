"""Tambah alur reset kata sandi pembeli dengan persetujuan admin.

Revision ID: d1e8b5a7c4f2
Revises: c6e2a9f4b781
Create Date: 2026-12-14
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d1e8b5a7c4f2"
down_revision: Union[str, Sequence[str], None] = "c6e2a9f4b781"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "pelanggan",
        sa.Column("versi_sesi", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_table(
        "permintaan_reset_kata_sandi",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("pelanggan_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="menunggu", nullable=False),
        sa.Column("diminta_pada", sa.DateTime(), nullable=False),
        sa.Column("ditinjau_pada", sa.DateTime(), nullable=True),
        sa.Column("ditinjau_oleh", sa.String(length=50), nullable=True),
        sa.Column("kode_hash", sa.String(length=64), nullable=True),
        sa.Column("kode_kedaluwarsa", sa.DateTime(), nullable=True),
        sa.Column("selesai_pada", sa.DateTime(), nullable=True),
        sa.CheckConstraint(
            "status IN ('menunggu', 'disetujui', 'ditolak', 'selesai', 'kedaluwarsa')",
            name="ck_permintaan_reset_status",
        ),
        sa.ForeignKeyConstraint(["pelanggan_id"], ["pelanggan.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_permintaan_reset_kata_sandi_pelanggan_id",
        "permintaan_reset_kata_sandi",
        ["pelanggan_id"],
        unique=False,
    )
    op.create_index(
        "ix_permintaan_reset_status_diminta",
        "permintaan_reset_kata_sandi",
        ["status", "diminta_pada"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_permintaan_reset_status_diminta", table_name="permintaan_reset_kata_sandi")
    op.drop_index("ix_permintaan_reset_kata_sandi_pelanggan_id", table_name="permintaan_reset_kata_sandi")
    op.drop_table("permintaan_reset_kata_sandi")
    op.drop_column("pelanggan", "versi_sesi")
