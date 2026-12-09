"""CAPTCHA hitung lokal: token bertanda tangan, nonce sekali pakai di MySQL, tanpa layanan eksternal."""
import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time
from datetime import UTC, datetime

from fastapi import Header, HTTPException, Request
from sqlalchemy.exc import IntegrityError

from app.captcha_gambar import buat_soal, gambar_data_uri

logger = logging.getLogger(__name__)
_POLA_NONCE = re.compile(r"^[A-Za-z0-9_-]{24,64}$")
_POLA_JAWABAN = re.compile(r"^\d{1,4}$")


def _captcha_aktif() -> bool:
    return (os.getenv("CAPTCHA_AKTIF", "false") or "false").strip().lower() == "true"


def _angka_env(nama: str, bawaan: int, minimum: int = 1, maksimum: int = 86400) -> int:
    try:
        nilai = int(os.getenv(nama, str(bawaan)))
    except (TypeError, ValueError):
        return bawaan
    return nilai if minimum <= nilai <= maksimum else bawaan


def _kunci_hmac() -> bytes:
    rahasia = (os.getenv("SECRET_KEY") or "").strip()
    if len(rahasia) < 32:
        raise HTTPException(status_code=503, detail="Layanan verifikasi CAPTCHA sedang bermasalah. Hubungi admin situs.")
    return hmac.new(rahasia.encode("utf-8"), b"captcha-v1", hashlib.sha256).digest()


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_baca(teks: str) -> bytes:
    return base64.urlsafe_b64decode(teks + "=" * (-len(teks) % 4))


def _buat_tantangan_internal() -> tuple[dict, int]:
    soal, jawaban = buat_soal()
    nonce = secrets.token_urlsafe(24)
    terbit = int(time.time())
    berlaku = _angka_env("CAPTCHA_BERLAKU_DETIK", 180, 30, 900)
    kedaluwarsa = terbit + berlaku
    kunci = _kunci_hmac()
    hash_jawaban = hmac.new(kunci, f"{nonce}:{jawaban}".encode("ascii"), hashlib.sha256).hexdigest()
    payload = {
        "nonce": nonce,
        "terbit": terbit,
        "kedaluwarsa": kedaluwarsa,
        "hash_jawaban": hash_jawaban,
    }
    isi = _b64url(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    tanda = _b64url(hmac.new(kunci, isi.encode("ascii"), hashlib.sha256).digest())
    return {
        "id": f"{isi}.{tanda}",
        "gambar": gambar_data_uri(soal),
        "berlaku_detik": berlaku,
    }, jawaban


def buat_tantangan() -> dict:
    """Bentuk publik untuk GET /captcha; jawaban tidak pernah dikirim ke pemanggil."""
    tantangan, _jawaban = _buat_tantangan_internal()
    return tantangan


def _bakar_nonce(nonce: str, kedaluwarsa: int) -> None:
    """Simpan nonce dan COMMIT memakai sesi sendiri sebelum pesanan diproses."""
    from app.database import SessionLocal
    from app.models import CaptchaTerpakai

    waktu_kedaluwarsa = datetime.fromtimestamp(kedaluwarsa, UTC).replace(tzinfo=None)
    sekarang = datetime.now(UTC).replace(tzinfo=None)
    try:
        with SessionLocal() as db:
            # Catatan nonce hanya diperlukan sampai tantangannya kedaluwarsa.
            # Bersihkan catatan lama secara bertahap pada setiap percobaan bertanda tangan valid
            # agar tabel tidak terus membesar dan tidak memerlukan pekerjaan cron tambahan.
            db.query(CaptchaTerpakai).filter(
                CaptchaTerpakai.kedaluwarsa <= sekarang
            ).delete(synchronize_session=False)
            db.add(CaptchaTerpakai(nonce=nonce, kedaluwarsa=waktu_kedaluwarsa))
            db.commit()
    except IntegrityError:
        raise HTTPException(status_code=400, detail="Soal CAPTCHA sudah kedaluwarsa atau pernah digunakan. Muat soal baru.") from None
    except HTTPException:
        raise
    except Exception as e:
        # Tidak memasukkan detail query, ID tantangan, nonce, atau jawaban ke log.
        logger.error("Database gagal mencatat pemakaian CAPTCHA (%s)", type(e).__name__)
        raise HTTPException(status_code=503, detail="Layanan verifikasi CAPTCHA sedang bermasalah. Coba lagi nanti.") from None


def verifikasi_tantangan(id_tantangan: str | None, jawaban: str | None) -> None:
    """Verifikasi tanda tangan, bakar nonce, lalu periksa waktu dan jawaban."""
    if not id_tantangan:
        raise HTTPException(status_code=400, detail="Verifikasi CAPTCHA belum dikirim. Muat soal dan isi jawabannya.")
    if len(id_tantangan) > 2048 or id_tantangan.count(".") != 1:
        raise HTTPException(status_code=400, detail="Tantangan CAPTCHA tidak valid. Muat soal baru.")

    try:
        isi, tanda = id_tantangan.split(".", 1)
        kunci = _kunci_hmac()
        tanda_benar = _b64url(hmac.new(kunci, isi.encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(tanda, tanda_benar):
            raise ValueError("tanda tangan tidak cocok")
        payload = json.loads(_b64url_baca(isi).decode("utf-8"))
        nonce = payload["nonce"]
        terbit = payload["terbit"]
        kedaluwarsa = payload["kedaluwarsa"]
        hash_jawaban = payload["hash_jawaban"]
        if (
            not isinstance(nonce, str) or not _POLA_NONCE.fullmatch(nonce)
            or type(terbit) is not int or type(kedaluwarsa) is not int
            or not isinstance(hash_jawaban, str) or not re.fullmatch(r"[0-9a-f]{64}", hash_jawaban)
            or kedaluwarsa <= terbit
        ):
            raise ValueError("payload tidak valid")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Tantangan CAPTCHA tidak valid. Muat soal baru.") from None

    # Harus terpisah dari transaksi endpoint pesanan; commit ini tidak ikut rollback bila penyimpanan pesanan gagal.
    _bakar_nonce(nonce, kedaluwarsa)

    sekarang = int(time.time())
    if sekarang > kedaluwarsa:
        raise HTTPException(status_code=400, detail="Soal CAPTCHA sudah kedaluwarsa atau pernah digunakan. Muat soal baru.")
    batas_minimum = _angka_env("CAPTCHA_MIN_DETIK", 2, 1, 30)
    if sekarang - terbit < batas_minimum:
        raise HTTPException(status_code=400, detail="Jawaban dikirim terlalu cepat. Tunggu sebentar lalu muat soal baru.")
    if jawaban is None or not str(jawaban).strip():
        raise HTTPException(status_code=400, detail="Jawaban CAPTCHA belum diisi. Muat soal baru lalu isi jawabannya.")
    jawaban_normal = str(jawaban).strip()
    if not _POLA_JAWABAN.fullmatch(jawaban_normal):
        raise HTTPException(status_code=400, detail="Jawaban CAPTCHA tidak benar. Silakan muat soal baru.")

    hash_masuk = hmac.new(kunci, f"{nonce}:{jawaban_normal}".encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(hash_jawaban, hash_masuk):
        raise HTTPException(status_code=400, detail="Jawaban CAPTCHA tidak benar. Silakan muat soal baru.")


def wajib_captcha(
    request: Request,
    x_captcha_id: str | None = Header(default=None, alias="X-Captcha-Id"),
    x_captcha_jawaban: str | None = Header(default=None, alias="X-Captcha-Jawaban"),
):
    if not _captcha_aktif():
        return
    verifikasi_tantangan(x_captcha_id, x_captcha_jawaban)


def wajib_captcha_login(
    request: Request,
    x_captcha_id: str | None = Header(default=None, alias="X-Captcha-Id"),
    x_captcha_jawaban: str | None = Header(default=None, alias="X-Captcha-Jawaban"),
):
    """Login dan pendaftaran pelanggan selalu memerlukan CAPTCHA, meski CAPTCHA pesanan dimatikan."""
    verifikasi_tantangan(x_captcha_id, x_captcha_jawaban)
