from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "7a3c9e1b5d28"
down_revision: Union[str, Sequence[str], None] = "e5b1c7a92d40"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

KOLOM = (
    ("produk_varian", "berat"),
    ("penerimaan_bahan_baku", "berat_kg"),
    ("penggilingan", "berat_masuk_kg"),
    ("penggilingan", "berat_hasil_kg"),
)


def upgrade() -> None:
    for tabel, kolom in KOLOM:
        op.alter_column(tabel, kolom, existing_type=sa.Float(), type_=sa.Double(), existing_nullable=False)
    for tabel, kolom in KOLOM:
        op.execute(sa.text(f"UPDATE {tabel} SET {kolom} = ROUND({kolom}, 3)"))


def downgrade() -> None:
    for tabel, kolom in KOLOM:
        op.alter_column(tabel, kolom, existing_type=sa.Double(), type_=sa.Float(), existing_nullable=False)
