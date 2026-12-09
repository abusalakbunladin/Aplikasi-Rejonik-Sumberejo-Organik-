"""riwayat harga varian dan riwayat tahap pesanan (P2)

Hanya MENAMBAH dua tabel baru; tidak ada tabel atau kolom lama yang diubah dan tidak ada baris yang disalin atau diisi:
- riwayat_harga         : satu baris per perubahan harga varian (harga_lama NULL = varian baru dibuat).
- riwayat_status_order  : satu baris per perpindahan tahap pesanan (dari_tahap NULL = pesanan baru dibuat).
- indeks                : riwayat_harga(produk_varian_id, waktu), riwayat_status_order(nomor_order, waktu).

Sama seperti buku penjualan: `produk_varian_id` dan `nomor_order` sengaja BUKAN foreign key (varian dan pesanan boleh
dihapus, riwayatnya tetap), tanpa data pembeli, dan aplikasi hanya menambah baris (penjaga ORM menolak UPDATE/DELETE).

TANPA ISI ULANG: riwayat dimulai pada hari migrasi ini. Harga dan tahap pesanan yang sudah ada tidak diberi baris karangan,
karena kapan dan oleh siapa perubahan lama terjadi tidak pernah tercatat.

Aman diulang: tabel/indeks yang sudah ada dilewati. DDL MySQL tidak bisa di-rollback, jadi migrasi yang terhenti di tengah
dapat dijalankan ulang tanpa galat "already exists".

PERHATIAN downgrade: menghapus kedua tabel BESERTA SELURUH ISINYA. Riwayat dimaksudkan permanen, jadi turun versi hanya untuk
pengembangan atau pemulihan; di server jalankan lewat `python manage.py siapkan` / `deploy/deploy.sh --migrasi` yang
mencadangkan database lebih dulu.

Revision ID: b7c4e9a2d513
Revises: e8b2d4f6a1c3
Create Date: 2026-11-21 10:00:00 (WIB)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7c4e9a2d513"
down_revision: Union[str, Sequence[str], None] = "e8b2d4f6a1c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _tabel_ada(tabel: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(tabel)


def _indeks_ada(tabel: str, nama: str) -> bool:
    return nama in {i["name"] for i in sa.inspect(op.get_bind()).get_indexes(tabel)}


def upgrade() -> None:
    if not _tabel_ada("riwayat_harga"):
        op.create_table(
            "riwayat_harga",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("produk_varian_id", sa.Integer(), nullable=False),
            sa.Column("harga_lama", sa.Integer(), nullable=True),
            sa.Column("harga_baru", sa.Integer(), nullable=False),
            sa.Column("waktu", sa.DateTime(), nullable=False),
            sa.Column("oleh", sa.String(length=50), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
    if not _indeks_ada("riwayat_harga", "ix_riwayat_harga_varian_waktu"):
        op.create_index("ix_riwayat_harga_varian_waktu", "riwayat_harga", ["produk_varian_id", "waktu"], unique=False)

    if not _tabel_ada("riwayat_status_order"):
        op.create_table(
            "riwayat_status_order",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("nomor_order", sa.Integer(), nullable=False),
            sa.Column("dari_tahap", sa.String(length=30), nullable=True),
            sa.Column("ke_tahap", sa.String(length=30), nullable=False),
            sa.Column("waktu", sa.DateTime(), nullable=False),
            sa.Column("oleh", sa.String(length=50), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
    if not _indeks_ada("riwayat_status_order", "ix_riwayat_status_order_nomor_order_waktu"):
        op.create_index(
            "ix_riwayat_status_order_nomor_order_waktu", "riwayat_status_order", ["nomor_order", "waktu"], unique=False
        )


def downgrade() -> None:
    # Indeks lenyap bersama tabelnya, jadi tidak dihapus terpisah.
    for tabel in ("riwayat_status_order", "riwayat_harga"):
        if _tabel_ada(tabel):
            op.drop_table(tabel)
