"""Satu-satunya pintu perubahan saldo stok.

`ubah_stok` mengunci baris varian (SELECT ... FOR UPDATE), memperbarui `produk_varian.stok`, dan menulis buku mutasi
pada transaksi SQLAlchemy yang sama. Fungsi ini TIDAK commit; pemanggil harus commit/rollback bersama perubahan pesanan,
pengemasan, penyesuaian, atau penghapusan terkait.
"""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app import waktu
from app.models import MutasiStok, ProdukVarian

JENIS_SAH = frozenset({
    "pesanan_dibuat",
    "pesanan_ditolak",
    "pesanan_kedaluwarsa",
    "pesanan_dibatalkan_pembeli",
    "penjualan_dibatalkan_stok_kembali",
    "pesanan_dihapus",
    "pengemasan",
    "pengemasan_dihapus",
    "penyesuaian",
    "varian_dihapus",
    "saldo_awal",
})
MAKS_STOK = 2_147_483_647


class MutasiStokError(ValueError):
    """Mutasi tidak dapat diterapkan (jenis, jumlah, saldo, atau varian tidak valid)."""


@dataclass(frozen=True)
class HasilMutasiStok:
    produk_varian_id: int
    stok_sebelum: int
    stok_sesudah: int
    mutasi_id: int


def ubah_stok(
    db: Session,
    produk_varian_id: int,
    jumlah: int,
    jenis: str,
    *,
    rujukan_jenis: str | None = None,
    rujukan_id: int | None = None,
    oleh: str,
) -> HasilMutasiStok:
    """Terapkan perubahan stok bertanda dan catat satu mutasi dalam transaksi yang sama.

    `jumlah` positif menambah stok dan negatif mengurangi stok. Delta nol hanya diperbolehkan untuk saldo awal atau
    penanda penghapusan, agar saldo nol tetap memiliki jejak kejadian tanpa mengarang perubahan jumlah.
    """
    if jenis not in JENIS_SAH:
        raise MutasiStokError(f"Jenis mutasi stok tidak dikenal: {jenis!r}.")
    if isinstance(jumlah, bool) or not isinstance(jumlah, int):
        raise MutasiStokError("Jumlah mutasi stok harus bilangan bulat.")
    if jumlah == 0 and jenis not in {"saldo_awal", "varian_dihapus", "pengemasan_dihapus"}:
        raise MutasiStokError("Jumlah mutasi nol hanya berlaku untuk saldo awal atau penanda penghapusan.")
    if not oleh or len(oleh) > 50:
        raise MutasiStokError("Identitas pelaku mutasi wajib diisi (maksimal 50 karakter).")
    if rujukan_jenis is not None and len(rujukan_jenis) > 40:
        raise MutasiStokError("Jenis rujukan terlalu panjang.")

    varian = (
        db.query(ProdukVarian)
        .filter(ProdukVarian.id == produk_varian_id)
        .populate_existing()
        .with_for_update()
        .first()
    )
    if varian is None:
        raise MutasiStokError(f"Varian produk #{produk_varian_id} tidak ditemukan.")

    stok_sebelum = int(varian.stok or 0)
    stok_sesudah = stok_sebelum + jumlah
    if stok_sesudah < 0:
        raise MutasiStokError(f"Stok varian #{produk_varian_id} tidak cukup (tersedia {stok_sebelum}, perubahan {jumlah}).")
    if stok_sesudah > MAKS_STOK:
        raise MutasiStokError(f"Stok varian #{produk_varian_id} melebihi batas angka yang dapat disimpan.")

    saat = waktu.sekarang_utc()
    # Satu-satunya penulisan atribut `ProdukVarian.stok` di seluruh backend.
    varian.stok = stok_sesudah
    baris = MutasiStok(
        waktu=saat,
        tanggal_wib=waktu.tanggal_wib(saat),
        produk_varian_id=produk_varian_id,
        jenis=jenis,
        jumlah=jumlah,
        stok_sesudah=stok_sesudah,
        rujukan_jenis=rujukan_jenis,
        rujukan_id=rujukan_id,
        oleh=oleh,
    )
    db.add(baris)
    db.flush()
    return HasilMutasiStok(produk_varian_id, stok_sebelum, stok_sesudah, baris.id)
