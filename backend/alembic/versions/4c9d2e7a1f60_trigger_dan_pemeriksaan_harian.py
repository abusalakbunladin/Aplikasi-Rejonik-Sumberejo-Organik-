"""Trigger pelindung buku dan hasil pemeriksaan konsistensi harian (P14).

Revision ID: 4c9d2e7a1f60
Revises: 2b8e6c1d4a90
Create Date: 2026-11-26

Prasyarat: migrasi P1 `e8b2d4f6a1c3` (pengayaan kolom buku lama) sudah diterapkan pada lingkungan ini. Revisi ini berada
setelah P1 pada rantai Alembic; trigger baru dipasang setelah seluruh pengayaan P1 selesai.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "4c9d2e7a1f60"
down_revision: Union[str, Sequence[str], None] = "2b8e6c1d4a90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TRIGGER = (
    ("penjualan_tolak_ubah", "penjualan", "UPDATE"),
    ("penjualan_tolak_hapus", "penjualan", "DELETE"),
    ("penjualan_item_tolak_ubah", "penjualan_item", "UPDATE"),
    ("penjualan_item_tolak_hapus", "penjualan_item", "DELETE"),
)


def _trigger_ada(nama: str) -> bool:
    return bool(op.get_bind().execute(
        sa.text("SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE() AND TRIGGER_NAME = :n"),
        {"n": nama},
    ).scalar())


def _buat_trigger(nama: str, tabel: str, aksi: str) -> None:
    # DDL MySQL dapat bertahan meski migrasi gagal di langkah selanjutnya; periksa agar upgrade bisa dilanjutkan.
    if _trigger_ada(nama):
        return
    # Aksi/nama berasal dari konstanta di atas, bukan dari input pengguna.
    op.execute(
        f"CREATE TRIGGER `{nama}` BEFORE {aksi} ON `{tabel}` "
        "FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Buku penjualan hanya bertambah'"
    )


def upgrade() -> None:
    insp = sa.inspect(op.get_bind())
    if not insp.has_table("hasil_pemeriksaan"):
        op.create_table(
            "hasil_pemeriksaan",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("waktu", sa.DateTime(), nullable=False),
            sa.Column("tanggal_wib", sa.Date(), nullable=False),
            sa.Column("nama_cek", sa.String(length=60), nullable=False),
            sa.Column("status", sa.String(length=16), nullable=False),
            sa.Column("detail", sa.Text(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("tanggal_wib", "nama_cek", name="uq_hasil_pemeriksaan_tanggal_nama"),
            mysql_charset="utf8mb4",
            mysql_engine="InnoDB",
        )
    if "ix_hasil_pemeriksaan_tanggal_wib" not in {i["name"] for i in sa.inspect(op.get_bind()).get_indexes("hasil_pemeriksaan")}:
        op.create_index("ix_hasil_pemeriksaan_tanggal_wib", "hasil_pemeriksaan", ["tanggal_wib"], unique=False)

    # P1 (e8b2d4f6a1c3) dan isi ulang buku sudah berada pada ancestor migrasi ini. Jangan menambah pengayaan setelah trigger.
    for nama, tabel, aksi in _TRIGGER:
        _buat_trigger(nama, tabel, aksi)


def downgrade() -> None:
    # Trigger adalah objek skema tersendiri; drop_table tidak menghapusnya secara eksplisit.
    for nama, _tabel, _aksi in reversed(_TRIGGER):
        op.execute(f"DROP TRIGGER IF EXISTS `{nama}`")
    if sa.inspect(op.get_bind()).has_table("hasil_pemeriksaan"):
        if "ix_hasil_pemeriksaan_tanggal_wib" in {i["name"] for i in sa.inspect(op.get_bind()).get_indexes("hasil_pemeriksaan")}:
            op.drop_index("ix_hasil_pemeriksaan_tanggal_wib", table_name="hasil_pemeriksaan")
        op.drop_table("hasil_pemeriksaan")
