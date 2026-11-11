import logging
import os
from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.database import Base, engine
from app import models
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
    from alembic import command

    command.upgrade(_konfigurasi_alembic(), "head")
    return f"{engine.dialect.name}: migrasi selesai (alembic upgrade head)"


def pastikan_admin(db: Session, username: str, password: str, perbarui_sandi: bool = False) -> str:
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        db.add(User(username=username, hashed_password=get_password_hash(password)))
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
