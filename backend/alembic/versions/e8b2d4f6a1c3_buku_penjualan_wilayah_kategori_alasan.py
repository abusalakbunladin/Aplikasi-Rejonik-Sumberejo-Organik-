"""buku penjualan: wilayah, tanggal pesan, kategori item, kode alasan, dan stok dikembalikan (P1)

Hanya MENAMBAH kolom, semuanya boleh NULL (tidak ada kolom lama yang diubah):
- penjualan.provinsi, penjualan.kota : wilayah pengiriman pesanan (tanpa alamat jalan, nama, atau telepon pembeli).
- penjualan.dipesan_pada             : salinan orders.tanggal (UTC naif), waktu pesanan dibuat.
- penjualan.alasan_kode              : pilihan alasan pembatalan (barang_rusak, salah_kirim, pembeli_membatalkan,
                                       pembayaran_bermasalah, lainnya); NULL untuk penjualan dan pembatalan lama.
- penjualan.stok_dikembalikan        : boolean, apakah stok kembali saat pembatalan (sebelumnya hanya teks di `catatan`).
- penjualan_item.kategori            : salinan nama kategori produk; milik item karena satu pesanan bisa berisi kategori berbeda.

PENGAYAAN BARIS LAMA (satu-satunya pengecualian prinsip "buku tanpa UPDATE"). Kolom baru di atas diisi untuk baris yang sudah
ada, lewat SQL di migrasi ini (bukan lewat ORM; penjaga ORM `before_update` tidak dilonggarkan):
- provinsi, kota, dipesan_pada dari `orders` (lewat nomor_order); baris pembatalan yang pesanannya sudah dihapus meminjam
  dari baris penjualan yang dibatalkannya di buku yang sama.
- kategori item dari produk SAAT INI (produk_varian -> produk -> kategori); item pembatalan yang produknya sudah dihapus
  meminjam dari item penjualan yang dibatalkannya.
- stok_dikembalikan dari teks `catatan` ("stok dikembalikan" / "stok tidak dikembalikan") pada baris pembatalan.
Yang tidak dapat ditelusuri (pesanan, varian, atau kategori sudah hilang) dibiarkan NULL, bukan ditebak. Hanya kolom BARU
yang berisi NULL yang diisi: tidak ada angka (subtotal, ongkir, jumlah, harga), tanggal, atau teks lama yang diubah.
alasan_kode baris lama sengaja tidak diisi (alasannya teks bebas; menebak kodenya dari teks tidak dapat dipercaya).
Hasil pengayaan berstatus PERKIRAAN: kategori adalah kategori produk saat migrasi (bisa sudah diganti sejak penjualan),
dan baris bercatatan "isi ulang" (migrasi a9d3f5b7c1e8) memang sudah perkiraan sejak awal.

Langkah pengayaan idempoten (hanya mengisi kolom yang masih NULL; dijalankan dua kali hasilnya sama). Fungsinya
`perkaya_buku_penjualan` hanya untuk migrasi ini dan tes: memanggilnya di waktu lain akan memberi baris yang kolomnya
NULL kategori produk terbaru, bukan kategori saat kejadian.

Penambahan/penghapusan kolom diperiksa dulu (aman diulang): DDL MySQL tidak bisa di-rollback, jadi migrasi yang terhenti di
tengah dapat dijalankan ulang tanpa galat "duplicate column".

PERHATIAN downgrade: menghapus kolom-kolom ini beserta isinya (alasan_kode dan stok_dikembalikan yang sudah dicatat aplikasi
hilang; teks di `catatan` tetap ada). `python manage.py siapkan` / `deploy.sh --migrasi` mencadangkan database lebih dulu.

Revision ID: e8b2d4f6a1c3
Revises: a9d3f5b7c1e8
Create Date: 2026-11-20 15:00:00 (WIB)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e8b2d4f6a1c3"
down_revision: Union[str, Sequence[str], None] = "a9d3f5b7c1e8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def _kolom_baru() -> list[tuple[str, sa.Column]]:
    """Kolom baru per tabel. Objek Column dibuat baru tiap dipanggil (satu objek Column tidak boleh dipakai dua kali)."""
    return [
        ("penjualan", sa.Column("provinsi", sa.String(length=100), nullable=True)),
        ("penjualan", sa.Column("kota", sa.String(length=100), nullable=True)),
        ("penjualan", sa.Column("dipesan_pada", sa.DateTime(), nullable=True)),
        ("penjualan", sa.Column("alasan_kode", sa.String(length=30), nullable=True)),
        ("penjualan", sa.Column("stok_dikembalikan", sa.Boolean(), nullable=True)),
        ("penjualan_item", sa.Column("kategori", sa.String(length=100), nullable=True)),
    ]


# Teks `catatan` yang ditulis catat_pembatalan (backend/app/buku_penjualan.py). Disalin di sini, bukan di-import, supaya
# migrasi tetap berarti sama walau kode aplikasi berubah.
_CATATAN_STOK_KEMBALI = "stok dikembalikan"
_CATATAN_STOK_TIDAK_KEMBALI = "stok tidak dikembalikan"

# Urutan penting; tiap langkah hanya mengisi kolom yang masih NULL dan aman diulang.
_LANGKAH_PENGAYAAN = (
    # 1. Wilayah dan tanggal pesan dari pesanan (baris penjualan maupun pembatalan; pesanan yang sudah dihapus tidak cocok).
    """
    UPDATE penjualan p
      JOIN orders o ON o.id = p.nomor_order
       SET p.provinsi     = COALESCE(p.provinsi, o.provinsi),
           p.kota         = COALESCE(p.kota, o.kota),
           p.dipesan_pada = COALESCE(p.dipesan_pada, o.tanggal)
     WHERE p.provinsi IS NULL OR p.kota IS NULL OR p.dipesan_pada IS NULL
    """,
    # 2. Pembatalan yang pesanannya sudah dihapus: pinjam dari baris penjualan yang dibatalkannya (sudah terisi di langkah 1).
    """
    UPDATE penjualan b
      JOIN penjualan a ON a.nomor_order = b.nomor_order AND a.jenis = 'penjualan'
       SET b.provinsi     = COALESCE(b.provinsi, a.provinsi),
           b.kota         = COALESCE(b.kota, a.kota),
           b.dipesan_pada = COALESCE(b.dipesan_pada, a.dipesan_pada)
     WHERE b.jenis = 'pembatalan'
       AND (b.provinsi IS NULL OR b.kota IS NULL OR b.dipesan_pada IS NULL)
    """,
    # 3. Kategori item dari produk saat ini. Produk tanpa kategori, varian yang sudah dihapus, atau produk yang sudah dihapus
    #    tidak cocok dengan JOIN dan tetap NULL.
    """
    UPDATE penjualan_item it
      JOIN produk_varian pv ON pv.id = it.produk_varian_id
      JOIN produk pr ON pr.id = pv.produk_id
      JOIN kategori k ON k.id = pr.kategori_id
       SET it.kategori = k.nama
     WHERE it.kategori IS NULL
    """,
    # 4. Item pembatalan yang produknya sudah tidak ada: pinjam dari item penjualan yang dibatalkannya (varian yang sama).
    """
    UPDATE penjualan_item ib
      JOIN penjualan b ON b.id = ib.penjualan_id AND b.jenis = 'pembatalan'
      JOIN penjualan a ON a.nomor_order = b.nomor_order AND a.jenis = 'penjualan'
      JOIN penjualan_item ia ON ia.penjualan_id = a.id AND ia.produk_varian_id = ib.produk_varian_id AND ia.kategori IS NOT NULL
       SET ib.kategori = ia.kategori
     WHERE ib.kategori IS NULL
    """,
    # 5. stok_dikembalikan dari teks catatan pembatalan. Teks lain (atau kosong) dibiarkan NULL.
    f"""
    UPDATE penjualan
       SET stok_dikembalikan = (catatan = '{_CATATAN_STOK_KEMBALI}')
     WHERE jenis = 'pembatalan'
       AND stok_dikembalikan IS NULL
       AND catatan IN ('{_CATATAN_STOK_KEMBALI}', '{_CATATAN_STOK_TIDAK_KEMBALI}')
    """,
)


def perkaya_buku_penjualan(koneksi) -> None:
    """Isi kolom baru pada baris buku yang sudah ada. Idempoten. Dipisah dari upgrade() agar bisa diuji dijalankan dua kali."""
    for sql in _LANGKAH_PENGAYAAN:
        koneksi.execute(sa.text(sql))


def _kolom_ada(tabel: str, nama: str) -> bool:
    return nama in {c["name"] for c in sa.inspect(op.get_bind()).get_columns(tabel)}


def upgrade() -> None:
    for tabel, kolom in _kolom_baru():
        if not _kolom_ada(tabel, kolom.name):
            op.add_column(tabel, kolom)
    perkaya_buku_penjualan(op.get_bind())


def downgrade() -> None:
    for tabel, kolom in reversed(_kolom_baru()):
        if _kolom_ada(tabel, kolom.name):
            op.drop_column(tabel, kolom.name)
