"""Tambahkan penyimpanan dokumen untuk konten situs (sertifikat).

Revision ID: 1a7c9e2b4d60
Revises: f7c2a9d4e6b1
Create Date: 2026-11-26
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "1a7c9e2b4d60"
down_revision: Union[str, Sequence[str], None] = "f7c2a9d4e6b1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "dokumen",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nama_file", sa.String(length=100), nullable=False),
        sa.Column("nama_asli", sa.String(length=255), nullable=False),
        sa.Column("mime", sa.String(length=50), nullable=False),
        sa.Column("ukuran_byte", sa.Integer(), nullable=False),
        sa.Column("tanggal", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nama_file"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("ix_dokumen_id", "dokumen", ["id"], unique=False)
    op.add_column("konten_situs", sa.Column("dokumen_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_konten_situs_dokumen_id_dokumen",
        "konten_situs", "dokumen", ["dokumen_id"], ["id"],
    )


def downgrade() -> None:
    op.drop_constraint("fk_konten_situs_dokumen_id_dokumen", "konten_situs", type_="foreignkey")
    op.drop_column("konten_situs", "dokumen_id")
    op.drop_index("ix_dokumen_id", table_name="dokumen")
    op.drop_table("dokumen")
