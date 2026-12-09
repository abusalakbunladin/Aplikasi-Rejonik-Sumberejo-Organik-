"""peran akun (pemilik/admin) dan tabel log_aktivitas (P16)

Dua tambahan kecil:
- `users.peran` VARCHAR(10) NOT NULL, bawaan 'admin', dengan CHECK (peran IN ('admin', 'pemilik')).
- tabel `log_aktivitas` (id, waktu, oleh, aksi, objek, ringkasan) beserta dua indeks. Hanya bertambah (dijaga di aplikasi).

PEMILIK AWAL: akun dengan id TERKECIL menjadi pemilik, akun lain tetap admin. Itu akun yang paling lama ada, yaitu akun yang
dibuat saat sistem dipasang. Migrasi mencetak akun yang dipilih ("Peran akun: ..."); `python manage.py atur-peran --daftar`
menampilkannya lagi, dan `python manage.py atur-peran USERNAME pemilik|admin` menggantinya tanpa SQL. Database tanpa akun sama
sekali tidak punya pemilik sampai akun pertama dibuat (`manage.py admin` / `siapkan` menjadikan akun pertama itu pemilik).

IDEMPOTEN: langkah penetapan pemilik tidak mengubah apa pun bila sudah ada pemilik (jadi pemilik yang sudah diganti lewat atur-peran
tidak dikembalikan ke id terkecil bila migrasi dijalankan ulang). Kolom, constraint, tabel, dan indeks diperiksa dulu sebelum
dibuat atau dihapus: DDL MySQL tidak bisa di-rollback, jadi migrasi yang terhenti di tengah dapat dijalankan ulang tanpa galat
"duplicate column" atau "already exists".

PERHATIAN downgrade: menghapus kolom `peran` (semua peran hilang) DAN tabel `log_aktivitas` beserta seluruh isinya. Naik lagi
menetapkan akun dengan id terkecil sebagai pemilik, belum tentu pemilik sebelumnya. `python manage.py siapkan` /
`deploy.sh --migrasi` mencadangkan database lebih dulu.

Revision ID: b6d1f3a8c7e2
Revises: e8b2d4f6a1c3
Create Date: 2026-11-21 18:00:00 (WIB)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b6d1f3a8c7e2"
down_revision: Union[str, Sequence[str], None] = "e8b2d4f6a1c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_NAMA_CHECK = "ck_users_peran"
_INDEKS_LOG = (
    ("ix_log_aktivitas_waktu", ["waktu"]),
    ("ix_log_aktivitas_aksi_waktu", ["aksi", "waktu"]),
)


def _insp():
    # Inspektur BARU tiap dipanggil: hasilnya di-cache per objek, padahal DDL di langkah sebelumnya mengubah isinya.
    return sa.inspect(op.get_bind())


def _kolom_ada(tabel: str, nama: str) -> bool:
    return nama in {c["name"] for c in _insp().get_columns(tabel)}


def _check_ada(tabel: str, nama: str) -> bool:
    return nama in {c["name"] for c in _insp().get_check_constraints(tabel)}


def _indeks_ada(tabel: str, nama: str) -> bool:
    return nama in {i["name"] for i in _insp().get_indexes(tabel)}


def tetapkan_pemilik_awal(koneksi) -> str | None:
    """Jadikan akun ber-id terkecil pemilik, KECUALI sudah ada pemilik (idempoten). Mengembalikan username pemilik (yang baru ditetapkan
    atau yang sudah ada), atau None bila belum ada akun. Dipisah dari upgrade() agar bisa diuji dijalankan dua kali."""
    sudah = koneksi.execute(sa.text("SELECT username FROM users WHERE peran = 'pemilik' ORDER BY id LIMIT 1")).scalar()
    if sudah is not None:
        return sudah
    terkecil = koneksi.execute(sa.text("SELECT id, username FROM users ORDER BY id LIMIT 1")).first()
    if terkecil is None:
        return None
    koneksi.execute(sa.text("UPDATE users SET peran = 'pemilik' WHERE id = :id"), {"id": terkecil[0]})
    return terkecil[1]


def upgrade() -> None:
    if not _kolom_ada("users", "peran"):
        op.add_column("users", sa.Column("peran", sa.String(length=10), nullable=False, server_default="admin"))
    if not _check_ada("users", _NAMA_CHECK):
        op.create_check_constraint(_NAMA_CHECK, "users", "peran IN ('admin', 'pemilik')")

    if not _insp().has_table("log_aktivitas"):
        op.create_table(
            "log_aktivitas",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("waktu", sa.DateTime(), nullable=False),
            sa.Column("oleh", sa.String(length=50), nullable=False),
            sa.Column("aksi", sa.String(length=40), nullable=False),
            sa.Column("objek", sa.String(length=100), nullable=True),
            sa.Column("ringkasan", sa.String(length=500), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
    for nama, kolom in _INDEKS_LOG:
        if not _indeks_ada("log_aktivitas", nama):
            op.create_index(nama, "log_aktivitas", kolom, unique=False)

    pemilik = tetapkan_pemilik_awal(op.get_bind())
    if pemilik is None:
        print("Peran akun: belum ada akun, jadi belum ada pemilik. Akun pertama yang dibuat (manage.py admin / siapkan) menjadi pemilik.")
    else:
        print(f"Peran akun: '{pemilik}' adalah PEMILIK; akun lain berperan admin. Ganti dengan: python manage.py atur-peran USERNAME pemilik")


def downgrade() -> None:
    if _insp().has_table("log_aktivitas"):
        op.drop_table("log_aktivitas")  # indeksnya ikut terhapus
    if _check_ada("users", _NAMA_CHECK):
        op.drop_constraint(_NAMA_CHECK, "users", type_="check")  # MySQL menolak membuang kolom yang dipakai CHECK
    if _kolom_ada("users", "peran"):
        op.drop_column("users", "peran")
