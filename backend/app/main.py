import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app import __version__, api_lama
from app.api_lama import AlamatApiLama
from app.frontend import pasang_frontend
from app.routers import (
    auth, kategori, produk, produk_varian, pemasok, produksi, order, laporan, penyesuaian_stok,
    media, konten, dokumen, konfigurasi, pesan_kontak, log_aktivitas, privasi, captcha,
)
from app.storage import UPLOAD_DIR

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Jangan layani endpoint dengan skema lama: model ORM akan menghasilkan 500 berulang (mis. kolom
    # orders.status_pembayaran belum ada). Migrasi tetap dijalankan lewat manage.py agar database lama
    # dicadangkan lebih dulu; pemeriksaan ini hanya memberi pesan yang tegas dan menghentikan startup.
    from app.bootstrap import kolom_yang_kurang

    kurang = await asyncio.to_thread(kolom_yang_kurang)
    if kurang:
        rincian = ", ".join(kurang[:12])
        if len(kurang) > 12:
            rincian += f", dan {len(kurang) - 12} kolom/tabel lainnya"
        raise RuntimeError(
            "Struktur database belum sesuai dengan versi aplikasi: " + rincian + ". "
            "Jalankan `python manage.py siapkan` dari folder backend/ (atau `python jalankan.py` dari folder utama), "
            "lalu mulai ulang server."
        )

    # Isi konten & katalog bawaan bila belum pernah diisi (aman diulang).
    if os.getenv("ISI_AWAL", "true").lower() == "true":
        try:
            from app.seed import isi_awal
            await asyncio.to_thread(isi_awal)
        except Exception:
            logger.exception("Gagal mengisi konten bawaan. Pastikan database sudah dimigrasi: alembic upgrade head (atau python manage.py siapkan)")
    yield


_produksi = os.getenv("APP_ENV", "development").lower() == "production"

app = FastAPI(
    title="Rejonik - Main",
    version=__version__,
    lifespan=lifespan,
    docs_url=None if _produksi else "/api/docs",
    redoc_url=None if _produksi else "/api/redoc",
    openapi_url=None if _produksi else "/api/openapi.json",
)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    errors = [{"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


# Berkas SVG hanya aman dimuat lewat <img>; bila dibuka langsung, skrip di dalamnya tidak boleh jalan.
_CSP_GAMBAR = "default-src 'none'; style-src 'unsafe-inline'; sandbox"


@app.middleware("http")
async def tambah_header(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    # Kebijakan asal perujuk tetap ketat tanpa perlu mengirim identitas situs ke penyedia verifikasi eksternal.
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")

    path = request.url.path
    if path.startswith("/api/uploads/"):
        response.headers.setdefault("Cache-Control", "public, max-age=604800")
        response.headers.setdefault("Content-Security-Policy", _CSP_GAMBAR)
    elif path.startswith("/api/"):
        # Jawaban API (konten, stok, pesanan) harus selalu segar setelah admin mengubah sesuatu.
        response.headers.setdefault("Cache-Control", "no-store")
    return response


default_origins = "http://localhost:5173,http://127.0.0.1:5173"
origins = [o.strip() for o in os.getenv("CORS_ORIGINS", default_origins).split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count"],  # jumlah total hasil di GET /api/order; tanpa ini browser lintas origin tidak bisa membacanya
)
app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(AlamatApiLama)  # paling luar: alamat API lama (tanpa /api) ditulis ulang sebelum yang lain berjalan

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

api = APIRouter(prefix="/api")
for r in (
    auth.router, kategori.router, produk.router, produk_varian.router, pemasok.router,
    produksi.penerimaan_router, produksi.penggilingan_router, produksi.hasil_giling_router, produksi.pengemasan_router,
    order.router, laporan.router, penyesuaian_stok.router, media.router, dokumen.router, konten.router, konfigurasi.router,
    pesan_kontak.router, log_aktivitas.router, privasi.router, captcha.router,
):
    api.include_router(r)
app.include_router(api)


async def _tolak_akses_dokumen_melalui_uploads():
    from fastapi import HTTPException
    raise HTTPException(status_code=404, detail="Dokumen tidak tersedia melalui jalur unggah gambar")


async def _tolak_akses_file_dokumen_melalui_uploads(nama_file: str):
    from fastapi import HTTPException
    raise HTTPException(status_code=404, detail="Dokumen tidak tersedia melalui jalur unggah gambar")


# Harus didaftarkan sebelum StaticFiles: dokumen hanya boleh diunduh melalui /api/dokumen/{id}/unduh.
app.add_api_route("/api/uploads/dokumen", _tolak_akses_dokumen_melalui_uploads, methods=["GET", "HEAD"], include_in_schema=False)
app.add_api_route("/api/uploads/dokumen/{nama_file:path}", _tolak_akses_file_dokumen_melalui_uploads, methods=["GET", "HEAD"], include_in_schema=False)
app.mount("/api/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")



def _alihkan(tujuan: str):
    async def handler():
        return RedirectResponse(tujuan, status_code=307)
    return handler


# Dokumentasi API pindah ke /api/docs. Alamat lamanya diarahkan ke sana (hanya bila dokumentasi memang aktif).
if not _produksi and api_lama.aktif():
    for _lama, _baru in (("/docs", "/api/docs"), ("/redoc", "/api/redoc"), ("/openapi.json", "/api/openapi.json")):
        app.add_api_route(_lama, _alihkan(_baru), methods=["GET"], include_in_schema=False)

# Harus paling akhir: menangkap semua alamat lain dan menyerahkannya ke React Router.
pasang_frontend(app)
