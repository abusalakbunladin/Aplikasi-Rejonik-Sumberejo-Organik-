import os
import subprocess
import sys
from pathlib import Path

import pytest
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app import bootstrap
from app.database import Base

BACKEND = Path(__file__).resolve().parents[1]
HEAD_LAMA = "e5b1c7a92d40"
KOLOM_BERAT = [
    ("produk_varian", "berat"),
    ("penerimaan_bahan_baku", "berat_kg"),
    ("penggilingan", "berat_masuk_kg"),
    ("penggilingan", "berat_hasil_kg"),
]


def head_sekarang() -> str:
    return ScriptDirectory.from_config(bootstrap._konfigurasi_alembic()).get_current_head()


def _env(url: str, **tambahan) -> dict:
    e = {k: v for k, v in os.environ.items() if k not in ("DATABASE_URL", "TEST_DATABASE_URL")}
    e.update(DATABASE_URL=url, REJONIK_TANPA_DOTENV="1", **tambahan)
    return e


def alembic(db, *argumen) -> str:
    r = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", *argumen],
        cwd=BACKEND, env=_env(db.url), capture_output=True, text=True, timeout=240,
    )
    assert r.returncode == 0, f"alembic {' '.join(argumen)} gagal:\n{r.stdout}\n{r.stderr}"
    return r.stdout + r.stderr


def tipe_kolom(db) -> dict:
    with db.engine.connect() as k:
        baris = k.execute(text("SELECT table_name, column_name, data_type FROM information_schema.columns WHERE table_schema = DATABASE()")).all()
    return {(t, c): d for t, c, d in baris}


def versi_tercatat(db) -> str:
    with db.engine.connect() as k:
        return k.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


def test_instalasi_bersih_sampai_head_dengan_kolom_double_dan_innodb(db_sementara):
    alembic(db_sementara, "upgrade", "head")
    assert versi_tercatat(db_sementara) == head_sekarang()
    tipe = tipe_kolom(db_sementara)
    for kunci in KOLOM_BERAT:
        assert tipe[kunci] == "double", f"{kunci} bertipe {tipe[kunci]}, harus double"
    with db_sementara.engine.connect() as k:
        ada = {r[0] for r in k.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema = DATABASE()")).all()}
        mesin = {r[0]: r[1] for r in k.execute(text("SELECT table_name, engine FROM information_schema.tables WHERE table_schema = DATABASE()")).all()}
    assert {t.name for t in Base.metadata.sorted_tables} <= ada
    assert all(m == "InnoDB" for m in mesin.values()), mesin


def test_alembic_check_tanpa_selisih_dengan_model(db_sementara):
    alembic(db_sementara, "upgrade", "head")
    assert "No new upgrade operations detected" in alembic(db_sementara, "check")


def test_peningkatan_dari_versi_lama_memulihkan_nilai_berat(db_sementara):
    alembic(db_sementara, "upgrade", HEAD_LAMA)
    assert versi_tercatat(db_sementara) == HEAD_LAMA
    assert all(tipe_kolom(db_sementara)[k] == "float" for k in KOLOM_BERAT)
    with db_sementara.engine.begin() as k:
        for sql in (
            "INSERT INTO kategori(nama) VALUES ('Beras')",
            "INSERT INTO produk(nama, kategori_id) VALUES ('Original', 1)",
            "INSERT INTO produk_varian(produk_id, berat, harga, stok) VALUES (1, 0.1, 5000, 10), (1, 2.2, 50000, 10), (1, 12345.67, 99000, 1)",
            "INSERT INTO pemasok(nama, kontak) VALUES ('Tani', '08123')",
            "INSERT INTO penerimaan_bahan_baku(pemasok_id, produk_id, berat_kg, status_mutu) VALUES (1, 1, 12345.67, 'lolos')",
            "INSERT INTO penggilingan(penerimaan_id, berat_masuk_kg, berat_hasil_kg) VALUES (1, 1.4, 1.12)",
        ):
            k.execute(text(sql))
        assert k.execute(text("SELECT berat FROM produk_varian WHERE id = 3")).scalar_one() == 12345.7

    alembic(db_sementara, "upgrade", "head")

    with db_sementara.engine.connect() as k:
        assert [r[0] for r in k.execute(text("SELECT berat FROM produk_varian ORDER BY id")).all()] == [0.1, 2.2, 12345.67]
        assert k.execute(text("SELECT berat_kg FROM penerimaan_bahan_baku")).scalar_one() == 12345.67
        assert tuple(k.execute(text("SELECT berat_masuk_kg, berat_hasil_kg FROM penggilingan")).one()) == (1.4, 1.12)
        assert k.execute(text("SELECT 500 * berat FROM produk_varian WHERE id = 2")).scalar_one() == 500 * 2.2


def test_turun_satu_langkah_lalu_naik_lagi(db_sementara):
    alembic(db_sementara, "upgrade", "head")
    alembic(db_sementara, "downgrade", "-1")
    assert versi_tercatat(db_sementara) == HEAD_LAMA
    assert all(tipe_kolom(db_sementara)[k] == "float" for k in KOLOM_BERAT)
    alembic(db_sementara, "upgrade", "head")
    assert versi_tercatat(db_sementara) == head_sekarang()
    assert all(tipe_kolom(db_sementara)[k] == "double" for k in KOLOM_BERAT)
    assert "No new upgrade operations detected" in alembic(db_sementara, "check")


def jalankan_manage(url: str, tmp_path, *perintah, **env_tambahan):
    env = _env(
        url,
        SECRET_KEY="kunci-uji-" + "x" * 40,
        APP_ENV="development",
        UPLOAD_DIR=str(tmp_path / "uploads"),
        RATE_LIMIT_AKTIF="false",
        CAPTCHA_AKTIF="false",
        **env_tambahan,
    )
    return subprocess.run([sys.executable, "manage.py", *perintah], cwd=BACKEND, env=env, capture_output=True, text=True, timeout=240)


def test_manage_siapkan_membangun_database_mysql_kosong(db_sementara, tmp_path):
    r = jalankan_manage(db_sementara.url, tmp_path, "siapkan", ADMIN_USERNAME="pemilik", ADMIN_PASSWORD="Sandi-Awal-1")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "migrasi selesai" in r.stdout and "Akun admin 'pemilik': dibuat" in r.stdout
    assert "Sandi-Awal-1" not in r.stdout + r.stderr
    with db_sementara.engine.connect() as k:
        assert k.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == head_sekarang()
        assert k.execute(text("SELECT COUNT(*) FROM users WHERE username = 'pemilik'")).scalar_one() == 1
        assert k.execute(text("SELECT COUNT(*) FROM konten_situs")).scalar_one() > 0
        assert k.execute(text("SELECT COUNT(*) FROM produk")).scalar_one() > 0

    r2 = jalankan_manage(db_sementara.url, tmp_path, "siapkan", ADMIN_USERNAME="pemilik", ADMIN_PASSWORD="lain")
    assert r2.returncode == 0, r2.stdout + r2.stderr
    assert "sudah ada" in r2.stdout
    with db_sementara.engine.connect() as k:
        assert k.execute(text("SELECT COUNT(*) FROM users")).scalar_one() == 1

    c = jalankan_manage(db_sementara.url, tmp_path, "cek", ADMIN_USERNAME="pemilik", ADMIN_PASSWORD="Sandi-Awal-1")
    assert "Database terhubung" in c.stdout and "Struktur tabel sudah terbaru" in c.stdout, c.stdout + c.stderr
    assert make_url(db_sementara.url).password not in c.stdout + c.stderr


@pytest.mark.parametrize("perintah", [("siapkan",), ("cek",), ("cadangkan",)])
@pytest.mark.parametrize("bentuk", ["sqlite", "postgres", "mysql_tanpa_driver"])
def test_manage_menolak_alamat_database_bukan_mysql(tmp_path, perintah, bentuk):
    url = {
        "sqlite": f"sqlite:///{tmp_path / 'berkas.db'}",
        "postgres": "postgresql://pengguna:rahasia-sekali@db.example/rejonik",
        "mysql_tanpa_driver": "mysql://pengguna:rahasia-sekali@db.example/rejonik",
    }[bentuk]
    r = jalankan_manage(url, tmp_path, *perintah)
    keluaran = r.stdout + r.stderr
    assert r.returncode == 1, keluaran
    assert "MySQL" in keluaran
    assert "Traceback" not in keluaran
    assert "rahasia-sekali" not in keluaran
    assert not (tmp_path / "berkas.db").exists()


def test_alembic_menolak_alamat_bukan_mysql_tanpa_membuat_berkas(tmp_path):
    berkas = tmp_path / "berkas.db"
    r = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"],
        cwd=BACKEND, env=_env(f"sqlite:///{berkas}"), capture_output=True, text=True, timeout=120,
    )
    assert r.returncode != 0
    assert "MySQL" in r.stderr
    assert not berkas.exists()
