import hashlib
import hmac
import logging
import os
from dotenv import load_dotenv
from datetime import datetime, timedelta, UTC
import jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.models import User

logger = logging.getLogger(__name__)

# Tes menyetel REJONIK_TANPA_DOTENV=1 supaya backend/.env sungguhan (berisi kunci rahasia) tidak ikut terbaca.
if not os.getenv("REJONIK_TANPA_DOTENV"):
    load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY belum di-set. Isi SECRET_KEY di file .env dulu sebelum "
        "menjalankan aplikasi ini (dipakai buat sign JWT token login, jangan "
        "sampai kosong atau pakai nilai default yang gampang ditebak)."
    )
PANJANG_MIN_SECRET_KEY = 32
if (os.getenv("APP_ENV") or "development").strip().lower() == "production" and len(SECRET_KEY.strip()) < PANJANG_MIN_SECRET_KEY:
    raise RuntimeError(
        f"SECRET_KEY terlalu pendek untuk APP_ENV=production (minimal {PANJANG_MIN_SECRET_KEY} karakter). "
        "Buat yang kuat dengan:  python -c \"import secrets; print(secrets.token_hex(32))\""
    )
# Nilai contoh/percobaan yang sering lolos ke server sungguhan. Tidak boleh dipakai sebagai kunci atau sandi.
KUNCI_LEMAH = frozenset({
    "rahasia", "rahasia123", "secret", "secretkey", "secret123", "changeme", "ganti-saya", "password", "admin",
    "admin123", "12345678", "123456789", "qwerty", "rejonik", "rejonik123",
})
SANDI_ADMIN_LEMAH = frozenset({
    "admin", "admin123", "admin1234", "password", "password123", "12345678", "123456789", "qwerty123",
    "rahasia123", "sandi123", "rejonik", "rejonik123",
})
_PRODUKSI = (os.getenv("APP_ENV") or "development").strip().lower() == "production"
if SECRET_KEY.strip().lower() in KUNCI_LEMAH:
    if _PRODUKSI:
        raise RuntimeError(
            "SECRET_KEY memakai nilai contoh yang mudah ditebak (mis. rahasia123) dan ditolak untuk APP_ENV=production. "
            "Buat yang kuat dengan:  python -c \"import secrets; print(secrets.token_hex(32))\""
        )
    logger.warning("SECRET_KEY memakai nilai contoh yang mudah ditebak. Ganti sebelum dipakai di server sungguhan (python manage.py cek).")
elif len(SECRET_KEY.strip()) < PANJANG_MIN_SECRET_KEY:
    logger.warning("SECRET_KEY kurang dari %s karakter. Cukup untuk uji coba lokal, tetapi wajib diperpanjang di production.", PANJANG_MIN_SECRET_KEY)
ALGORITHM = "HS256"
# Masa berlaku login admin: 6 jam sejak masuk (tetap, tidak diperpanjang oleh aktivitas). Dipakai untuk token JWT dan
# umur cookie sesi sekaligus (routers/auth.py), jadi cukup ubah angka ini.
ACCESS_TOKEN_EXPIRE_MINUTES = 6 * 60
# Token login admin disimpan peramban sebagai cookie HttpOnly (tidak terbaca skrip halaman, jadi tidak bisa dicuri lewat XSS).
COOKIE_SESI = "rejonik_sesi"
COOKIE_SESI_PELANGGAN = "rejonik_pelanggan"
HEADER_CSRF = "X-Requested-With"
NILAI_CSRF = "rejonik-admin"
NILAI_CSRF_PELANGGAN = "rejonik-pelanggan"

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

_HASH_PALSU = pwd_context.hash("hash-palsu-untuk-menyamakan-waktu")

def authenticate_user(db: Session, username: str, password: str):
    user = db.query(User).filter(User.username == username).first()
    if not user:
        verify_password(password, _HASH_PALSU) 
        return False
    if not verify_password(password, user.hashed_password):
        return False
    return user

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now(UTC) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def verify_token(token: str):
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None

def sandi_admin_lemah(sandi: str) -> bool:
    """Sandi terlalu pendek atau termasuk daftar sandi contoh yang paling sering dicoba penyerang."""
    s = (sandi or "").strip().lower()
    return len(s) < 8 or s in SANDI_ADMIN_LEMAH


def buat_token_lacak(order_id: int) -> str:
    """Token pelacakan pesanan publik: tanda tangan HMAC dari nomor pesanan memakai SECRET_KEY (128 bit).

    Nomor pesanan berurutan dan mudah ditebak, jadi nomor saja tidak cukup untuk melihat data pembeli. Token ini hanya
    diterima pembeli saat memesan. Tanpa kolom baru di database, dan tidak bisa dihitung tanpa SECRET_KEY.
    """
    pesan = f"rejonik-lacak-v1:{int(order_id)}".encode()
    return hmac.new(SECRET_KEY.encode(), pesan, hashlib.sha256).hexdigest()[:32]


def token_lacak_cocok(order_id: int, token: str | None) -> bool:
    if not token:
        return False
    return hmac.compare_digest(buat_token_lacak(order_id).encode(), token.strip().encode())
