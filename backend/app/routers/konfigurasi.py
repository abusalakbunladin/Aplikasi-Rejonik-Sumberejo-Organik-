from fastapi import APIRouter

from app import __version__
from app.captcha import _captcha_aktif

router = APIRouter(prefix="/konfigurasi", tags=["Konfigurasi"])


@router.get("")
def konfigurasi_publik():
    """Publik. Memberi tahu frontend versi aplikasi dan apakah CAPTCHA lokal diwajibkan."""
    return {"versi": __version__, "captcha_aktif": _captcha_aktif()}
