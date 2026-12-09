"""Buku mutasi stok append-only dan saldo awal per varian (P13).

Revision ID: 2b8e6c1d4a90
Revises: 1a7c9e2b4d60
Create Date: 2026-11-26
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app import waktu

revision: str = "2b8e6c1d4a90"
down_revision: Union[str, Sequence[str], None] = "1a7c9e2b4d60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "mutasi_stok",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("waktu", sa.DateTime(), nullable=False),
        sa.Column("tanggal_wib", sa.Date(), nullable=False),
        sa.Column("produk_varian_id", sa.Integer(), nullable=False),
        sa.Column("jenis", sa.String(length=40), nullable=False),
        sa.Column("jumlah", sa.Integer(), nullable=False),
        sa.Column("stok_sesudah", sa.Integer(), nullable=False),
        sa.Column("rujukan_jenis", sa.String(length=40), nullable=True),
        sa.Column("rujukan_id", sa.Integer(), nullable=True),
        sa.Column("oleh", sa.String(length=50), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "ix_mutasi_stok_varian_waktu", "mutasi_stok", ["produk_varian_id", "waktu", "id"], unique=False
    )
    op.create_index("ix_mutasi_stok_tanggal_wib", "mutasi_stok", ["tanggal_wib"], unique=False)

    # Isi ulang satu saldo_awal untuk SETIAP varian yang sudah ada. Waktu dibaca melalui helper proyek (UTC naif,
    # tanpa mikrodetik); tanggal_wib dihitung dengan aturan UTC+7 tetap. NULL pada stok lama dinormalisasi menjadi 0.
    saat = waktu.sekarang_utc()
    tanggal = waktu.tanggal_wib(saat)
    op.get_bind().execute(
        sa.text(
            "INSERT INTO mutasi_stok "
            "(waktu, tanggal_wib, produk_varian_id, jenis, jumlah, stok_sesudah, rujukan_jenis, rujukan_id, oleh) "
            "SELECT :waktu, :tanggal_wib, id, 'saldo_awal', COALESCE(stok, 0), COALESCE(stok, 0), "
            "'migrasi', NULL, 'migrasi' FROM produk_varian ORDER BY id"
        ),
        {"waktu": saat, "tanggal_wib": tanggal},
    )


def downgrade() -> None:
    op.drop_index("ix_mutasi_stok_tanggal_wib", table_name="mutasi_stok")
    op.drop_index("ix_mutasi_stok_varian_waktu", table_name="mutasi_stok")
    op.drop_table("mutasi_stok")
