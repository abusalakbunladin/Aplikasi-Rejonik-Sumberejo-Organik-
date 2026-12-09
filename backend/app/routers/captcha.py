from fastapi import APIRouter, Depends, Response

from app.captcha import _captcha_aktif, buat_tantangan
from app.rate_limit import batasi_captcha

router = APIRouter(prefix="/captcha", tags=["CAPTCHA"])


@router.get("", dependencies=[Depends(batasi_captcha)])
def tantangan_captcha(response: Response):
    """Publik: kirim satu soal hitung dalam gambar SVG data URI, tanpa memuat aset eksternal."""
    response.headers["Cache-Control"] = "no-store"
    if not _captcha_aktif():
        response.status_code = 404
        return {"detail": "CAPTCHA tidak aktif."}
    return buat_tantangan()


@router.get("/login", dependencies=[Depends(batasi_captcha)])
def tantangan_captcha_login(response: Response):
    """Soal CAPTCHA untuk login dan pendaftaran akun, selalu aktif terlepas dari pengaturan CAPTCHA pesanan."""
    response.headers["Cache-Control"] = "no-store"
    return buat_tantangan()
