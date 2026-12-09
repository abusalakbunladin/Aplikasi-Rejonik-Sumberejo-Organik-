"""Satukan migrasi konfirmasi pembayaran dan presisi berat.

Sebelumnya ada dua jalur migrasi setelah d7e4a9c1f3b2:
- b4a7c2d9e610 menambahkan orders.status_pembayaran.
- 7a3c9e1b5d28 mengubah kolom berat menjadi DOUBLE.

Keduanya wajib diterapkan. Tanpa revisi penggabung ini, Alembic melihat dua head
sehingga `alembic upgrade head` tidak dapat memilih satu target tunggal.
Revisi ini hanya menyatukan riwayat; perubahan skema tetap dilakukan oleh kedua
migrasi induknya.

Revision ID: c2f7a9e4b681
Revises: 7a3c9e1b5d28, b4a7c2d9e610
"""
from typing import Sequence, Union


revision: str = "c2f7a9e4b681"
down_revision: Union[str, Sequence[str], None] = ("7a3c9e1b5d28", "b4a7c2d9e610")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Revisi penggabung; tidak ada perubahan skema tambahan."""


def downgrade() -> None:
    """Membatalkan revisi penggabung tanpa mengubah skema kedua cabang."""
