"""Langkah persiapan yang dipakai `python manage.py` dan tes: database MySQL, akun admin."""
import logging
import os
from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.database import Base, engine
from app import models  # noqa: F401  (mendaftarkan semua tabel ke Base.metadata)
from app import peran as modul_peran
from app.models import User
from app.security import get_password_hash

logger = logging.getLogger(__name__)

FOLDER_BACKEND = Path(__file__).resolve().parents[1]


def _konfigurasi_alembic():
    from alembic.config import Config

    cfg = Config(str(FOLDER_BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(FOLDER_BACKEND / "alembic"))
    return cfg


def kolom_yang_kurang() -> list[str]:
    """Kolom yang ada di model tetapi belum ada di database (tanda database lama yang belum dimigrasi)."""
    insp = inspect(engine)
    kurang = []
    for tabel in Base.metadata.sorted_tables:
        if not insp.has_table(tabel.name):
            kurang.append(f"{tabel.name} (tabel)")
            continue
        ada = {c["name"] for c in insp.get_columns(tabel.name)}
        kurang += [f"{tabel.name}.{k.name}" for k in tabel.columns if k.name not in ada]
    return kurang


def siapkan_database() -> str:
    """Buat/perbarui struktur tabel di MySQL dengan migrasi Alembic (`alembic upgrade head`).

    Mengembalikan keterangan apa yang dikerjakan. Database kosong dibangun dari migrasi pertama sampai terbaru;
    database lama dinaikkan dari versi yang tercatat di tabel alembic_version.
    """
    from alembic import command

    command.upgrade(_konfigurasi_alembic(), "head")
    return f"{engine.dialect.name}: migrasi selesai (alembic upgrade head)"


def berkas_env_nyasar(folder: list[Path]) -> list[Path]:
    """Berkas yang tampak seperti .env tetapi salah nama (\"env\" tanpa titik, \"a.env\", \"backend.env\", \".env.bak\").

    Backend hanya membaca backend/.env, jadi berkas begini tidak berguna, dan karena namanya lolos dari .gitignore
    lama ia gampang ikut ter-commit beserta kunci dan sandi di dalamnya. Contoh yang aman (*.env.example) diabaikan.
    """
    hasil = []
    for f in folder:
        if not f.is_dir():
            continue
        for p in f.iterdir():
            n = p.name.lower()
            if not p.is_file() or n == ".env" or n.endswith(".env.example"):
                continue
            if n == "env" or n.endswith(".env") or n.startswith(".env."):
                hasil.append(p)
    return sorted(hasil)


def pastikan_admin(db: Session, username: str, password: str, perbarui_sandi: bool = False) -> str:
    """Buat akun admin bila belum ada. Mengembalikan 'dibuat', 'sudah ada', atau 'sandi diperbarui'.

    Peran akun BARU: "pemilik" bila sistem belum punya pemilik (akun pertama), selain itu "admin" (P16). Peran akun yang sudah ada
    tidak pernah diubah di sini (pakai `manage.py atur-peran`)."""
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        db.add(User(username=username, hashed_password=get_password_hash(password), peran=modul_peran.peran_akun_baru(db)))
        db.commit()
        return "dibuat"
    if perbarui_sandi:
        user.hashed_password = get_password_hash(password)
        db.commit()
        return "sandi diperbarui"
    return "sudah ada"


def admin_dari_env() -> tuple[str, str] | None:
    u, p = (os.getenv("ADMIN_USERNAME") or "").strip(), os.getenv("ADMIN_PASSWORD") or ""
    return (u, p) if u and p else None
