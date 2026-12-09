"""snapshot stok harian: tabel snapshot_stok (P3)

Hanya MENAMBAH satu tabel baru; tidak ada tabel atau kolom lama yang disentuh.

snapshot_stok merekam stok akhir tiap hari per varian, karena stok di produk_varian hanya satu angka yang terus
berubah ("stok akhir Oktober" tidak bisa dihitung ulang kemudian). Tabel diisi oleh `python manage.py tutup-hari`
(timer systemd, bukan worker uvicorn). Kolom:
- tanggal_wib                          : hari yang DITUTUP (stok akhir hari itu).
- produk_varian_id                     : BUKAN foreign key; varian boleh dihapus tanpa menghalangi/menghapus riwayatnya.
- nama_produk, berat_kg, harga         : salinan saat pengambilan.
- stok                                 : stok pada saat pengambilan.
- diambil_pada                         : waktu pengambilan sebenarnya (UTC naif), bukan tengah malam.
- susulan                              : true bila dibuat jauh terlambat; stoknya stok PADA diambil_pada (perkiraan).
UNIQUE (tanggal_wib, produk_varian_id) membuat penulisan dengan INSERT IGNORE aman dari dua proses serentak.

TIDAK ADA langkah isi ulang: stok masa lalu tidak tercatat di mana pun, jadi tidak ada yang bisa diisi dengan jujur.
Tabel mulai terisi sejak `tutup-hari` pertama dijalankan.

Aman diulang: tabel yang sudah ada dilewati (pola yang sama dengan migrasi e8b2d4f6a1c3).

PERHATIAN downgrade: menghapus tabel BESERTA seluruh foto stok yang sudah terkumpul, dan foto yang terlewat tidak bisa
dibuat ulang. `python manage.py siapkan` / `deploy.sh --migrasi` mencadangkan database lebih dulu.

Revision ID: ee9cbb01878e
Revises: e8b2d4f6a1c3
Create Date: 2026-11-21 12:00:00 (WIB)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "ee9cbb01878e"
down_revision: Union[str, Sequence[str], None] = "e8b2d4f6a1c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABEL = "snapshot_stok"


def _tabel_ada() -> bool:
    return sa.inspect(op.get_bind()).has_table(TABEL)


def upgrade() -> None:
    if _tabel_ada():
        return
    op.create_table(
        TABEL,
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("tanggal_wib", sa.Date(), nullable=False),
        sa.Column("produk_varian_id", sa.Integer(), nullable=False),
        sa.Column("nama_produk", sa.String(length=150), nullable=False),
        sa.Column("berat_kg", sa.Double(), nullable=False),
        sa.Column("harga", sa.Integer(), nullable=False),
        sa.Column("stok", sa.Integer(), nullable=False),
        sa.Column("diambil_pada", sa.DateTime(), nullable=False),
        sa.Column("susulan", sa.Boolean(), server_default="0", nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tanggal_wib", "produk_varian_id", name="uq_snapshot_stok_tanggal_varian"),
    )


def downgrade() -> None:
    if _tabel_ada():
        op.drop_table(TABEL)
