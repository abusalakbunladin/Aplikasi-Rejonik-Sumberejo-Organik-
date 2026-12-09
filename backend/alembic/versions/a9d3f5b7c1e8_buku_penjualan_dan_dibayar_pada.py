"""buku penjualan permanen, orders.dibayar_pada, dan indeks laporan

Hanya MENAMBAH (tidak ada kolom lama yang diubah):
- orders.dibayar_pada   : waktu admin memverifikasi pembayaran (UTC naif), kosong bila belum dibayar.
- penjualan             : satu baris per kejadian (penjualan | pembatalan). `nomor_order` dan `produk_varian_id` sengaja
                          BUKAN foreign key supaya menghapus pesanan atau varian tidak menyentuh buku. Tanpa data pembeli.
- penjualan_item        : SALINAN nama produk, berat, harga, jumlah pada saat kejadian (jumlah negatif pada pembatalan).
- indeks                : orders(status_pembayaran, dibayar_pada), orders(tanggal), penjualan(tanggal_wib),
                          penjualan_item(penjualan_id).

Isi ulang data lama (SQL murni, idempoten; boleh dijalankan berulang tanpa menggandakan baris): setiap pesanan tahap
`dikonfirmasi` (alamat DAN pembayaran terverifikasi) disalin ke buku. Waktu verifikasi lama tidak pernah tercatat, jadi
`dibayar_pada` diisi `orders.tanggal` dan barisnya diberi catatan "isi ulang". Nama produk dan berat diambil dari data
produk SAAT INI (satu-satunya yang tersedia). Pesanan yang belum dibayar tidak ikut.

PERHATIAN downgrade: menghapus buku penjualan beserta seluruh pembatalan di dalamnya. DDL MySQL tidak bisa di-rollback;
`python manage.py siapkan` / `deploy.sh --migrasi` mencadangkan database lebih dulu.

Revision ID: a9d3f5b7c1e8
Revises: c2f7a9e4b681
Create Date: 2026-11-19 10:00:00 (WIB)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a9d3f5b7c1e8"
down_revision: Union[str, Sequence[str], None] = "c2f7a9e4b681"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CATATAN_ISI_ULANG = "isi ulang"

# Urutan penting dan masing-masing langkah aman diulang (NOT EXISTS / IS NULL). Bila migrasi terhenti di tengah, menjalankan
# ulang fungsi ini melengkapi yang kurang tanpa menggandakan.
_LANGKAH_ISI_ULANG = (
    # 1. Waktu bayar pesanan lama = waktu pesanan dibuat (waktu verifikasi aslinya tidak tercatat).
    """
    UPDATE orders
       SET dibayar_pada = COALESCE(tanggal, UTC_TIMESTAMP())
     WHERE status_konfirmasi = 'dikonfirmasi'
       AND status_pembayaran = 'dikonfirmasi'
       AND dibayar_pada IS NULL
    """,
    # 2. Satu baris penjualan per pesanan terverifikasi yang belum ada di buku. tanggal_wib = tanggal WIB dari waktu (UTC+7).
    f"""
    INSERT INTO penjualan (jenis, nomor_order, waktu, tanggal_wib, metode, subtotal, ongkir, alasan, catatan, dibuat_oleh)
    SELECT 'penjualan', o.id, o.dibayar_pada, DATE(DATE_ADD(o.dibayar_pada, INTERVAL 7 HOUR)), o.metode,
           COALESCE(o.total, 0), COALESCE(o.ongkir, 0), NULL, '{CATATAN_ISI_ULANG}', NULL
      FROM orders o
     WHERE o.status_konfirmasi = 'dikonfirmasi'
       AND o.status_pembayaran = 'dikonfirmasi'
       AND o.dibayar_pada IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM penjualan p WHERE p.nomor_order = o.id AND p.jenis = 'penjualan')
    """,
    # 3. Salinan item (harga dari harga_saat_itu; nama dan berat dari produk saat ini) untuk baris isi ulang yang belum punya item.
    f"""
    INSERT INTO penjualan_item (penjualan_id, produk_varian_id, nama_produk, berat_kg, harga_satuan, jumlah)
    SELECT p.id, oi.produk_varian_id, pr.nama, pv.berat, oi.harga_saat_itu, oi.jumlah
      FROM penjualan p
      JOIN order_items oi ON oi.order_id = p.nomor_order
      JOIN produk_varian pv ON pv.id = oi.produk_varian_id
      JOIN produk pr ON pr.id = pv.produk_id
     WHERE p.jenis = 'penjualan'
       AND p.catatan = '{CATATAN_ISI_ULANG}'
       AND NOT EXISTS (SELECT 1 FROM penjualan_item it WHERE it.penjualan_id = p.id)
    """,
)


def isi_ulang_buku_penjualan(koneksi) -> None:
    """Isi ulang buku dari pesanan lama. Idempoten. Dipisah dari upgrade() agar bisa diuji dijalankan dua kali."""
    for sql in _LANGKAH_ISI_ULANG:
        koneksi.execute(sa.text(sql))


def upgrade() -> None:
    op.add_column("orders", sa.Column("dibayar_pada", sa.DateTime(), nullable=True))

    op.create_table(
        "penjualan",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("jenis", sa.String(length=12), nullable=False),
        sa.Column("nomor_order", sa.Integer(), nullable=False),
        sa.Column("waktu", sa.DateTime(), nullable=False),
        sa.Column("tanggal_wib", sa.Date(), nullable=False),
        sa.Column("metode", sa.String(length=10), nullable=False),
        sa.Column("subtotal", sa.Integer(), nullable=False),
        sa.Column("ongkir", sa.Integer(), server_default="0", nullable=False),
        sa.Column("alasan", sa.String(length=255), nullable=True),
        sa.Column("catatan", sa.String(length=255), nullable=True),
        sa.Column("dibuat_oleh", sa.String(length=50), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nomor_order", "jenis", name="uq_penjualan_nomor_order_jenis"),
    )
    op.create_table(
        "penjualan_item",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("penjualan_id", sa.Integer(), nullable=False),
        sa.Column("produk_varian_id", sa.Integer(), nullable=False),
        sa.Column("nama_produk", sa.String(length=150), nullable=False),
        sa.Column("berat_kg", sa.Double(), nullable=False),
        sa.Column("harga_satuan", sa.Integer(), nullable=False),
        sa.Column("jumlah", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["penjualan_id"], ["penjualan.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index("ix_orders_status_pembayaran_dibayar_pada", "orders", ["status_pembayaran", "dibayar_pada"], unique=False)
    op.create_index("ix_orders_tanggal", "orders", ["tanggal"], unique=False)
    op.create_index("ix_penjualan_tanggal_wib", "penjualan", ["tanggal_wib"], unique=False)
    op.create_index("ix_penjualan_item_penjualan_id", "penjualan_item", ["penjualan_id"], unique=False)

    isi_ulang_buku_penjualan(op.get_bind())


def downgrade() -> None:
    # Indeks ix_penjualan_item_penjualan_id tidak dihapus terpisah: MySQL menolak (1553) melepas indeks yang dipakai foreign
    # key, dan indeksnya lenyap bersama tabelnya. Item dihapus lebih dulu karena merujuk ke penjualan.
    op.drop_table("penjualan_item")
    op.drop_table("penjualan")
    op.drop_index("ix_orders_tanggal", table_name="orders")
    op.drop_index("ix_orders_status_pembayaran_dibayar_pada", table_name="orders")
    op.drop_column("orders", "dibayar_pada")
