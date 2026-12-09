"""Pengaturan database: hanya MySQL (alamat lain ditolak, tanpa SQLite diam-diam) dan perintah `manage.py cadangkan`."""
import argparse
import importlib.util
import os
import shutil
import stat
import subprocess
import tarfile
from pathlib import Path

import pytest
from sqlalchemy import text

from app import database
from app.database import engine

BACKEND = Path(__file__).resolve().parents[1]

_CWD_AWAL = os.getcwd()
import manage  # noqa: E402  (manage.py menjalankan os.chdir(backend/) saat diimpor)

os.chdir(_CWD_AWAL)

hanya_posix = pytest.mark.skipif(os.name == "nt", reason="memakai mysqldump tiruan berupa skrip shell")

SKRIP_MYSQLDUMP_TIRUAN = """#!/bin/sh
echo "$*" > "__CATATAN__"
echo "${MYSQL_PWD-<kosong>}" >> "__CATATAN__"
for a in "$@"; do case "$a" in --result-file=*) out="${a#--result-file=}";; esac; done
case "__HASIL__" in
  ok) printf -- "-- dump\\nCREATE TABLE x (id int);\\n-- Dump completed on 2026-10-26\\n" > "$out" ;;
  terpotong) printf -- "-- dump\\nCREATE TABLE x (id int);\\n" > "$out" ;;
  gagal) echo "mysqldump: Got error: 1045: Access denied" >&2; exit 2 ;;
esac
"""


def _pasang_mysqldump_tiruan(monkeypatch, folder, hasil):
    """Taruh 'mysqldump' tiruan di PATH. Ia mencatat argumen dan MYSQL_PWD, lalu menulis --result-file sesuai `hasil`."""
    catatan = folder / "catatan.txt"
    skrip = folder / "mysqldump"
    skrip.write_text(SKRIP_MYSQLDUMP_TIRUAN.replace("__CATATAN__", str(catatan)).replace("__HASIL__", hasil), encoding="utf-8")
    skrip.chmod(skrip.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")
    return catatan


def _foto_unggahan(folder):
    """Folder 'uploads' berisi satu foto, seperti hasil unggahan admin."""
    foto = folder / "uploads"
    (foto / "produk").mkdir(parents=True)
    (foto / "produk" / "beras.png").write_bytes(b"png-palsu")
    return foto


# ---- DATABASE_URL wajib, tanpa SQLite bawaan -------------------------------------------------------------------
@pytest.mark.parametrize("nilai", [None, "", "   "])
def test_database_url_kosong_ditolak_dengan_pesan_jelas(monkeypatch, nilai):
    if nilai is None:
        monkeypatch.delenv("DATABASE_URL", raising=False)
    else:
        monkeypatch.setenv("DATABASE_URL", nilai)
    with pytest.raises(RuntimeError, match="DATABASE_URL belum diisi"):
        database.ambil_database_url()


def test_database_url_terisi_dipakai_apa_adanya(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "  mysql+pymysql://u:p@localhost:3306/rejonik  ")
    assert database.ambil_database_url() == "mysql+pymysql://u:p@localhost:3306/rejonik"


# ---- hanya MySQL: alamat lain ditolak ----------------------------------------------------------------------------
@pytest.mark.parametrize(
    "url",
    [
        "mysql+pymysql://u:p@localhost:3306/rejonik",
        "mysql+pymysql://u:p%40ss@127.0.0.1:3308/rejonik?charset=utf8mb4",
        "mariadb+pymysql://u:p@db.contoh.id/rejonik",  # server MariaDB yang kompatibel dengan MySQL
    ],
)
def test_alamat_mysql_lewat_pymysql_diterima(url):
    assert database.pastikan_url_mysql(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "sqlite:///./data/rejonik.db",
        "sqlite:///:memory:",
        "sqlite://",
        "postgresql://u:rahasia-sekali@db.contoh.id/rejonik",
        "postgresql+psycopg2://u:rahasia-sekali@db.contoh.id/rejonik",
        "mysql://u:rahasia-sekali@db.contoh.id/rejonik",  # driver bawaan (mysqlclient) tidak dipasang
        "mysql+mysqlconnector://u:rahasia-sekali@db.contoh.id/rejonik",
        "oracle+oracledb://u:rahasia-sekali@db.contoh.id/rejonik",
    ],
)
def test_alamat_bukan_mysql_pymysql_ditolak_tanpa_membocorkan_sandi(url):
    with pytest.raises(RuntimeError, match="hanya memakai MySQL") as galat:
        database.pastikan_url_mysql(url)
    assert "rahasia-sekali" not in str(galat.value)
    assert "mysql+pymysql://USER:SANDI@HOST:3306/NAMA_DATABASE" in str(galat.value)  # petunjuk bentuk yang benar


@pytest.mark.parametrize("url", ["bukan-url", "mysql+pymysql://u:rahasia-sekali@h:abc/d", "://"])
def test_alamat_rusak_ditolak(url):
    with pytest.raises(RuntimeError, match="bukan alamat database yang valid") as galat:
        database.pastikan_url_mysql(url)
    assert "rahasia-sekali" not in str(galat.value)


def test_alamat_tanpa_nama_database_ditolak():
    with pytest.raises(RuntimeError, match="nama database"):
        database.pastikan_url_mysql("mysql+pymysql://u:p@localhost:3306/")


def test_mesin_aplikasi_memakai_mysql_dan_terhubung():
    assert engine.dialect.name in ("mysql", "mariadb") and engine.dialect.driver == "pymysql"
    with engine.connect() as k:
        assert k.execute(text("SELECT 1")).scalar_one() == 1
        # SELECT ... FOR UPDATE (kunci baris saat stok berubah) hanya bermakna di mesin InnoDB MySQL
        assert k.execute(text("SELECT @@default_storage_engine")).scalar_one() == "InnoDB"


def _muat_jalankan():
    spec = importlib.util.spec_from_file_location("jalankan_uji", BACKEND.parent / "jalankan.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


@pytest.mark.parametrize("nilai", ["mysql+pymysql://u:p@localhost:3306/rejonik", "MySQL+PyMySQL://u:p@localhost/rejonik", "'mysql+pymysql://u:p@h/d'"])
def test_jalankan_py_menerima_alamat_mysql_dari_env_file(monkeypatch, tmp_path, nilai):
    jalankan = _muat_jalankan()
    (tmp_path / ".env").write_text(f"SECRET_KEY=x\n# DATABASE_URL=sqlite:///dikomentari.db\nDATABASE_URL={nilai}\n", encoding="utf-8")
    monkeypatch.setattr(jalankan, "BACKEND", tmp_path)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert jalankan.periksa_database_env() is None


@pytest.mark.parametrize(
    "nilai,pesan",
    [
        ("sqlite:///./data/rejonik.db", "bukan alamat MySQL"),
        ("postgresql://u:rahasia-sekali@h/d", "bukan alamat MySQL"),
        ("mysql://u:rahasia-sekali@h/d", "bukan alamat MySQL"),
        ("", "masih kosong"),
    ],
)
def test_jalankan_py_berhenti_dini_bila_alamat_bukan_mysql_atau_kosong(monkeypatch, tmp_path, capsys, nilai, pesan):
    jalankan = _muat_jalankan()
    (tmp_path / ".env").write_text(f"SECRET_KEY=x\nDATABASE_URL={nilai}\n", encoding="utf-8")
    monkeypatch.setattr(jalankan, "BACKEND", tmp_path)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(SystemExit) as keluar:
        jalankan.periksa_database_env()
    assert keluar.value.code == 1
    galat = capsys.readouterr().err
    assert pesan in galat and "rahasia-sekali" not in galat


def test_jalankan_py_memeriksa_juga_alamat_dari_variabel_lingkungan(monkeypatch, tmp_path):
    jalankan = _muat_jalankan()
    monkeypatch.setattr(jalankan, "BACKEND", tmp_path)  # tanpa .env sama sekali
    monkeypatch.setenv("DATABASE_URL", "sqlite:///x.db")
    with pytest.raises(SystemExit):
        jalankan.periksa_database_env()
    monkeypatch.setenv("DATABASE_URL", "mysql+pymysql://u:p@h:3306/d")
    assert jalankan.periksa_database_env() is None


# ---- memecah DATABASE_URL untuk mysqldump ----------------------------------------------------------------------
def test_url_mysql_dipecah_dan_sandi_di_url_decode():
    info = manage._bagian_url_mysql("mysql+pymysql://rejonik:p%40ss%23w0rd@localhost:3308/rejonik?charset=utf8mb4")
    # "localhost" dipetakan ke 127.0.0.1 agar klien mysql memakai TCP (dan port 3308) seperti aplikasi
    assert info == {"host": "127.0.0.1", "port": 3308, "user": "rejonik", "sandi": "p@ss#w0rd", "nama_db": "rejonik"}


def test_url_mysql_tanpa_user_port_dan_sandi_memakai_bawaan():
    info = manage._bagian_url_mysql("mariadb+pymysql://db.contoh.id/rejonik")
    assert info == {"host": "db.contoh.id", "port": 3306, "user": "root", "sandi": "", "nama_db": "rejonik"}


@pytest.mark.parametrize("url", ["sqlite:///./data/uji.db", "postgresql://u:p@h/d", "bukan-url", "mysql+pymysql://u:p@h:abc/d"])
def test_url_bukan_mysql_atau_rusak_ditolak(url):
    assert manage._bagian_url_mysql(url) is None


# ---- manage.py cadangkan -----------------------------------------------------------------------------------------
@hanya_posix
def test_cadangkan_menjalankan_mysqldump_dan_menyimpan_berkas(monkeypatch, tmp_path):
    catatan = _pasang_mysqldump_tiruan(monkeypatch, tmp_path, "ok")
    monkeypatch.setenv("DATABASE_URL", "mysql+pymysql://rejonik:p%40ss@localhost:3308/rejonik")
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "tanpa-foto"))
    tujuan = tmp_path / "hasil"

    assert manage.perintah_cadangkan(argparse.Namespace(ke=str(tujuan))) == 0

    berkas = list(tujuan.glob("rejonik-*.sql"))
    assert len(berkas) == 1 and "Dump completed" in berkas[0].read_text()
    assert list(tujuan.glob("*.uploads.tar.gz")) == []  # tidak ada foto -> tidak ada arsip foto
    argumen, sandi = catatan.read_text().splitlines()
    for bagian in ("--protocol=TCP", "-h 127.0.0.1", "-P 3308", "-u rejonik", "--single-transaction"):
        assert bagian in argumen
    assert sandi == "p@ss"  # sandi dikirim lewat MYSQL_PWD
    assert "p@ss" not in argumen and "p%40ss" not in argumen  # dan tidak ada di argumen (terlihat di daftar proses)


@hanya_posix
def test_cadangkan_ikut_mengarsipkan_foto_unggahan(monkeypatch, tmp_path):
    _pasang_mysqldump_tiruan(monkeypatch, tmp_path, "ok")
    monkeypatch.setenv("UPLOAD_DIR", str(_foto_unggahan(tmp_path)))
    monkeypatch.setenv("DATABASE_URL", "mysql+pymysql://rejonik:x@127.0.0.1:3306/rejonik")
    tujuan = tmp_path / "hasil"

    assert manage.perintah_cadangkan(argparse.Namespace(ke=str(tujuan))) == 0

    arsip = list(tujuan.glob("rejonik-*.uploads.tar.gz"))
    assert len(arsip) == 1
    with tarfile.open(arsip[0]) as tar:
        assert "uploads/produk/beras.png" in tar.getnames()


@hanya_posix
def test_cadangkan_tetap_berhasil_walau_arsip_foto_gagal(monkeypatch, tmp_path):
    _pasang_mysqldump_tiruan(monkeypatch, tmp_path, "ok")
    monkeypatch.setenv("UPLOAD_DIR", str(_foto_unggahan(tmp_path)))
    monkeypatch.setenv("DATABASE_URL", "mysql+pymysql://rejonik:x@127.0.0.1:3306/rejonik")

    def disk_penuh(*args, **kwargs):
        raise OSError("disk penuh")

    monkeypatch.setattr(tarfile, "open", disk_penuh)
    tujuan = tmp_path / "hasil"

    assert manage.perintah_cadangkan(argparse.Namespace(ke=str(tujuan))) == 0  # berkas .sql sudah utuh
    assert len(list(tujuan.glob("rejonik-*.sql"))) == 1
    assert list(tujuan.glob("*.uploads.tar.gz")) == []


@hanya_posix
@pytest.mark.parametrize("hasil", ["gagal", "terpotong"])
def test_cadangkan_gagal_atau_terpotong_tidak_meninggalkan_berkas(monkeypatch, tmp_path, hasil):
    _pasang_mysqldump_tiruan(monkeypatch, tmp_path, hasil)
    monkeypatch.setenv("UPLOAD_DIR", str(_foto_unggahan(tmp_path)))
    monkeypatch.setenv("DATABASE_URL", "mysql+pymysql://rejonik:x@127.0.0.1:3306/rejonik")
    tujuan = tmp_path / "hasil"

    assert manage.perintah_cadangkan(argparse.Namespace(ke=str(tujuan))) == 1
    assert list(tujuan.glob("*.sql")) == []
    assert list(tujuan.glob("*.uploads.tar.gz")) == []  # dump gagal -> foto pun tidak diarsipkan


@pytest.mark.parametrize("url", ["", "sqlite:///./data/uji.db"])
def test_cadangkan_ditolak_bila_database_bukan_mysql(monkeypatch, tmp_path, url):
    monkeypatch.setenv("DATABASE_URL", url)
    assert manage.perintah_cadangkan(argparse.Namespace(ke=str(tmp_path))) == 1
    assert list(tmp_path.glob("*.sql")) == []


# ---- cadangan dan pemulihan dengan mysqldump / mysql ASLI (bukan tiruan) ---------------------------------------
@pytest.mark.skipif(not (shutil.which("mysqldump") and shutil.which("mysql")), reason="klien MySQL (mysqldump & mysql) belum terpasang")
def test_cadangan_mysqldump_asli_bisa_dipulihkan_utuh_ke_database_lain(monkeypatch, tmp_path, klien, admin, varian, db_sementara):
    from tests.test_gabungan import badan_order

    with engine.begin() as k:  # berat besar yang dulu terpotong FLOAT: 12345,67 kg
        k.execute(text("UPDATE produk_varian SET berat = 12345.67 WHERE id = :i"), {"i": varian["id"]})
    assert klien.post("/order", json=badan_order(varian["id"], 2)).status_code == 200  # ada baris di tabel berelasi juga

    monkeypatch.setenv("DATABASE_URL", os.environ["DATABASE_URL"])
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "tanpa-foto"))
    tujuan = tmp_path / "hasil"
    assert manage.perintah_cadangkan(argparse.Namespace(ke=str(tujuan))) == 0
    berkas = next(tujuan.glob("*.sql"))
    isi = berkas.read_text(encoding="utf-8")
    assert "CREATE TABLE `produk_varian`" in isi and "`berat` double" in isi and "Dump completed" in isi

    sambungan = manage._bagian_url_mysql(db_sementara.url)
    with open(berkas, "rb") as f:
        r = subprocess.run(
            ["mysql", "--protocol=TCP", "-h", sambungan["host"], "-P", str(sambungan["port"]), "-u", sambungan["user"], "--default-character-set=utf8mb4", sambungan["nama_db"]],
            stdin=f, env={**os.environ, "MYSQL_PWD": sambungan["sandi"]}, capture_output=True, text=True,
        )
    assert r.returncode == 0, r.stderr

    with db_sementara.engine.connect() as k:
        assert k.execute(text("SELECT berat, stok FROM produk_varian")).one() == (12345.67, 48)
        assert k.execute(text("SELECT COUNT(*) FROM orders")).scalar_one() == 1
        assert k.execute(text("SELECT COUNT(*) FROM order_items")).scalar_one() == 1
        # alembic_version ikut tercadangkan, jadi database pulihan dianggap sudah di versi terbaru (head skrip migrasi saat ini,
        # tanpa memaku nomor revisi supaya migrasi baru tidak mematahkan tes ini)
        from alembic.script import ScriptDirectory

        from app import bootstrap

        kepala = ScriptDirectory.from_config(bootstrap._konfigurasi_alembic()).get_current_head()
        assert k.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == kepala
