"""kolom berat (kg) dari FLOAT presisi tunggal menjadi DOUBLE

Di MySQL, sa.Float menjadi FLOAT (presisi tunggal, ~7 digit): 12345,67 kg terbaca 12345,7 dan hitungan SQL
(SUM(jumlah_pcs * berat)) berbeda dari hitungan Python. DOUBLE menyimpan presisi ganda (~15 digit).

Data lama yang sudah terlanjur tersimpan sebagai FLOAT (mis. 2,2 tersimpan 2,20000004768...) dirapikan setelah
kolom diubah, sehingga nilai 0,1 / 2,2 / 12345,67 pulih rapi. Yang dirapikan HANYA derau presisi tunggal: nilai
dibulatkan ke 3 desimal (lalu 4, 5, 6) hanya bila selisihnya masih di dalam ketelitian FLOAT. Digit asli yang memang
ada (mis. 0,1234 kg) tidak pernah dibulatkan paksa. Mengubah FLOAT menjadi DOUBLE sendiri tidak menghilangkan apa pun.
Catatan: DDL MySQL tidak bisa di-rollback. `python manage.py siapkan/jalankan` mencadangkan database dulu.

Revision ID: 7a3c9e1b5d28
Revises: e5b1c7a92d40
Create Date: 2026-11-09 09:00:00 (WIB)

"""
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


# Kesalahan relatif terbesar FLOAT presisi tunggal adalah 2^-24 (sekitar 6e-8); dipakai dua kali lipatnya.
TOLERANSI_FLOAT = 1.2e-7


def upgrade() -> None:
    for tabel, kolom in KOLOM:
        op.alter_column(tabel, kolom, existing_type=sa.Float(), type_=sa.Double(), existing_nullable=False)
    # Ubah tipe dulu, baru rapikan: membulatkan saat masih FLOAT akan kembali terpotong ke presisi tunggal.
    # Pembulatan hanya dilakukan bila selisihnya masih dalam ketelitian FLOAT (derau), jadi tidak ada digit asli yang hilang.
    for tabel, kolom in KOLOM:
        batas = f"ABS({kolom}) * {TOLERANSI_FLOAT} + 1e-9"
        cabang = " ".join(f"WHEN ABS({kolom} - ROUND({kolom}, {d})) <= {batas} THEN ROUND({kolom}, {d})" for d in (3, 4, 5, 6))
        op.execute(sa.text(f"UPDATE {tabel} SET {kolom} = CASE {cabang} ELSE {kolom} END"))


def downgrade() -> None:
    for tabel, kolom in KOLOM:
        op.alter_column(tabel, kolom, existing_type=sa.Double(), type_=sa.Float(), existing_nullable=False)
