"""batas stok per varian dan batas stok bawaan (P10, tab Stok)

Hanya MENAMBAH:
- produk_varian.batas_stok          : INT, boleh NULL. Batas "stok menipis" (pcs) khusus varian itu; NULL = pakai batas bawaan.
                                      Baris lama diisi NULL (tidak ada nilai yang ditebak: semua varian memakai batas bawaan).
- pengaturan, kunci batas_stok_bawaan : batas bawaan global, nilai awal '5' (sama dengan angka 5 yang dulu hanya ada di state React).
                                      Tabel `pengaturan` sudah ada (migrasi e5b1c7a92d40); baris ini hanya DITAMBAHKAN bila belum ada,
                                      jadi migrasi yang dijalankan ulang tidak menimpa nilai yang sudah diubah.

Aman diulang: penambahan kolom diperiksa dulu (DDL MySQL tidak bisa di-rollback, jadi migrasi yang terhenti di tengah dapat
dijalankan ulang tanpa galat "duplicate column"), dan baris pengaturan hanya dimasukkan bila belum ada.

PERHATIAN downgrade: menghapus kolom batas_stok beserta isinya (batas per varian yang sudah diatur admin hilang) dan baris
pengaturan batas_stok_bawaan. `python manage.py siapkan` / `deploy.sh --migrasi` mencadangkan database lebih dulu.

Revision ID: d4f1b8a6c902
Revises: e8b2d4f6a1c3
Create Date: 2026-11-23 10:00:00 (WIB)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d4f1b8a6c902"
down_revision: Union[str, Sequence[str], None] = "e8b2d4f6a1c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Disalin di sini (bukan di-import dari aplikasi) supaya migrasi tetap berarti sama walau kode aplikasi berubah.
_KUNCI_BATAS_BAWAAN = "batas_stok_bawaan"
_NILAI_AWAL = "5"


def _kolom_ada(tabel: str, nama: str) -> bool:
    return nama in {c["name"] for c in sa.inspect(op.get_bind()).get_columns(tabel)}


def tambah_batas_bawaan(koneksi) -> None:
    """Masukkan baris pengaturan batas_stok_bawaan bila belum ada. Idempoten; nilai yang sudah ada tidak pernah ditimpa."""
    ada = koneksi.execute(sa.text("SELECT 1 FROM pengaturan WHERE kunci = :k"), {"k": _KUNCI_BATAS_BAWAAN}).first()
    if ada is None:
        koneksi.execute(
            sa.text("INSERT INTO pengaturan (kunci, nilai) VALUES (:k, :n)"),
            {"k": _KUNCI_BATAS_BAWAAN, "n": _NILAI_AWAL},
        )


def upgrade() -> None:
    if not _kolom_ada("produk_varian", "batas_stok"):
        op.add_column("produk_varian", sa.Column("batas_stok", sa.Integer(), nullable=True))
    tambah_batas_bawaan(op.get_bind())


def downgrade() -> None:
    op.get_bind().execute(sa.text("DELETE FROM pengaturan WHERE kunci = :k"), {"k": _KUNCI_BATAS_BAWAAN})
    if _kolom_ada("produk_varian", "batas_stok"):
        op.drop_column("produk_varian", "batas_stok")
