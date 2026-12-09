"""Migrasi Alembic dan perintah manage.py diuji di MySQL sungguhan, masing-masing di database sementara
(fixture db_sementara) supaya database uji bersama tidak terganggu. Tidak ada SQLite di sini."""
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
HEAD_LAMA = "e5b1c7a92d40"  # versi lama sebelum migrasi pembayaran dan presisi berat
HEAD_BERSAMA = "d7e4a9c1f3b2"  # induk bersama bagi dua jalur migrasi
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


# ---------- instalasi bersih ----------
def test_instalasi_bersih_sampai_head_dengan_kolom_double_dan_innodb(db_sementara):
    alembic(db_sementara, "upgrade", "head")
    assert versi_tercatat(db_sementara) == head_sekarang()
    tipe = tipe_kolom(db_sementara)
    for kunci in KOLOM_BERAT:
        assert tipe[kunci] == "double", f"{kunci} bertipe {tipe[kunci]}, harus double"
    assert tipe[("orders", "status_pembayaran")] == "varchar"
    assert tipe[("captcha_terpakai", "nonce")] == "varchar"
    assert tipe[("captcha_terpakai", "kedaluwarsa")] == "datetime"
    with db_sementara.engine.connect() as k:
        ada = {r[0] for r in k.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema = DATABASE()")).all()}
        mesin = {r[0]: r[1] for r in k.execute(text("SELECT table_name, engine FROM information_schema.tables WHERE table_schema = DATABASE()")).all()}
    assert {t.name for t in Base.metadata.sorted_tables} <= ada
    # InnoDB: kunci baris (SELECT ... FOR UPDATE), transaksi, dan kunci asing hanya bekerja di InnoDB
    assert all(m == "InnoDB" for m in mesin.values()), mesin


def test_alembic_check_tanpa_selisih_dengan_model(db_sementara):
    alembic(db_sementara, "upgrade", "head")
    assert "No new upgrade operations detected" in alembic(db_sementara, "check")


def test_upgrade_dari_head_rilis_128_membuat_tabel_nonce(db_sementara):
    alembic(db_sementara, "upgrade", "6a3f9c1d7b20")
    with db_sementara.engine.connect() as k:
        ada_sebelum = k.execute(text("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE() AND table_name = 'captcha_terpakai'")).scalar_one()
    assert ada_sebelum == 0
    alembic(db_sementara, "upgrade", "head")
    with db_sementara.engine.connect() as k:
        ada_sesudah = k.execute(text("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE() AND table_name = 'captcha_terpakai'")).scalar_one()
    assert ada_sesudah == 1


# ---------- peningkatan dari data lama ----------
def test_peningkatan_dari_versi_lama_memulihkan_nilai_berat(db_sementara):
    alembic(db_sementara, "upgrade", HEAD_LAMA)
    assert versi_tercatat(db_sementara) == HEAD_LAMA
    assert all(tipe_kolom(db_sementara)[k] == "float" for k in KOLOM_BERAT)
    assert ("orders", "status_pembayaran") not in tipe_kolom(db_sementara)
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
        # bug asli di MySQL: FLOAT presisi tunggal membulatkan 12345,67 menjadi 12345,7
        assert k.execute(text("SELECT berat FROM produk_varian WHERE id = 3")).scalar_one() == 12345.7

    alembic(db_sementara, "upgrade", "head")

    with db_sementara.engine.connect() as k:
        assert [r[0] for r in k.execute(text("SELECT berat FROM produk_varian ORDER BY id")).all()] == [0.1, 2.2, 12345.67]
        assert k.execute(text("SELECT berat_kg FROM penerimaan_bahan_baku")).scalar_one() == 12345.67
        assert tuple(k.execute(text("SELECT berat_masuk_kg, berat_hasil_kg FROM penggilingan")).one()) == (1.4, 1.12)
        assert k.execute(text("SELECT COUNT(*) FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = 'orders' AND column_name = 'status_pembayaran'")).scalar_one() == 1
        # hitungan di SQL kini sama dengan Python (dulu 500 x 2,2 kg di FLOAT = 1099,99997)
        assert k.execute(text("SELECT 500 * berat FROM produk_varian WHERE id = 2")).scalar_one() == 500 * 2.2


def test_turun_ke_induk_bersama_lalu_naik_lagi(db_sementara):
    # Setelah dua head disatukan, downgrade ke induk bersama membatalkan kedua cabang
    # (kolom pembayaran dilepas dan kolom berat kembali ke FLOAT).
    alembic(db_sementara, "upgrade", "head")
    alembic(db_sementara, "downgrade", HEAD_BERSAMA)
    assert versi_tercatat(db_sementara) == HEAD_BERSAMA
    tipe_lama = tipe_kolom(db_sementara)
    assert all(tipe_lama[k] == "float" for k in KOLOM_BERAT)
    assert ("orders", "status_pembayaran") not in tipe_lama
    alembic(db_sementara, "upgrade", "head")
    assert versi_tercatat(db_sementara) == head_sekarang()
    tipe_baru = tipe_kolom(db_sementara)
    assert all(tipe_baru[k] == "double" for k in KOLOM_BERAT)
    assert tipe_baru[("orders", "status_pembayaran")] == "varchar"
    assert "No new upgrade operations detected" in alembic(db_sementara, "check")


def test_database_yang_sudah_di_head_double_mendapat_kolom_pembayaran(db_sementara):
    # Reproduksi langsung skema lama yang memunculkan 1054 Unknown column status_pembayaran.
    alembic(db_sementara, "upgrade", "7a3c9e1b5d28")
    assert ("orders", "status_pembayaran") not in tipe_kolom(db_sementara)
    alembic(db_sementara, "upgrade", "head")
    tipe = tipe_kolom(db_sementara)
    assert tipe[("orders", "status_pembayaran")] == "varchar"
    assert versi_tercatat(db_sementara) == head_sekarang()


# ---------- manage.py ----------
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

    # diulang: aman, tidak menggandakan apa pun
    r2 = jalankan_manage(db_sementara.url, tmp_path, "siapkan", ADMIN_USERNAME="pemilik", ADMIN_PASSWORD="lain")
    assert r2.returncode == 0, r2.stdout + r2.stderr
    assert "sudah ada" in r2.stdout
    with db_sementara.engine.connect() as k:
        assert k.execute(text("SELECT COUNT(*) FROM users")).scalar_one() == 1

    # cek: terhubung ke MySQL, struktur terbaru, sandi database tidak tercetak
    c = jalankan_manage(db_sementara.url, tmp_path, "cek", ADMIN_USERNAME="pemilik", ADMIN_PASSWORD="Sandi-Awal-1")
    assert "Database terhubung" in c.stdout and "Struktur tabel sudah terbaru" in c.stdout, c.stdout + c.stderr
    assert make_url(db_sementara.url).password not in c.stdout + c.stderr  # sandi database tidak ikut tercetak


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
    assert "rahasia-sekali" not in keluaran  # sandi di alamat database tidak boleh bocor ke pesan galat
    assert not (tmp_path / "berkas.db").exists()  # tidak ada berkas SQLite yang diam-diam dibuat


def test_alembic_menolak_alamat_bukan_mysql_tanpa_membuat_berkas(tmp_path):
    berkas = tmp_path / "berkas.db"
    r = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"],
        cwd=BACKEND, env=_env(f"sqlite:///{berkas}"), capture_output=True, text=True, timeout=120,
    )
    assert r.returncode != 0
    assert "MySQL" in r.stderr
    assert not berkas.exists()


def test_migrasi_dokumen_sertifikat_naik_turun_naik(db_sementara):
    revisi_sebelum = "f7c2a9d4e6b1"
    revisi_dokumen = "1a7c9e2b4d60"
    revisi_head = "2b8e6c1d4a90"

    alembic(db_sementara, "upgrade", revisi_sebelum)
    assert versi_tercatat(db_sementara) == revisi_sebelum
    assert ("dokumen", "nama_file") not in tipe_kolom(db_sementara)
    assert ("konten_situs", "dokumen_id") not in tipe_kolom(db_sementara)

    alembic(db_sementara, "upgrade", revisi_dokumen)
    assert versi_tercatat(db_sementara) == revisi_dokumen
    kolom = tipe_kolom(db_sementara)
    assert kolom[("dokumen", "nama_file")] == "varchar"
    assert kolom[("konten_situs", "dokumen_id")] == "int"

    alembic(db_sementara, "upgrade", "head")
    assert versi_tercatat(db_sementara) == revisi_head
    assert kolom_ada(db_sementara, "mutasi_stok", "stok_sesudah")

    # Satu revisi di atas parent P9: downgrade -1 melepas mutasi_stok tetapi mempertahankan dokumen sertifikat.
    alembic(db_sementara, "downgrade", "-1")
    assert versi_tercatat(db_sementara) == revisi_dokumen
    kolom = tipe_kolom(db_sementara)
    assert not any(t == "mutasi_stok" for t, _ in kolom)
    assert kolom[("dokumen", "nama_file")] == "varchar"
    assert kolom[("konten_situs", "dokumen_id")] == "int"

    # Naik kembali membangun struktur dokumen + mutasi stok yang sama.
    alembic(db_sementara, "upgrade", "head")
    assert versi_tercatat(db_sementara) == revisi_head
    kolom = tipe_kolom(db_sementara)
    assert kolom[("dokumen", "nama_file")] == "varchar"
    assert kolom[("konten_situs", "dokumen_id")] == "int"
    assert kolom[("mutasi_stok", "stok_sesudah")] == "int"


def kolom_ada(db, tabel: str, kolom: str) -> bool:
    return (tabel, kolom) in tipe_kolom(db)


def test_migrasi_mutasi_stok_saldo_awal_naik_turun_naik(db_sementara):
    revisi_parent = "1a7c9e2b4d60"
    alembic(db_sementara, "upgrade", revisi_parent)
    assert versi_tercatat(db_sementara) == revisi_parent
    assert not any(t == "mutasi_stok" for t, _ in tipe_kolom(db_sementara))

    with db_sementara.engine.begin() as k:
        k.execute(text("INSERT INTO kategori(nama) VALUES ('Beras')"))
        k.execute(text("INSERT INTO produk(nama, kategori_id) VALUES ('Original', 1)"))
        k.execute(text("INSERT INTO produk_varian(produk_id, berat, harga, stok) VALUES (1, 1.0, 35000, 17), (1, 5.0, 160000, 0)"))

    alembic(db_sementara, "upgrade", "2b8e6c1d4a90")
    assert versi_tercatat(db_sementara) == "2b8e6c1d4a90"
    with db_sementara.engine.connect() as k:
        saldo = k.execute(text("SELECT produk_varian_id, jenis, jumlah, stok_sesudah FROM mutasi_stok ORDER BY produk_varian_id")).all()
        fk = k.execute(text("SELECT COUNT(*) FROM information_schema.key_column_usage WHERE table_schema = DATABASE() AND table_name = 'mutasi_stok' AND referenced_table_name IS NOT NULL")).scalar_one()
    assert [(r[0], r[1], r[2], r[3]) for r in saldo] == [(1, "saldo_awal", 17, 17), (2, "saldo_awal", 0, 0)]
    assert fk == 0, "Buku mutasi stok sengaja tidak memiliki foreign key ke varian/rujukan."

    alembic(db_sementara, "downgrade", "-1")
    assert versi_tercatat(db_sementara) == revisi_parent
    assert not any(t == "mutasi_stok" for t, _ in tipe_kolom(db_sementara))

    alembic(db_sementara, "upgrade", "2b8e6c1d4a90")
    assert versi_tercatat(db_sementara) == "2b8e6c1d4a90"
    with db_sementara.engine.connect() as k:
        saldo_ulang = k.execute(text("SELECT produk_varian_id, jumlah, stok_sesudah FROM mutasi_stok ORDER BY produk_varian_id")).all()
    assert [tuple(r) for r in saldo_ulang] == [(1, 17, 17), (2, 0, 0)]


def test_migrasi_p14_trigger_buku_dan_hasil_pemeriksaan_naik_turun_naik(db_sementara):
    """Migrasi P14 harus memasang empat trigger, dan downgrade melepasnya eksplisit sebelum turun ke P13."""
    revisi_p13 = "2b8e6c1d4a90"
    alembic(db_sementara, "upgrade", revisi_p13)
    with db_sementara.engine.connect() as k:
        assert k.execute(text(
            "SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE()"
        )).scalar_one() == 0
        assert k.execute(text(
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE() AND table_name = 'hasil_pemeriksaan'"
        )).scalar_one() == 0

    alembic(db_sementara, "upgrade", "4c9d2e7a1f60")
    assert versi_tercatat(db_sementara) == "4c9d2e7a1f60"
    with db_sementara.engine.connect() as k:
        nama = {r[0] for r in k.execute(text(
            "SELECT TRIGGER_NAME FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE()"
        )).all()}
        kolom = {r[0] for r in k.execute(text(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = 'hasil_pemeriksaan'"
        )).all()}
    assert nama == {
        "penjualan_tolak_ubah", "penjualan_tolak_hapus",
        "penjualan_item_tolak_ubah", "penjualan_item_tolak_hapus",
    }
    assert {"id", "waktu", "tanggal_wib", "nama_cek", "status", "detail"} <= kolom

    alembic(db_sementara, "downgrade", "-1")
    assert versi_tercatat(db_sementara) == revisi_p13
    with db_sementara.engine.connect() as k:
        assert k.execute(text(
            "SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE()"
        )).scalar_one() == 0
        assert k.execute(text(
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE() AND table_name = 'hasil_pemeriksaan'"
        )).scalar_one() == 0

    alembic(db_sementara, "upgrade", "4c9d2e7a1f60")
    assert versi_tercatat(db_sementara) == "4c9d2e7a1f60"
    with db_sementara.engine.connect() as k:
        assert k.execute(text(
            "SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE()"
        )).scalar_one() == 4


def test_migrasi_p15_rekap_bulanan_naik_turun_naik_dan_trigger_append_only(db_sementara):
    """P15 membuat bukti rekap permanen dan downgrade melepas kedua trigger sebelum drop tabel."""
    alembic(db_sementara, "upgrade", "4c9d2e7a1f60")
    alembic(db_sementara, "upgrade", "5d8e1c7a3b90")
    assert versi_tercatat(db_sementara) == "5d8e1c7a3b90"
    with db_sementara.engine.begin() as k:
        kolom = {r[0] for r in k.execute(text(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = 'rekap_bulanan'"
        )).all()}
        assert {
            "bulan", "penjualan", "pembatalan", "bersih", "ongkir", "total_diterima",
            "pesanan_terjual", "pesanan_dibatalkan", "pcs_bersih", "jumlah_baris_buku",
            "id_buku_terakhir", "checksum", "ditutup_oleh", "ditutup_pada",
        } <= kolom
        nama = {r[0] for r in k.execute(text(
            "SELECT TRIGGER_NAME FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE()"
        )).all()}
        assert {"rekap_bulanan_tolak_ubah", "rekap_bulanan_tolak_hapus"} <= nama
        k.execute(text(
            "INSERT INTO rekap_bulanan (bulan, penjualan, pembatalan, bersih, ongkir, total_diterima, "
            "pesanan_terjual, pesanan_dibatalkan, pcs_bersih, jumlah_baris_buku, id_buku_terakhir, checksum, ditutup_oleh, ditutup_pada) "
            "VALUES ('2026-10', 100, 0, 100, 0, 100, 1, 0, 1, 1, 10, REPEAT('a', 64), 'pemilik', '2026-11-01 00:10:00')"
        ))
    for sql in (
        "UPDATE rekap_bulanan SET bersih = 99 WHERE bulan = '2026-10'",
        "DELETE FROM rekap_bulanan WHERE bulan = '2026-10'",
    ):
        with db_sementara.engine.connect() as k:
            from sqlalchemy.exc import DBAPIError
            import pytest
            with pytest.raises(DBAPIError, match="Rekap bulanan hanya bertambah"):
                k.execute(text(sql))

    alembic(db_sementara, "downgrade", "-1")
    assert versi_tercatat(db_sementara) == "4c9d2e7a1f60"
    with db_sementara.engine.connect() as k:
        assert k.execute(text(
            "SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE() "
            "AND TRIGGER_NAME LIKE 'rekap_bulanan_%'"
        )).scalar_one() == 0
        assert k.execute(text(
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE() AND table_name = 'rekap_bulanan'"
        )).scalar_one() == 0
    alembic(db_sementara, "upgrade", "5d8e1c7a3b90")
    assert versi_tercatat(db_sementara) == "5d8e1c7a3b90"


def test_migrasi_p17_audit_anonimisasi_naik_turun_naik(db_sementara):
    """P17 menyimpan ID order/kontak tanpa PII dan downgrade hanya menghapus tabel audit P17."""
    alembic(db_sementara, "upgrade", "5d8e1c7a3b90")
    alembic(db_sementara, "upgrade", "head")
    assert versi_tercatat(db_sementara) == head_sekarang()
    with db_sementara.engine.connect() as k:
        kolom = {r[0] for r in k.execute(text(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = 'penghapusan_data'"
        )).all()}
    assert {"id", "waktu", "oleh", "alasan", "nomor_order_yang_terdampak", "pesan_kontak_yang_terdampak"} <= kolom
    with db_sementara.engine.connect() as k:
        trigger = k.execute(text(
            "SELECT TRIGGER_NAME FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE() "
            "AND TRIGGER_NAME LIKE 'penghapusan_data_%' ORDER BY TRIGGER_NAME"
        )).scalars().all()
    assert trigger == ["penghapusan_data_tolak_hapus", "penghapusan_data_tolak_ubah"]
    alembic(db_sementara, "downgrade", "5d8e1c7a3b90")
    assert versi_tercatat(db_sementara) == "5d8e1c7a3b90"
    with db_sementara.engine.connect() as k:
        assert k.execute(text(
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE() AND table_name = 'penghapusan_data'"
        )).scalar_one() == 0
        assert k.execute(text(
            "SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE() "
            "AND TRIGGER_NAME LIKE 'penghapusan_data_%'"
        )).scalar_one() == 0
    alembic(db_sementara, "upgrade", "head")
    assert versi_tercatat(db_sementara) == head_sekarang()
