"""Menyajikan hasil build frontend (Frontend/dist) dari proses backend yang sama.

Dengan begini satu perintah (uvicorn app.main:app) cukup untuk menjalankan situs publik, panel admin, dan API:
  /api/...        -> API (juga /api/uploads/... untuk gambar)
  /assets/...     -> berkas hasil build (nama berkas memuat hash, boleh di-cache lama)
  lainnya         -> index.html (React Router yang mengurus /produk, /pesan, /admin/..., dst.)
Saat produksi di belakang nginx, nginx boleh tetap menyajikan berkas statis sendiri; bagian ini tidak mengganggu.
"""
import logging
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse

logger = logging.getLogger(__name__)

FOLDER_BACKEND = Path(__file__).resolve().parents[1]
BAWAAN_DIST = FOLDER_BACKEND.parent / "Frontend" / "dist"

CACHE_PANJANG = "public, max-age=31536000, immutable"
CACHE_SELALU_CEK = "no-cache"

HALAMAN_BELUM_DIBANGUN = """<!doctype html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Frontend belum dibangun</title>
<style>body{font-family:system-ui,sans-serif;max-width:40rem;margin:4rem auto;padding:0 1rem;line-height:1.6;color:#222}
code{background:#f1f1f1;padding:.15rem .4rem;border-radius:.25rem}h1{color:#1B5200}</style></head>
<body><h1>Backend berjalan, tetapi tampilan situs belum dibangun</h1>
<p>Folder <code>%(dist)s</code> belum berisi <code>index.html</code>. Bangun dulu frontend-nya:</p>
<pre><code>cd Frontend
npm install
npm run build</code></pre>
<p>Atau jalankan <code>jalankan.bat</code> (Windows) / <code>./jalankan.sh</code> (Linux/macOS) yang mengerjakannya otomatis.
API tetap bisa dipakai di <a href="/api/konfigurasi">/api/konfigurasi</a>.</p></body></html>"""


def folder_dist() -> Path:
    dari_env = (os.getenv("FRONTEND_DIST") or "").strip()
    return (Path(dari_env) if dari_env else BAWAAN_DIST).resolve()


def pasang_frontend(app: FastAPI) -> None:
    dist = folder_dist()
    ada = (dist / "index.html").is_file()
    if not ada:
        logger.warning("Frontend belum dibangun (%s/index.html tidak ada). Jalankan: cd Frontend && npm install && npm run build", dist)

    async def sajikan(request: Request, path: str = ""):
        # /api/... yang tidak dikenal harus 404 JSON, bukan halaman situs.
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")
        if not (dist / "index.html").is_file():
            return HTMLResponse(HALAMAN_BELUM_DIBANGUN % {"dist": dist}, status_code=503)

        if path:
            kandidat = (dist / path).resolve()
            if kandidat.is_file() and dist in kandidat.parents:
                cache = CACHE_PANJANG if path.startswith("assets/") else CACHE_SELALU_CEK
                return FileResponse(kandidat, headers={"Cache-Control": cache})
            if "." in path.rsplit("/", 1)[-1]:
                # Ada ekstensi (favicon.ico, foto.png, ...) tetapi berkasnya tidak ada: 404 sungguhan, bukan index.html.
                raise HTTPException(status_code=404, detail="Not Found")
        return FileResponse(dist / "index.html", headers={"Cache-Control": CACHE_SELALU_CEK})

    app.add_api_route("/", sajikan, methods=["GET", "HEAD"], include_in_schema=False)
    app.add_api_route("/{path:path}", sajikan, methods=["GET", "HEAD"], include_in_schema=False)
