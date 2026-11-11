import asyncio
import contextlib
import logging
import os
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.frontend import pasang_frontend
from app.kedaluwarsa import loop_kedaluwarsa
from app.routers import (
    auth, kategori, produk, produk_varian, pemasok, produksi, order, laporan, penyesuaian_stok,
    media, konten, konfigurasi, pesan_kontak,
)
from app.storage import UPLOAD_DIR

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("ISI_AWAL", "true").lower() == "true":
        try:
            from app.seed import isi_awal
            await asyncio.to_thread(isi_awal)
        except Exception:
            logger.exception("Gagal mengisi konten bawaan. Pastikan database sudah dimigrasi: alembic upgrade head (atau python manage.py siapkan)")
    tugas = asyncio.create_task(loop_kedaluwarsa())
    yield
    tugas.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await tugas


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


_CSP_GAMBAR = "default-src 'none'; style-src 'unsafe-inline'; sandbox"


@app.middleware("http")
async def tambah_header(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")

    path = request.url.path
    if path.startswith("/api/uploads/"):
        response.headers.setdefault("Cache-Control", "public, max-age=604800")
        response.headers.setdefault("Content-Security-Policy", _CSP_GAMBAR)
    elif path.startswith("/api/"):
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
)
app.add_middleware(GZipMiddleware, minimum_size=1024)

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

api = APIRouter(prefix="/api")
for r in (
    auth.router, kategori.router, produk.router, produk_varian.router, pemasok.router,
    produksi.penerimaan_router, produksi.penggilingan_router, produksi.hasil_giling_router, produksi.pengemasan_router,
    order.router, laporan.router, penyesuaian_stok.router, media.router, konten.router, konfigurasi.router,
    pesan_kontak.router,
):
    api.include_router(r)
app.include_router(api)

app.mount("/api/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

pasang_frontend(app)
