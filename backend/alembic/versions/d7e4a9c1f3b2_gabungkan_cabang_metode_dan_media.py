"""gabungkan cabang metode order dengan cabang media/konten situs

Dua jalur pengembangan membuat migrasi dari induk yang sama (088f402eae9a):
  - c3a1e5d7b9f2 : tambah kolom orders.metode (kirim/ambil)
  - 93c23db01dd4 : tabel media, konten_situs, serta deskripsi/gambar produk
Tanpa revisi ini ada dua "head" dan `alembic upgrade head` gagal. Revisi ini tidak mengubah skema; ia hanya
menyatukan keduanya, jadi database yang berhenti di salah satu jalur akan menyusul ke jalur yang satunya.

Revision ID: d7e4a9c1f3b2
Revises: 93c23db01dd4, c3a1e5d7b9f2
Create Date: 2026-10-03 09:11:59.696835 (WIB)

"""
from typing import Sequence, Union


revision: str = "d7e4a9c1f3b2"
down_revision: Union[str, Sequence[str], None] = ("93c23db01dd4", "c3a1e5d7b9f2")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Revisi penggabung: tidak ada perubahan skema."""


def downgrade() -> None:
    """Revisi penggabung: tidak ada perubahan skema."""
