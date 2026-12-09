import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import sessionmaker, declarative_base

# Tes menyetel REJONIK_TANPA_DOTENV=1 supaya backend/.env sungguhan (berisi kunci rahasia) tidak ikut terbaca.
if not os.getenv("REJONIK_TANPA_DOTENV"):
    load_dotenv()

PESAN_DATABASE_URL_KOSONG = (
    "DATABASE_URL belum diisi. Aplikasi ini memakai MySQL 8.0 dan sengaja TIDAK punya database bawaan, "
    "supaya tidak pernah diam-diam memakai database kosong yang salah.\n"
    "Isi di backend/.env, mis.:  DATABASE_URL=mysql+pymysql://USER:SANDI@localhost:3306/rejonik\n"
    "(buat database 'rejonik' dulu; contoh lengkap ada di backend/.env.example)"
)

BENTUK_URL_MYSQL = "mysql+pymysql://USER:SANDI@HOST:3306/NAMA_DATABASE"


def ambil_database_url() -> str:
    """Alamat database dari DATABASE_URL. Tanpa nilai bawaan: kosong = galat yang jelas, bukan database lain diam-diam."""
    url = (os.getenv("DATABASE_URL") or "").strip()
    if not url:
        raise RuntimeError(PESAN_DATABASE_URL_KOSONG)
    return url


def pastikan_url_mysql(url: str) -> str:
    """Tolak alamat yang bukan MySQL lewat PyMySQL (mis. sqlite:///..., postgresql://..., atau mysql:// tanpa driver).

    Aplikasi, migrasi Alembic, dan tes hanya mendukung MySQL 8.0 (server MariaDB yang kompatibel juga bisa dipakai,
    dengan alamat yang sama). Pesan galat tidak pernah memuat sandi dari alamat itu.
    """
    try:
        u = make_url(url)
    except (ArgumentError, ValueError):  # ValueError: port bukan angka
        raise RuntimeError(f"DATABASE_URL bukan alamat database yang valid. Bentuknya:  {BENTUK_URL_MYSQL}") from None
    if u.get_backend_name() not in ("mysql", "mariadb") or u.get_driver_name() != "pymysql":
        raise RuntimeError(
            f"DATABASE_URL memakai '{u.drivername}', padahal aplikasi ini hanya memakai MySQL 8.0 lewat PyMySQL "
            "(SQLite dan basis data lain tidak didukung).\n"
            f"Ubah di backend/.env menjadi:  DATABASE_URL={BENTUK_URL_MYSQL}"
        )
    if not u.database:
        raise RuntimeError(f"DATABASE_URL belum menyebut nama database. Bentuknya:  {BENTUK_URL_MYSQL}")
    return url


# MySQL 8.0 wajib (mis. mysql+pymysql://user:sandi@localhost:3306/rejonik); migrasi Alembic dan seluruh tes otomatis
# juga berjalan di MySQL. Tidak ada SQLite di mana pun.
DATABASE_URL = pastikan_url_mysql(ambil_database_url())

# pool_pre_ping: koneksi MySQL yang menganggur lama sering diputus server; tanpa ini request pertama setelahnya error.
engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=1800)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()
