from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e5b1c7a92d40"
down_revision: Union[str, Sequence[str], None] = "d7e4a9c1f3b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("konten_situs", sa.Column("gambar2_id", sa.Integer(), nullable=True))
    op.add_column("konten_situs", sa.Column("data", sa.JSON(), nullable=True))
    op.create_foreign_key("fk_konten_situs_gambar2_id_media", "konten_situs", "media", ["gambar2_id"], ["id"])

    op.create_table(
        "pesan_kontak",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nama", sa.String(length=100), nullable=False),
        sa.Column("kontak", sa.String(length=100), nullable=False),
        sa.Column("subjek", sa.String(length=150), nullable=True),
        sa.Column("pesan", sa.Text(), nullable=False),
        sa.Column("tanggal", sa.DateTime(), nullable=True),
        sa.Column("sudah_dibaca", sa.Boolean(), server_default="0", nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_pesan_kontak_id"), "pesan_kontak", ["id"], unique=False)

    op.create_table(
        "pengaturan",
        sa.Column("kunci", sa.String(length=50), nullable=False),
        sa.Column("nilai", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("kunci"),
    )


def downgrade() -> None:
    op.drop_table("pengaturan")
    op.drop_index(op.f("ix_pesan_kontak_id"), table_name="pesan_kontak")
    op.drop_table("pesan_kontak")
    op.drop_constraint("fk_konten_situs_gambar2_id_media", "konten_situs", type_="foreignkey")
    op.drop_column("konten_situs", "data")
    op.drop_column("konten_situs", "gambar2_id")
