"""satukan cabang migrasi pembaruan P2, P3, P10, dan P16 (rilis gabungan 1.2.0)

Migrasi ini hanya menyatukan empat kepala Alembic yang semuanya bercabang dari
`e8b2d4f6a1c3`. Tidak ada tabel, kolom, indeks, atau data yang diubah di sini;
seluruh perubahan skema tetap dijalankan oleh migrasi fitur masing-masing.

Sebelum rilis gabungan ini, database baru dapat memiliki empat head:
- `b7c4e9a2d513`: riwayat harga dan status pesanan (P2)
- `ee9cbb01878e`: snapshot stok harian (P3)
- `d4f1b8a6c902`: batas stok per varian (P10)
- `b6d1f3a8c7e2`: peran pemilik/admin dan log aktivitas (P16)

Revision ID: f7c2a9d4e6b1
Revises: b7c4e9a2d513, ee9cbb01878e, d4f1b8a6c902, b6d1f3a8c7e2
Create Date: 2026-11-24
"""
from typing import Sequence, Union

from alembic import op  # noqa: F401  (dipertahankan sebagai pola berkas Alembic)


revision: str = "f7c2a9d4e6b1"
down_revision: Union[str, Sequence[str], None] = (
    "b7c4e9a2d513",
    "ee9cbb01878e",
    "d4f1b8a6c902",
    "b6d1f3a8c7e2",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Tidak ada DDL; seluruh migrasi induk sudah menjalankan perubahan fiturnya."""
    pass


def downgrade() -> None:
    """Tidak ada DDL yang perlu dibatalkan oleh revision merge ini."""
    pass
