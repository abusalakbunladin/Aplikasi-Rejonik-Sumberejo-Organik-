"""Tahap pesanan yang dilihat admin dan pembeli.

Di database, pesanan memakai dua kolom: `status_konfirmasi` (keputusan admin atas alamat / pengambilan) dan
`status_pembayaran` (verifikasi bukti pembayaran oleh admin). Keduanya dirangkum menjadi satu `tahap` agar tab
admin dan label status tidak menyesatkan, mis. pesanan yang alamatnya sudah disetujui tetapi belum dibayar
tidak lagi tampil sebagai "Dikonfirmasi".

Alur normal:
    menunggu_alamat -> menunggu_pembayaran -> dikonfirmasi
Cabang akhir: ditolak (admin menolak alamat atau pembayaran), dibatalkan (pembeli), kedaluwarsa (lewat batas waktu).
"""

MENUNGGU_ALAMAT = "menunggu_alamat"
MENUNGGU_PEMBAYARAN = "menunggu_pembayaran"
DIKONFIRMASI = "dikonfirmasi"
DITOLAK = "ditolak"
DIBATALKAN = "dibatalkan"
KEDALUWARSA = "kedaluwarsa"


def tahap_order(status_konfirmasi: str | None, status_pembayaran: str | None) -> str:
    """Rangkum dua kolom status menjadi satu tahap. Nilai yang tidak dikenal diperlakukan sebagai menunggu alamat."""
    if status_konfirmasi in (DITOLAK, DIBATALKAN, KEDALUWARSA):
        return status_konfirmasi
    if status_konfirmasi == "dikonfirmasi":
        if status_pembayaran == "dikonfirmasi":
            return DIKONFIRMASI
        if status_pembayaran == "ditolak":
            return DITOLAK
        return MENUNGGU_PEMBAYARAN
    return MENUNGGU_ALAMAT
