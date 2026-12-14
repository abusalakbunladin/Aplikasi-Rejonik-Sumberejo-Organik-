"""Menulis log aktivitas (tabel `log_aktivitas`, lihat models.py; P16).

Satu baris per tindakan penting admin, hanya bertambah. `catat` TIDAK melakukan commit: pemanggil menulis log dalam transaksi
yang sama dengan tindakannya (seperti buku penjualan), jadi tindakan yang gagal tidak meninggalkan log, dan log yang gagal
menulis membatalkan tindakannya.

ATURAN ISI (log ini bisa dibaca pemilik dan ikut tercadangkan, jadi TIDAK boleh memuat data pribadi): `ringkasan` disusun oleh
KODE pemanggil dari nomor, angka, dan kode baku saja. Jangan pernah memasukkan nama, telepon, alamat pembeli, atau teks bebas
yang diketik admin (mis. `alasan` pembatalan); rujuk lewat nomor pesanan, isinya ada di tabel aslinya.
"""
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import LogAktivitas

# Aksi yang dicatat. Nilainya dipakai sebagai filter di endpoint baca dan tidak boleh berganti arti.
AKSI_BATALKAN_PENJUALAN = "batalkan_penjualan"  # POST /order/{id}/batalkan-penjualan
AKSI_UBAH_HARGA = "ubah_harga"  # PUT /produk-varian/{id} bila harganya berubah
AKSI_UBAH_BATAS_STOK = "ubah_batas_stok"  # dicadangkan untuk P10 (belum ada kode yang menulisnya)
AKSI_EKSPOR = "ekspor"  # dicadangkan untuk P9
AKSI_TUTUP_BULAN = "tutup_bulan"  # POST /api/laporan/tutup-bulan/{bulan} (P15)
AKSI_PENGAMAN_BUKU = "pengaman_buku"  # tindakan manual DBA saat melepas/memasang trigger pelindung P14
AKSI_HAPUS_DATA_PEMBELI = "hapus_data_pembeli"  # dicadangkan untuk P17
AKSI_ATUR_AKUN_PELANGGAN = "atur_akun_pelanggan"
AKSI_RESET_PASSWORD_PELANGGAN = "reset_password_pelanggan"
AKSI_ATUR_PERAN = "atur_peran"  # python manage.py atur-peran (tambahan P16: mengubah siapa yang berhak adalah tindakan keamanan)
AKSI_SAH = (
    AKSI_BATALKAN_PENJUALAN, AKSI_UBAH_HARGA, AKSI_UBAH_BATAS_STOK, AKSI_EKSPOR, AKSI_TUTUP_BULAN,
    AKSI_HAPUS_DATA_PEMBELI, AKSI_ATUR_AKUN_PELANGGAN, AKSI_RESET_PASSWORD_PELANGGAN, AKSI_ATUR_PERAN, AKSI_PENGAMAN_BUKU,
)

MAKS_OLEH = 50
MAKS_OBJEK = 100
MAKS_RINGKASAN = 500


def rupiah(angka: int) -> str:
    """Rp35.000 (titik pemisah ribuan, tanpa spasi), sama dengan format di pesan WhatsApp dan panel admin."""
    return ("-" if angka < 0 else "") + f"Rp{abs(int(angka)):,}".replace(",", ".")


def _pangkas(teks: str, batas: int) -> str:
    """Potong dengan elipsis: kolom lebih pendek dari teks akan membuat MySQL (mode ketat) menolak seluruh penulisan, dan itu akan
    membatalkan tindakan admin hanya karena lognya terlalu panjang."""
    return teks if len(teks) <= batas else teks[: batas - 1] + "…"


def catat(
    db: Session, oleh: str, aksi: str, objek: str | None, ringkasan: str, saat: datetime | None = None,
) -> LogAktivitas:
    """Tambahkan satu baris log ke sesi `db` (tanpa commit). `saat` = UTC naif; kosong = `waktu.sekarang_utc()` (nilai bawaan kolom).
    `aksi` harus salah satu `AKSI_SAH`, selain itu ValueError (salah ketik tidak boleh menghasilkan log yang tak bisa disaring)."""
    if aksi not in AKSI_SAH:
        raise ValueError(f"Aksi log tidak dikenal: {aksi!r}. Pilihan: {', '.join(AKSI_SAH)}.")
    baris = LogAktivitas(
        oleh=_pangkas(oleh, MAKS_OLEH),
        aksi=aksi,
        objek=_pangkas(objek, MAKS_OBJEK) if objek else None,
        ringkasan=_pangkas(ringkasan, MAKS_RINGKASAN),
    )
    if saat is not None:
        baris.waktu = saat
    db.add(baris)
    return baris
