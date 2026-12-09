"""Peran akun panel admin: pemilik atau admin (P16). Dipakai `manage.py` (atur-peran, admin, siapkan) dan tes.

Penegakan di request ada di `app.deps.butuh_pemilik`; berkas ini hanya mengelola peran itu sendiri. Aturan pokoknya: sistem tidak
boleh sampai tanpa pemilik. Penjaga utamanya event ORM di `app.models` (`_jaga_pemilik_diubah` dan `_jaga_pemilik_dihapus`), jadi
berlaku untuk lewat mana pun peran diubah lewat ORM; pembaruan SQL mentah tidak terjaga (dan `manage.py cek` melaporkan bila
sampai tidak ada pemilik).
"""
from sqlalchemy.orm import Session

from app import log_aktivitas
from app.models import PERAN_ADMIN, PERAN_PEMILIK, PERAN_SAH, PemilikTerakhirError, User  # noqa: F401  (PemilikTerakhirError: diekspor)

OLEH_MANAGE = "manage.py"


class AkunTidakAda(LookupError):
    pass


def daftar_pemilik(db: Session) -> list[str]:
    """Username semua pemilik, urut id."""
    return [u for (u,) in db.query(User.username).filter(User.peran == PERAN_PEMILIK).order_by(User.id).all()]


def peran_akun_baru(db: Session) -> str:
    """Peran untuk akun yang baru dibuat: "pemilik" bila sistem belum punya pemilik (instalasi baru atau migrasi pada database
    tanpa akun), selain itu "admin" (hak paling sedikit)."""
    ada = db.query(User.id).filter(User.peran == PERAN_PEMILIK).first() is not None
    return PERAN_ADMIN if ada else PERAN_PEMILIK


def daftar_akun(db: Session) -> list[tuple[int, str, str]]:
    """(id, username, peran) semua akun, urut id."""
    return [tuple(r) for r in db.query(User.id, User.username, User.peran).order_by(User.id).all()]


def atur_peran(db: Session, username: str, peran: str, oleh: str = OLEH_MANAGE) -> str:
    """Setel peran satu akun. Mengembalikan "diubah" atau "tidak berubah" (sudah berperan itu). Perubahan dicatat di log aktivitas
    dalam transaksi yang sama. Melempar `AkunTidakAda`, `ValueError` (peran tidak sah), atau `PemilikTerakhirError` (menurunkan
    pemilik terakhir); pada galat apa pun tidak ada yang berubah."""
    if peran not in PERAN_SAH:
        raise ValueError(f"Peran harus salah satu dari: {', '.join(PERAN_SAH)}.")
    user = db.query(User).filter(User.username == username).with_for_update().first()
    if user is None:
        db.rollback()
        raise AkunTidakAda(f"Akun '{username}' tidak ada.")
    if user.peran == peran:
        db.rollback()
        return "tidak berubah"
    lama = user.peran
    user.peran = peran
    log_aktivitas.catat(
        db, oleh, log_aktivitas.AKSI_ATUR_PERAN, f"akun:{user.username}", f"Peran akun '{user.username}' diubah dari {lama} menjadi {peran}.",
    )
    try:
        db.commit()  # penjaga pemilik terakhir berjalan saat flush ini
    except Exception:  # termasuk PemilikTerakhirError: sesi harus di-rollback, lognya ikut batal
        db.rollback()
        raise
    return "diubah"
