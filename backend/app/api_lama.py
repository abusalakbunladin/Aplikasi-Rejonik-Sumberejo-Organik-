"""Kompatibilitas alamat API versi lama.

Sebelum rilis 1.1.0 API ada di akar (GET /produk, POST /order, /uploads/...). Rilis itu memindahkan semuanya ke /api,
sehingga frontend lama, Postman, bookmark, dan tes lama yang memanggil alamat lama tiba-tiba gagal. Modul ini
menerima alamat lama dan meneruskannya ke /api/..., dengan header `Deprecation: true` dan `Link: <alamat baru>`
supaya pemakainya tahu harus pindah. Matikan bila semua klien sudah pindah:  API_LAMA_AKTIF=false

Satu hal yang perlu dijaga: /produk juga rute HALAMAN di situs (React Router). Karena itu GET/HEAD dari peramban yang
membuka halaman (Sec-Fetch-Mode: navigate atau Accept: text/html) TIDAK dialihkan dan tetap menampilkan situs.
Permintaan lain ke alamat yang sama (fetch/Postman/curl) dialihkan ke API.
"""
import logging
import os

logger = logging.getLogger(__name__)

# Awalan alamat API lama (segmen pertama alamat). "uploads" = gambar unggahan, kini /api/uploads.
PREFIX_API_LAMA = frozenset({
    "login", "kategori", "konfigurasi", "konten", "laporan", "media", "order", "pemasok", "penyesuaian-stok",
    "pesan-kontak", "produk", "produk-varian", "penerimaan", "penggilingan", "hasil-giling", "pengemasan", "uploads",
})
_sudah_dilaporkan: set[str] = set()


def aktif() -> bool:
    return (os.getenv("API_LAMA_AKTIF") or "true").strip().lower() != "false"


def _buka_halaman(headers: dict[bytes, bytes]) -> bool:
    """Apakah permintaan ini peramban yang sedang membuka halaman (bukan fetch/gambar/Postman)?"""
    mode = headers.get(b"sec-fetch-mode", b"").decode("latin-1").lower()
    tujuan = headers.get(b"sec-fetch-dest", b"").decode("latin-1").lower()
    if mode == "navigate" or tujuan in ("document", "iframe", "frame"):
        return True
    return "text/html" in headers.get(b"accept", b"").decode("latin-1").lower()


class AlamatApiLama:
    """Middleware ASGI: tulis ulang /produk -> /api/produk untuk klien API lama."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not aktif():
            return await self.app(scope, receive, send)
        path = scope["path"]
        bagian = path.split("/", 2)
        awal = bagian[1] if len(bagian) > 1 else ""
        if awal not in PREFIX_API_LAMA:
            return await self.app(scope, receive, send)
        if awal != "uploads" and scope["method"] in ("GET", "HEAD") and _buka_halaman(dict(scope["headers"])):
            return await self.app(scope, receive, send)  # halaman situs (mis. /produk), bukan panggilan API

        baru = "/api" + path
        mentah = scope.get("raw_path") or path.encode()
        scope = dict(scope, path=baru, raw_path=b"/api" + mentah)
        if awal not in _sudah_dilaporkan:
            _sudah_dilaporkan.add(awal)
            logger.warning("Alamat API lama dipakai: /%s... Pindahkan pemanggilnya ke %s (API_LAMA_AKTIF=false mematikan dukungan ini)", awal, "/api/" + awal)

        async def kirim(pesan):
            if pesan["type"] == "http.response.start":
                pesan = dict(pesan)
                pesan["headers"] = [*pesan.get("headers", []), (b"deprecation", b"true"), (b"link", f'<{baru}>; rel="successor-version"'.encode("latin-1"))]
            await send(pesan)

        return await self.app(scope, receive, kirim)
