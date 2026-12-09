"""Audit anonimisasi data pembeli (P17).

Revision ID: 6a3f9c1d7b20
Revises: 5d8e1c7a3b90
Create Date: 2026-11-26
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "6a3f9c1d7b20"
down_revision: Union[str, Sequence[str], None] = "5d8e1c7a3b90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TRIGGER = (
    ("penghapusan_data_tolak_ubah", "UPDATE"),
    ("penghapusan_data_tolak_hapus", "DELETE"),
)


def _trigger_ada(nama: str) -> bool:
    return bool(op.get_bind().execute(
        sa.text("SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE() AND TRIGGER_NAME = :n"),
        {"n": nama},
    ).scalar())


def _buat_trigger(nama: str, aksi: str) -> None:
    # DDL MySQL dapat bertahan bila langkah selanjutnya gagal; pengecekan membuat upgrade dapat dilanjutkan.
    if _trigger_ada(nama):
        return
    op.execute(
        f"CREATE TRIGGER `{nama}` BEFORE {aksi} ON `penghapusan_data` "
        "FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Audit anonimisasi hanya bertambah'"
    )


def upgrade() -> None:
    op.create_table(
        "penghapusan_data",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("waktu", sa.DateTime(), nullable=False),
        sa.Column("oleh", sa.String(length=50), nullable=False),
        sa.Column("alasan", sa.String(length=40), nullable=False),
        sa.Column("nomor_order_yang_terdampak", sa.Text(), nullable=False),
        # Hanya ID pesan, tanpa nomor telepon atau isi pesan; diperlukan untuk replay setelah pemulihan.
        sa.Column("pesan_kontak_yang_terdampak", sa.Text(), nullable=False),
    )
    op.create_index("ix_penghapusan_data_waktu", "penghapusan_data", ["waktu"])
    for nama, aksi in _TRIGGER:
        _buat_trigger(nama, aksi)


def downgrade() -> None:
    # Trigger adalah objek skema tersendiri; lepaskan eksplisit sebelum tabel dibuang.
    for nama, _aksi in reversed(_TRIGGER):
        op.execute(f"DROP TRIGGER IF EXISTS `{nama}`")
    op.drop_index("ix_penghapusan_data_waktu", table_name="penghapusan_data")
    op.drop_table("penghapusan_data")
