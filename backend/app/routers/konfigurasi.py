import os

from fastapi import APIRouter

from app import __version__
from app.captcha import _captcha_aktif

router = APIRouter(prefix="/konfigurasi", tags=["Konfigurasi"])


@router.get("")
def konfigurasi_publik():
    kunci_situs = (os.getenv("TURNSTILE_SITE_KEY") or "").strip()
    return {
        "versi": __version__,
        "captcha_aktif": _captcha_aktif(),
        "turnstile_site_key": kunci_situs or None,
    }
