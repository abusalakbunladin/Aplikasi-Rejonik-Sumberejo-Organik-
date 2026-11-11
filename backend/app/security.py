import os
from dotenv import load_dotenv
from datetime import datetime, timedelta, UTC
import jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.models import User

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
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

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
