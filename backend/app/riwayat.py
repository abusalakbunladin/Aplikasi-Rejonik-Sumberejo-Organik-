"""Menulis riwayat harga varian dan riwayat tahap pesanan (tabel `riwayat_harga` dan `riwayat_status_order`, lihat models.py).

Pola yang sama dengan `buku_penjualan.py`:
- Fungsi di sini TIDAK melakukan commit. Pemanggil menulis riwayat dalam transaksi yang SAMA dengan perubahan yang dicatatnya,
  jadi bila penulisan riwayat gagal seluruh perubahan ikut batal (tidak ada harga atau tahap yang berubah tanpa jejak).
- Hanya bertambah: tabelnya dijaga event ORM yang menolak UPDATE dan DELETE (models.py). Koreksi berupa baris baru.
- Tanpa data pembeli (tanpa nama, telepon, atau alamat). `nomor_order` dan `produk_varian_id` bukan foreign key.
- Waktu lewat `waktu.sekarang_utc()` (UTC naif tanpa mikrodetik), dicari lewat modulnya supaya tes bisa membekukannya.

Riwayat dimulai pada hari migrasi P2. Pesanan dan harga yang sudah ada sebelumnya TIDAK diberi riwayat karangan.
"""
from datetime import datetime

from sqlalchemy.orm import Session

from app import waktu
from app.models import RiwayatHarga, RiwayatStatusOrder

# Nilai `oleh` selain username admin: tindakan pembeli lewat halaman pelacakan, dan tindakan otomatis server.
OLEH_PEMBELI = "pembeli"
OLEH_SISTEM = "sistem"

# Tahap akhir yang bukan hasil `status_order.tahap_order`: pesanan dihapus dari tabel `orders` (jejaknya tinggal di sini).
TAHAP_DIHAPUS = "dihapus"


def catat_harga(
    db: Session,
    produk_varian_id: int,
    harga_lama: int | None,
    harga_baru: int,
    oleh: str,
    saat: datetime | None = None,
) -> RiwayatHarga | None:
    """Catat perubahan harga satu varian. `harga_lama` None = varian baru dibuat.

    Mengembalikan None TANPA menulis apa pun bila harga tidak berubah (`harga_lama == harga_baru`): menyimpan ulang varian
    dengan harga yang sama bukan perubahan harga. `saat` (UTC naif) bawaannya `waktu.sekarang_utc()`.
    """
    if harga_lama == harga_baru:
        return None
    baris = RiwayatHarga(
        produk_varian_id=produk_varian_id,
        harga_lama=harga_lama,
        harga_baru=harga_baru,
        waktu=waktu.sekarang_utc() if saat is None else saat,
        oleh=oleh,
    )
    db.add(baris)
    return baris


def catat_status(
    db: Session,
    nomor_order: int,
    dari_tahap: str | None,
    ke_tahap: str,
    oleh: str,
    saat: datetime | None = None,
) -> RiwayatStatusOrder:
    """Catat satu perpindahan tahap pesanan.

    `dari_tahap` None = pesanan baru dibuat. Nama tahap mengikuti `status_order.tahap_order` (menunggu_alamat,
    menunggu_pembayaran, dikonfirmasi, ditolak, dibatalkan, kedaluwarsa) ditambah `TAHAP_DIHAPUS`. `oleh` = username admin,
    `OLEH_PEMBELI`, atau `OLEH_SISTEM`. `saat` (UTC naif) bawaannya `waktu.sekarang_utc()`; pemanggil yang juga menulis buku
    penjualan pada kejadian yang sama meneruskan `saat` yang sama supaya waktunya persis sama.
    """
    baris = RiwayatStatusOrder(
        nomor_order=nomor_order,
        dari_tahap=dari_tahap,
        ke_tahap=ke_tahap,
        waktu=waktu.sekarang_utc() if saat is None else saat,
        oleh=oleh,
    )
    db.add(baris)
    return baris
