"""Bukti beku rekap bulanan dan trigger append-only (P15).

Revision ID: 5d8e1c7a3b90
Revises: 4c9d2e7a1f60
Create Date: 2026-11-26
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "5d8e1c7a3b90"
down_revision: Union[str, Sequence[str], None] = "4c9d2e7a1f60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TRIGGER_UPDATE = "rekap_bulanan_tolak_ubah"
TRIGGER_DELETE = "rekap_bulanan_tolak_hapus"


def _ada_trigger(nama: str) -> bool:
    return bool(op.get_bind().execute(
        sa.text("SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE() AND TRIGGER_NAME = :n"),
        {"n": nama},
    ).scalar())


def upgrade() -> None:
    if not sa.inspect(op.get_bind()).has_table("rekap_bulanan"):
        op.create_table(
            "rekap_bulanan",
            sa.Column("bulan", sa.String(length=7), nullable=False),
            sa.Column("penjualan", sa.Integer(), nullable=False),
            sa.Column("pembatalan", sa.Integer(), nullable=False),
            sa.Column("bersih", sa.Integer(), nullable=False),
            sa.Column("ongkir", sa.Integer(), nullable=False),
            sa.Column("total_diterima", sa.Integer(), nullable=False),
            sa.Column("pesanan_terjual", sa.Integer(), nullable=False),
            sa.Column("pesanan_dibatalkan", sa.Integer(), nullable=False),
            sa.Column("pcs_bersih", sa.Integer(), nullable=False),
            sa.Column("jumlah_baris_buku", sa.Integer(), nullable=False),
            sa.Column("id_buku_terakhir", sa.Integer(), nullable=True),
            sa.Column("checksum", sa.String(length=64), nullable=False),
            sa.Column("ditutup_oleh", sa.String(length=50), nullable=False),
            sa.Column("ditutup_pada", sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint("bulan"),
            mysql_charset="utf8mb4",
            mysql_engine="InnoDB",
        )
    if not _ada_trigger(TRIGGER_UPDATE):
        op.execute(
            f"CREATE TRIGGER `{TRIGGER_UPDATE}` BEFORE UPDATE ON `rekap_bulanan` "
            "FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Rekap bulanan hanya bertambah'"
        )
    if not _ada_trigger(TRIGGER_DELETE):
        op.execute(
            f"CREATE TRIGGER `{TRIGGER_DELETE}` BEFORE DELETE ON `rekap_bulanan` "
            "FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Rekap bulanan hanya bertambah'"
        )


def downgrade() -> None:
    # Trigger merupakan objek MySQL mandiri; lepaskan eksplisit sebelum tabel dihapus.
    op.execute(f"DROP TRIGGER IF EXISTS `{TRIGGER_DELETE}`")
    op.execute(f"DROP TRIGGER IF EXISTS `{TRIGGER_UPDATE}`")
    if sa.inspect(op.get_bind()).has_table("rekap_bulanan"):
        op.drop_table("rekap_bulanan")
