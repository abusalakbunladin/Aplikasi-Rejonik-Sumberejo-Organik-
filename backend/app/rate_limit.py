import hashlib
import hmac
import os
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

class BatasPermintaan:
    def __init__(self, maks: int, detik: int):
        self.maks = maks
        self.detik = detik
        self._catatan: dict[str, deque] = defaultdict(deque)
        self._kunci = threading.Lock()

    def __call__(self, request: Request):
        if os.getenv("RATE_LIMIT_AKTIF", "true").lower() != "true":
            return

        ip = request.client.host if request.client else "tidak-diketahui"
        sekarang = time.monotonic()

        with self._kunci:
            riwayat = self._catatan[ip]
            while riwayat and sekarang - riwayat[0] > self.detik:
                riwayat.popleft()

            if len(riwayat) >= self.maks:
                tunggu = int(self.detik - (sekarang - riwayat[0])) + 1
                raise HTTPException(
                    status_code=429,
                    detail=f"Terlalu banyak permintaan. Coba lagi dalam {tunggu} detik.",
                    headers={"Retry-After": str(tunggu)},
                )
            riwayat.append(sekarang)

            if len(self._catatan) > 5000:
                for kunci in [k for k, v in self._catatan.items() if not v or sekarang - v[-1] > self.detik]:
                    del self._catatan[kunci]

def _angka_env(nama: str, bawaan: int) -> int:
    try:
        return int(os.getenv(nama, bawaan))
    except ValueError:
        return bawaan

batasi_order = BatasPermintaan(maks=_angka_env("RATE_LIMIT_ORDER_MAKS", 10), detik=60)
batasi_login = BatasPermintaan(maks=_angka_env("RATE_LIMIT_LOGIN_MAKS", 10), detik=60)
batasi_reset_password = BatasPermintaan(maks=_angka_env("RATE_LIMIT_RESET_PASSWORD_MAKS", 6), detik=15 * 60)
# Pelacakan status pesanan (publik, dipanggil halaman /pesan tiap 8 detik): batas lebih longgar.
batasi_lacak = BatasPermintaan(maks=_angka_env("RATE_LIMIT_LACAK_MAKS", 60), detik=60)
# Pencarian riwayat pesanan: satu IP mendapat paling banyak 10 percobaan per menit.
batasi_cek = BatasPermintaan(maks=_angka_env("RATE_LIMIT_CEK_MAKS", 10), detik=60)
# Formulir Kontak (publik): jatah kecil karena tiap pesan harus dibaca manusia.
batasi_kontak = BatasPermintaan(maks=_angka_env("RATE_LIMIT_KONTAK_MAKS", 5), detik=60)
# Pembuatan gambar CAPTCHA publik; nginx juga membatasi jalur ini pada lapisan depan.
batasi_captcha = BatasPermintaan(maks=_angka_env("RATE_LIMIT_CAPTCHA_MAKS", 30), detik=60)


class BatasGagalTelepon:
    """Membatasi percobaan per nomor telepon tanpa menyimpan nomor mentah di memori (kuncinya HMAC)."""
    def __init__(self, maks: int = 5, detik: int = 900):
        self.maks = maks
        self.detik = detik
        self._catatan: dict[str, deque] = defaultdict(deque)
        self._kunci = threading.Lock()

    @staticmethod
    def _hash(telepon_kanonik: str) -> str:
        rahasia = (os.getenv("SECRET_KEY") or "rejonik-rate-limit").encode("utf-8")
        return hmac.new(rahasia, telepon_kanonik.encode("ascii"), hashlib.sha256).hexdigest()

    def periksa(self, telepon_kanonik: str) -> int | None:
        """Kembalikan detik tunggu jika jatah gagal habis; None bila masih boleh mencoba."""
        if os.getenv("RATE_LIMIT_AKTIF", "true").lower() != "true":
            return None
        kunci = self._hash(telepon_kanonik)
        sekarang = time.monotonic()
        with self._kunci:
            riwayat = self._catatan[kunci]
            while riwayat and sekarang - riwayat[0] > self.detik:
                riwayat.popleft()
            if len(riwayat) >= self.maks:
                return self._sisa(riwayat, sekarang)
            return None

    def gagal(self, telepon_kanonik: str) -> int | None:
        """Catat kegagalan; kegagalan ke-n langsung mengembalikan waktu 429."""
        if os.getenv("RATE_LIMIT_AKTIF", "true").lower() != "true":
            return None
        kunci = self._hash(telepon_kanonik)
        sekarang = time.monotonic()
        with self._kunci:
            riwayat = self._catatan[kunci]
            while riwayat and sekarang - riwayat[0] > self.detik:
                riwayat.popleft()
            riwayat.append(sekarang)
            tunggu = self._sisa(riwayat, sekarang) if len(riwayat) >= self.maks else None
            if len(self._catatan) > 5000:
                for lama, catatan in list(self._catatan.items()):
                    if not catatan or sekarang - catatan[-1] > self.detik:
                        del self._catatan[lama]
            return tunggu

    def catat(self, telepon_kanonik: str) -> int | None:
        """Catat satu percobaan (apa pun hasilnya) dan kembalikan detik tunggu bila jatah baru saja habis."""
        return self.gagal(telepon_kanonik)

    def _sisa(self, riwayat: deque, sekarang: float) -> int:
        return max(1, int(self.detik - (sekarang - riwayat[0])) + 1)

    def berhasil(self, telepon_kanonik: str) -> None:
        kunci = self._hash(telepon_kanonik)
        with self._kunci:
            self._catatan.pop(kunci, None)


# Cek Pesanan hanya memakai nomor telepon, jadi tidak ada "kegagalan" untuk dihitung: SETIAP pencarian per nomor
# kanonik dihitung (berhasil atau tidak) dan tidak direset oleh pencarian yang berhasil.
batasi_cek_telepon = BatasGagalTelepon(maks=_angka_env("RATE_LIMIT_CEK_TELEPON_MAKS", 10), detik=15 * 60)
