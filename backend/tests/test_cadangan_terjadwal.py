"""P4 (tahap 2d): cadangan terjadwal. Rotasi, checksum, enkripsi gpg, salinan luar, izin berkas, uji pemulihan, dan berkas timer.

Semua tes berjalan di folder sementara dengan `mysqldump` TIRUAN (skrip shell) kecuali yang diberi tanda MySQL (memakai mysqldump
dan mysql ASLI, dilewati otomatis bila klien MySQL belum terpasang). Waktu dibekukan lewat `monkeypatch.setattr(waktu,
"sekarang_utc", ...)`, sama dengan helper `bekukan` dari tahap 1; dibuat lokal supaya berkas ini tidak mengimpor SQLAlchemy di
tingkat modul. Tes yang butuh isi buku penjualan mengimpor helper tahap 1 (`pesanan_terverifikasi`, `buku`) di dalam fungsinya.

Catatan kalender: cadangan harian jatuh pada 20.00 UTC = 03.00 WIB HARI BERIKUTNYA. Rotasi menghitung hari/minggu/bulan menurut
kalender WIB (seperti seluruh laporan), jadi stempel 20.00 UTC tanggal D termasuk hari WIB D+1.
"""
import argparse
import os
import re
import shutil
import stat
import subprocess
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import cadangan, waktu

BACKEND = Path(__file__).resolve().parents[1]
RAIZ = BACKEND.parent
DEPLOY = RAIZ / "deploy"

_CWD_AWAL = os.getcwd()
import manage  # noqa: E402  (manage.py menjalankan os.chdir(backend/) saat diimpor)

os.chdir(_CWD_AWAL)

hanya_posix = pytest.mark.skipif(os.name == "nt", reason="memakai skrip shell tiruan / izin POSIX")
butuh_gpg = pytest.mark.skipif(cadangan.cari_gpg() is None, reason="gpg belum terpasang")
butuh_klien_mysql = pytest.mark.skipif(not (shutil.which("mysqldump") and shutil.which("mysql")), reason="klien MySQL (mysqldump & mysql) belum terpasang")


# ---------------------------------------------------------------- bantu
def _bekukan(monkeypatch, tahun, bulan, hari, jam=0, menit=0, detik=0):
    """Sama dengan `bekukan` di test_buku_penjualan: bekukan `waktu.sekarang_utc()` pada waktu UTC naif tertentu."""
    monkeypatch.setattr(waktu, "sekarang_utc", lambda: datetime(tahun, bulan, hari, jam, menit, detik))


def _buat_set(folder: Path, w: datetime, *, db="rejonik", sidecar=True, gpg=False, foto=False, isi=None) -> Path:
    """Satu cadangan palsu di `folder` dengan stempel `w`. Mengembalikan berkas .sql-nya."""
    dasar = cadangan.nama_dasar(db, w)
    berkas = [folder / f"{dasar}.sql"]
    if foto:
        berkas.append(folder / f"{dasar}.uploads.tar.gz")
    if gpg:
        berkas += [folder / f"{b.name}.gpg" for b in berkas]
    for b in berkas:
        b.write_bytes((isi or f"isi {b.name}").encode())
        if sidecar:
            cadangan.tulis_sha256(b)
    return berkas[0]


def _nama_di(folder: Path) -> set[str]:
    return {p.name for p in folder.iterdir()}


def _stempel_sql(folder: Path) -> list[datetime]:
    return [s.waktu for s in cadangan.daftar_set(folder, "rejonik")]


SKRIP_MYSQLDUMP = """#!/bin/sh
for a in "$@"; do case "$a" in --result-file=*) out="${a#--result-file=}";; esac; done
if [ -f "__GAGAL__" ]; then echo "mysqldump: Got error: 1045: Access denied" >&2; exit 2; fi
printf -- "-- dump\\nCREATE TABLE x (id int);\\n-- Dump completed on 2026-11-21\\n" > "$out"
if [ -f "__LONGGAR__" ]; then chmod 644 "$out"; fi
"""

SKRIP_PEREKAM = """#!/bin/sh
: > "__CATATAN__"
daftar=""
sebelumnya=""
for a in "$@"; do
  printf '%s\\n' "$a" >> "__CATATAN__"
  if [ "$sebelumnya" = "--files-from" ]; then daftar="$a"; fi
  sebelumnya="$a"
done
if [ -n "$daftar" ]; then printf 'ISI-DAFTAR:\\n' >> "__CATATAN__"; cat "$daftar" >> "__CATATAN__"; fi
exit __KODE__
"""


@pytest.fixture()
def env_cadangan(monkeypatch, tmp_path):
    """Lingkungan bersih untuk perintah cadangan: tanpa kunci/tujuan, tanpa foto, database palsu yang tak bisa dihubungi."""
    for nama in ("CADANGAN_KUNCI_PUBLIK", "CADANGAN_TUJUAN_LUAR", "CADANGAN_DIR", "GPG_PATH", "MYSQL_PATH", "MYSQLDUMP_PATH", "RSYNC_PATH", "RCLONE_PATH", "UJI_PULIH_DATABASE_URL"):
        monkeypatch.delenv(nama, raising=False)
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "tanpa-foto"))
    monkeypatch.setenv("DATABASE_URL", "mysql+pymysql://rejonik:rahasia-sekali@127.0.0.1:3399/rejonik")  # port tak dipakai: hitungan baris gagal cepat
    return tmp_path


@pytest.fixture()
def mysqldump_tiruan(monkeypatch, env_cadangan):
    """`mysqldump` tiruan di PATH. Membuat berkas bernama `gagal` di folder tiruan membuatnya gagal."""
    folder = env_cadangan / "bin-tiruan"
    folder.mkdir()
    gagal = folder / "gagal"
    skrip = folder / "mysqldump"
    longgar = folder / "longgar"
    skrip.write_text(SKRIP_MYSQLDUMP.replace("__GAGAL__", str(gagal)).replace("__LONGGAR__", str(longgar)), encoding="utf-8")
    skrip.chmod(skrip.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")
    return SimpleNamespace(gagal=gagal, longgar=longgar)


def _cadangkan(folder, **opsi) -> int:
    return manage.perintah_cadangkan(argparse.Namespace(ke=str(folder), **opsi))


def _pasang_perekam(monkeypatch, folder: Path, nama: str, kode=0) -> Path:
    """Program tiruan (rsync/rclone) yang mencatat argumennya. Mengembalikan berkas catatan."""
    catatan = folder / f"catatan-{nama}.txt"
    skrip = folder / nama
    skrip.write_text(SKRIP_PEREKAM.replace("__CATATAN__", str(catatan)).replace("__KODE__", str(kode)), encoding="utf-8")
    skrip.chmod(skrip.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv(nama.upper() + "_PATH", str(skrip))
    return catatan


@pytest.fixture()
def kunci_pemilik():
    """Pasangan kunci gpg sekali pakai milik 'pemilik' (tanpa sandi, hanya untuk tes). Server hanya memegang `publik`;
    `gpg(...)` menjalankan gpg di keyring pemilik (satu-satunya yang bisa membuka)."""
    gpg_bin = cadangan.cari_gpg()
    if gpg_bin is None:
        pytest.skip("gpg belum terpasang")
    rumah = tempfile.mkdtemp(prefix="rj-gpg-")  # pendek: soket gpg-agent punya batas panjang jalur

    def gpg(*argumen):
        return subprocess.run([gpg_bin, "--batch", "--no-tty", "--homedir", rumah, "--pinentry-mode", "loopback", "--passphrase", "", *argumen], capture_output=True, text=True)

    r = gpg("--quick-generate-key", "Pemilik Uji <uji@example.invalid>", "default", "default", "never")
    assert r.returncode == 0, r.stderr
    publik = Path(rumah) / "kunci-publik.asc"
    publik.write_text(gpg("--armor", "--export", "uji@example.invalid").stdout)
    try:
        yield SimpleNamespace(rumah=rumah, publik=publik, gpg=gpg)
    finally:
        subprocess.run(["gpgconf", "--homedir", rumah, "--kill", "gpg-agent"], capture_output=True)
        shutil.rmtree(rumah, ignore_errors=True)


def _dekripsi(kunci, berkas: Path, keluar: Path) -> bytes:
    r = kunci.gpg("--yes", "--output", str(keluar), "--decrypt", str(berkas))
    assert r.returncode == 0, r.stderr
    return keluar.read_bytes()


# ================================================================ A. pemilihan berkas rotasi (waktu dibekukan)
# Cadangan harian pukul 20.00 UTC sejak 1 Okt 2025, 400 hari, terbaru 4 Nov 2026 20.00 UTC (= 5 Nov 03.00 WIB, Kamis, minggu ISO 45).
# Perhitungan tangan: harian = 7 hari terakhir (UTC 29 Okt-4 Nov). Mingguan = yang terbaru di tiap minggu ISO WIB: minggu 45 (4 Nov) dan
# 44 (WIB Minggu 1 Nov = UTC 31 Okt) sudah ada di harian; minggu 43 = UTC 24 Okt; minggu 42 = UTC 17 Okt. Bulanan = yang terbaru di tiap bulan
# WIB: Nov (4 Nov) dan Okt (WIB 31 Okt = UTC 30 Okt) sudah ada; lalu 29 Sep, 30 Agu, 30 Jul, 29 Jun, 30 Mei, 29 Apr, 30 Mar, 27 Feb, 30 Jan,
# 30 Des 2025 (semuanya 20.00 UTC, karena hari terakhir bulan WIB = UTC hari sebelumnya pukul 20.00).
DIHARAPKAN_400_HARI = [datetime(2026, 11, 4, 20), datetime(2026, 11, 3, 20), datetime(2026, 11, 2, 20), datetime(2026, 11, 1, 20), datetime(2026, 10, 31, 20),
                       datetime(2026, 10, 30, 20), datetime(2026, 10, 29, 20), datetime(2026, 10, 24, 20), datetime(2026, 10, 17, 20),
                       datetime(2026, 9, 29, 20), datetime(2026, 8, 30, 20), datetime(2026, 7, 30, 20), datetime(2026, 6, 29, 20), datetime(2026, 5, 30, 20),
                       datetime(2026, 4, 29, 20), datetime(2026, 3, 30, 20), datetime(2026, 2, 27, 20), datetime(2026, 1, 30, 20), datetime(2025, 12, 30, 20)]


def test_pilih_rotasi_400_hari_sama_dengan_perhitungan_tangan(tmp_path):
    mulai = datetime(2025, 10, 1, 20)
    for i in range(400):
        _buat_set(tmp_path, mulai + timedelta(days=i), sidecar=False)
    simpan, hapus = cadangan.pilih_rotasi(cadangan.daftar_set(tmp_path, "rejonik"))
    assert [s.waktu for s in simpan] == DIHARAPKAN_400_HARI
    assert len(simpan) + len(hapus) == 400 and not {s.waktu for s in simpan} & {s.waktu for s in hapus}
    assert len(simpan) <= cadangan.HARIAN + cadangan.MINGGUAN + cadangan.BULANAN


def test_pilih_rotasi_jumlah_bawaan_7_4_12():
    assert (cadangan.HARIAN, cadangan.MINGGUAN, cadangan.BULANAN) == (7, 4, 12)


def test_pilih_rotasi_tidak_menghapus_bila_cadangan_lebih_sedikit_dari_batas(tmp_path):
    for hari in (1, 2, 3):
        _buat_set(tmp_path, datetime(2026, 11, hari, 20), sidecar=False)
    simpan, hapus = cadangan.pilih_rotasi(cadangan.daftar_set(tmp_path, "rejonik"))
    assert len(simpan) == 3 and hapus == []


def test_pilih_rotasi_banyak_cadangan_dalam_satu_hari_wib_hanya_yang_terbaru(tmp_path):
    # 10 Nov WIB = UTC 9 Nov 17.00 sampai 10 Nov 16.59; ketiganya hari WIB yang sama
    for jam in (1, 5, 9):
        _buat_set(tmp_path, datetime(2026, 11, 10, jam), sidecar=False)
    simpan, hapus = cadangan.pilih_rotasi(cadangan.daftar_set(tmp_path, "rejonik"))
    assert [s.waktu for s in simpan] == [datetime(2026, 11, 10, 9)]
    assert sorted(s.waktu.hour for s in hapus) == [1, 5]


def test_batas_hari_rotasi_menurut_wib_bukan_utc(tmp_path):
    # 16.59.59 UTC dan 17.00.00 UTC pada tanggal UTC yang sama jatuh di dua hari WIB yang berbeda (17.00 UTC = 00.00 WIB hari berikutnya)
    _buat_set(tmp_path, datetime(2026, 11, 10, 16, 59, 59), sidecar=False)
    _buat_set(tmp_path, datetime(2026, 11, 10, 17, 0, 0), sidecar=False)
    sets = cadangan.daftar_set(tmp_path, "rejonik")
    simpan, _ = cadangan.pilih_rotasi(sets, harian=2, mingguan=1, bulanan=1)
    assert len(simpan) == 2  # dua hari WIB berbeda
    sama = tmp_path / "sama"
    sama.mkdir()
    _buat_set(sama, datetime(2026, 11, 10, 16, 0, 0), sidecar=False)
    _buat_set(sama, datetime(2026, 11, 10, 16, 59, 59), sidecar=False)  # keduanya 10 Nov WIB
    simpan, hapus = cadangan.pilih_rotasi(cadangan.daftar_set(sama, "rejonik"), harian=2, mingguan=1, bulanan=1)
    assert [s.waktu for s in simpan] == [datetime(2026, 11, 10, 16, 59, 59)] and len(hapus) == 1


def test_pilih_rotasi_tahun_baru_dan_minggu_iso(tmp_path):
    # 31 Des 2026 (Kamis) dan 1 Jan 2027 (Jumat) satu minggu ISO (minggu 53 tahun 2026); 4 Jan 2027 minggu ISO 1 tahun 2027
    for w in (datetime(2026, 12, 30, 20), datetime(2026, 12, 31, 20), datetime(2027, 1, 3, 20)):
        _buat_set(tmp_path, w, sidecar=False)
    simpan, hapus = cadangan.pilih_rotasi(cadangan.daftar_set(tmp_path, "rejonik"), harian=1, mingguan=2, bulanan=1)
    assert [s.waktu for s in simpan] == [datetime(2027, 1, 3, 20), datetime(2026, 12, 31, 20)]  # terbaru + terbaru di minggu 53
    assert [s.waktu for s in hapus] == [datetime(2026, 12, 30, 20)]


@pytest.mark.parametrize("jumlah", [(0, 4, 12), (7, 0, 12), (7, 4, 0), (-1, 4, 12)])
def test_pilih_rotasi_menolak_jumlah_kurang_dari_satu(jumlah):
    with pytest.raises(cadangan.KesalahanCadangan):
        cadangan.pilih_rotasi([], *jumlah)


def test_daftar_set_mengabaikan_berkas_asing_parsial_dan_tanggal_mustahil(tmp_path):
    _buat_set(tmp_path, datetime(2026, 11, 1, 20))
    for nama in ("catatan.txt", "uji-pulih-terakhir.json", "rejonik-20261102-200000.sql.parsial", "rejonik-20269999-200000.sql", "rejonik-20261103-200000.txt", "readme.sql"):
        (tmp_path / nama).write_text("x")
    (tmp_path / "rejonik-20261104-200000.sql.sha256").write_text("x")  # sidecar tanpa data bukan cadangan
    assert [s.waktu for s in cadangan.daftar_set(tmp_path)] == [datetime(2026, 11, 1, 20)]


def test_rotasi_menghapus_seluruh_berkas_satu_set_dan_tidak_menyentuh_yang_asing(tmp_path, monkeypatch):
    _bekukan(monkeypatch, 2026, 11, 21, 20)
    for i in range(30):  # 30 hari berturut-turut sampai 20 Nov; semuanya lengkap (sql, foto, gpg, sidecar)
        _buat_set(tmp_path, datetime(2026, 10, 22, 20) + timedelta(days=i), gpg=True, foto=True)
    _buat_set(tmp_path, datetime(2026, 11, 1, 20), db="rejonik_lain")  # database lain di folder yang sama
    asing = ["catatan.txt", "uji-pulih-terakhir.json", "rejonik-20260101-000000.sql.parsial", "kustom.sql"]
    for nama in asing:
        (tmp_path / nama).write_text("x")
    hasil = cadangan.rotasi(tmp_path, "rejonik")
    assert hasil.sudah_dihapus and hasil.hapus
    sisa = _nama_di(tmp_path)
    for s in hasil.hapus:  # satu set dihapus UTUH: tidak ada sisa berkas bernama stempel itu
        assert not [n for n in sisa if n.startswith(s.dasar)], s.dasar
    for s in hasil.simpan:  # yang dipertahankan tetap utuh (8 berkas: sql, foto, gpg x2, dan keempat .sha256)
        assert len([n for n in sisa if n.startswith(s.dasar)]) == 8
    assert set(asing) <= sisa and any(n.startswith("rejonik_lain-") for n in sisa)


def test_rotasi_idempoten(tmp_path, monkeypatch):
    _bekukan(monkeypatch, 2026, 11, 21, 20)
    for i in range(40):
        _buat_set(tmp_path, datetime(2026, 10, 12, 20) + timedelta(days=i))
    pertama = cadangan.rotasi(tmp_path, "rejonik")
    sesudah_pertama = _nama_di(tmp_path)
    kedua = cadangan.rotasi(tmp_path, "rejonik")
    assert pertama.hapus and kedua.hapus == [] and _nama_di(tmp_path) == sesudah_pertama


def test_rotasi_simulasi_tidak_menghapus_apa_pun(tmp_path, monkeypatch):
    _bekukan(monkeypatch, 2026, 11, 21, 20)
    for i in range(40):
        _buat_set(tmp_path, datetime(2026, 10, 12, 20) + timedelta(days=i))
    sebelum = _nama_di(tmp_path)
    hasil = cadangan.rotasi(tmp_path, "rejonik", simulasi=True)
    assert hasil.hapus and not hasil.sudah_dihapus and _nama_di(tmp_path) == sebelum


@pytest.mark.parametrize("kerusakan", ["isi-berubah", "terpotong", "tanpa-checksum", "checksum-rusak"])
def test_rotasi_dibatalkan_total_bila_cadangan_terbaru_tidak_lolos_checksum(tmp_path, monkeypatch, kerusakan):
    _bekukan(monkeypatch, 2026, 11, 21, 20)
    for i in range(40):
        _buat_set(tmp_path, datetime(2026, 10, 12, 20) + timedelta(days=i))
    terbaru = cadangan.daftar_set(tmp_path, "rejonik")[0].data[0]
    if kerusakan == "isi-berubah":
        terbaru.write_bytes(b"diubah")
    elif kerusakan == "terpotong":
        terbaru.write_bytes(terbaru.read_bytes()[:3])
    elif kerusakan == "tanpa-checksum":
        terbaru.with_name(terbaru.name + ".sha256").unlink()
    else:
        terbaru.with_name(terbaru.name + ".sha256").write_text("bukan checksum")
    sebelum = _nama_di(tmp_path)
    with pytest.raises(cadangan.RotasiDibatalkan, match="tidak ada yang dihapus"):
        cadangan.rotasi(tmp_path, "rejonik")
    assert _nama_di(tmp_path) == sebelum  # tidak satu berkas pun hilang


def test_rotasi_mengabaikan_cadangan_berstempel_masa_depan(tmp_path, monkeypatch):
    _bekukan(monkeypatch, 2026, 11, 21, 20)
    for i in range(12):
        _buat_set(tmp_path, datetime(2026, 11, 9, 20) + timedelta(days=i))  # sampai 20 Nov
    masa_depan = _buat_set(tmp_path, datetime(2026, 12, 25, 20))  # jam server pernah salah
    hasil = cadangan.rotasi(tmp_path, "rejonik")
    assert [s.waktu for s in hasil.diabaikan_masa_depan] == [datetime(2026, 12, 25, 20)]
    assert masa_depan.exists()  # tidak dihapus
    assert datetime(2026, 12, 25, 20) not in {s.waktu for s in hasil.simpan} | {s.waktu for s in hasil.hapus}  # dan tidak memakan jatah


# ================================================================ B. checksum
def test_sha256_berformat_sha256sum_dan_bisa_diperiksa_sha256sum(tmp_path):
    berkas = tmp_path / "rejonik-20261121-200000.sql"
    berkas.write_bytes(b"isi cadangan\n" * 1000)
    sidecar = cadangan.tulis_sha256(berkas)
    assert sidecar.name == berkas.name + ".sha256"
    baris = sidecar.read_text().splitlines()
    assert len(baris) == 1 and re.fullmatch(r"[0-9a-f]{64}  rejonik-20261121-200000\.sql", baris[0])
    assert cadangan.verifikasi_sha256(berkas).ok
    if shutil.which("sha256sum"):
        r = subprocess.run(["sha256sum", "-c", sidecar.name], cwd=tmp_path, capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr


def test_checksum_mendeteksi_satu_bit_berubah_terpotong_dan_hilang(tmp_path):
    berkas = tmp_path / "rejonik-20261121-200000.sql"
    asli = bytes(range(256)) * 500
    berkas.write_bytes(asli)
    cadangan.tulis_sha256(berkas)
    assert cadangan.verifikasi_sha256(berkas).status == "cocok"
    rusak = bytearray(asli)
    rusak[len(rusak) // 2] ^= 0x01  # satu bit
    berkas.write_bytes(bytes(rusak))
    h = cadangan.verifikasi_sha256(berkas)
    assert h.status == "rusak" and "TIDAK cocok" in h.rinci
    berkas.write_bytes(asli[:-1])  # terpotong satu byte
    assert cadangan.verifikasi_sha256(berkas).status == "rusak"
    berkas.write_bytes(asli)  # dipulihkan: cocok lagi
    assert cadangan.verifikasi_sha256(berkas).ok
    berkas.unlink()
    assert cadangan.verifikasi_sha256(berkas).status == "rusak"


def test_checksum_tanpa_berkas_sha256_atau_formatnya_salah(tmp_path):
    berkas = tmp_path / "rejonik-20261121-200000.sql"
    berkas.write_text("isi")
    assert cadangan.verifikasi_sha256(berkas).status == "tanpa-checksum"
    sidecar = berkas.with_name(berkas.name + ".sha256")
    for isi in ("", "bukan-checksum  rejonik.sql\n", "abc  rejonik.sql\n", "z" * 64 + "  rejonik.sql\n"):
        sidecar.write_text(isi)
        assert cadangan.verifikasi_sha256(berkas).status == "format-salah", isi


def test_checksum_menerima_huruf_besar_dan_penanda_biner(tmp_path):
    berkas = tmp_path / "rejonik-20261121-200000.sql"
    berkas.write_text("isi")
    nilai = cadangan.hitung_sha256(berkas).upper()
    berkas.with_name(berkas.name + ".sha256").write_text(f"{nilai} *{berkas.name}\n")  # bentuk `sha256sum -b`
    assert cadangan.verifikasi_sha256(berkas).ok


def test_perintah_verifikasi_cadangan_kode_keluar_dan_pesan(tmp_path, capsys, monkeypatch, env_cadangan):
    baik = _buat_set(tmp_path, datetime(2026, 11, 1, 20))
    lama = _buat_set(tmp_path, datetime(2026, 11, 2, 20), sidecar=False)  # cadangan sebelum P4
    assert manage.perintah_verifikasi_cadangan(argparse.Namespace(ke=str(tmp_path), berkas=[])) == 0
    keluar = capsys.readouterr().out
    assert baik.name in keluar and "tanpa checksum" in keluar and "1 cocok, 0 rusak, 1 tanpa checksum" in keluar
    baik.write_bytes(b"rusak")
    assert manage.perintah_verifikasi_cadangan(argparse.Namespace(ke=str(tmp_path), berkas=[])) == 1
    assert "GAGAL" in capsys.readouterr().out
    assert manage.perintah_verifikasi_cadangan(argparse.Namespace(ke=str(tmp_path), berkas=[str(lama)])) == 0  # berkas tertentu saja
    (tmp_path / "rejonik-20261103-200000.sql.parsial").write_text("x")
    manage.perintah_verifikasi_cadangan(argparse.Namespace(ke=str(tmp_path), berkas=[]))
    assert "terputus di tengah jalan" in capsys.readouterr().out


# ================================================================ C. perintah cadangkan (mysqldump tiruan)
@hanya_posix
def test_cadangkan_tanpa_opsi_membuat_sql_dan_checksum_dan_tidak_menghapus_atau_mengenkripsi(tmp_path, monkeypatch, mysqldump_tiruan):
    folder = tmp_path / "hasil"
    folder.mkdir()
    _bekukan(monkeypatch, 2026, 11, 21, 20, 0, 3)
    for i in range(40):  # banyak cadangan lama: tanpa --rotasi satu pun tidak boleh dihapus
        _buat_set(folder, datetime(2026, 10, 1, 20) + timedelta(days=i))
    sebelum = _nama_di(folder)
    assert _cadangkan(folder) == 0
    baru = _nama_di(folder) - sebelum
    assert baru == {"rejonik-20261121-200003.sql", "rejonik-20261121-200003.sql.sha256"}
    assert sebelum <= _nama_di(folder)
    assert cadangan.verifikasi_sha256(folder / "rejonik-20261121-200003.sql").ok
    assert not [n for n in _nama_di(folder) if n.endswith(".gpg") or n.endswith(".parsial")]


@hanya_posix
def test_cadangkan_memakai_stempel_utc_dari_waktu_sekarang_utc(tmp_path, monkeypatch, mysqldump_tiruan):
    _bekukan(monkeypatch, 2026, 11, 21, 20, 0, 3)
    assert _cadangkan(tmp_path / "a") == 0
    assert (tmp_path / "a" / "rejonik-20261121-200003.sql").is_file()


@hanya_posix
def test_dua_cadangan_dalam_detik_yang_sama_tidak_saling_menimpa(tmp_path, monkeypatch, mysqldump_tiruan):
    _bekukan(monkeypatch, 2026, 11, 21, 20, 0, 3)
    assert _cadangkan(tmp_path / "a") == 0
    pertama = (tmp_path / "a" / "rejonik-20261121-200003.sql").read_bytes()
    assert _cadangkan(tmp_path / "a") == 0
    assert sorted(p.name for p in (tmp_path / "a").glob("*.sql")) == ["rejonik-20261121-200003.sql", "rejonik-20261121-200004.sql"]
    assert (tmp_path / "a" / "rejonik-20261121-200003.sql").read_bytes() == pertama


@hanya_posix
def test_cadangkan_dengan_foto_membuat_arsip_dan_checksum_keduanya(tmp_path, monkeypatch, mysqldump_tiruan):
    foto = tmp_path / "uploads"
    (foto / "produk").mkdir(parents=True)
    (foto / "produk" / "beras.png").write_bytes(b"png-palsu")
    monkeypatch.setenv("UPLOAD_DIR", str(foto))
    _bekukan(monkeypatch, 2026, 11, 21, 20)
    assert _cadangkan(tmp_path / "a") == 0
    s = cadangan.daftar_set(tmp_path / "a")[0]
    assert sorted(p.name for p in s.data) == ["rejonik-20261121-200000.sql", "rejonik-20261121-200000.uploads.tar.gz"]
    assert all(h.ok for h in cadangan.verifikasi_set(s))


@hanya_posix
def test_cadangkan_gagal_tidak_meninggalkan_apa_pun_dan_tidak_merotasi(tmp_path, monkeypatch, mysqldump_tiruan, capsys):
    folder = tmp_path / "hasil"
    folder.mkdir()
    _bekukan(monkeypatch, 2026, 11, 21, 20)
    for i in range(40):
        _buat_set(folder, datetime(2026, 10, 1, 20) + timedelta(days=i))
    sebelum = _nama_di(folder)
    mysqldump_tiruan.gagal.write_text("x")
    assert _cadangkan(folder, rotasi=True, enkripsi=False, salin_luar=False) == 1
    assert _nama_di(folder) == sebelum  # tidak ada berkas baru (termasuk .parsial dan .sha256) dan TIDAK ada yang dihapus
    assert "Cadangan gagal" in capsys.readouterr().out


@hanya_posix
def test_cadangan_rusak_membatalkan_langkah_lanjutan_dan_rotasi(tmp_path, monkeypatch, mysqldump_tiruan, capsys):
    """Cadangan baru yang tidak lolos pemeriksaan checksum (disk rusak sesudah ditulis) menahan SEMUA penghapusan."""
    folder = tmp_path / "hasil"
    folder.mkdir()
    _bekukan(monkeypatch, 2026, 11, 21, 20)
    for i in range(40):
        _buat_set(folder, datetime(2026, 10, 1, 20) + timedelta(days=i))
    sebelum = _nama_di(folder)
    asli = cadangan.verifikasi_set

    def rusak_sesudah_ditulis(s):
        for p in s.data:
            if p.name.startswith("rejonik-20261121-200000"):
                p.write_bytes(b"disk-rusak")
        return asli(s)

    monkeypatch.setattr(cadangan, "verifikasi_set", rusak_sesudah_ditulis)
    assert _cadangkan(folder, rotasi=True) == 1
    assert sebelum <= _nama_di(folder)  # semua cadangan lama masih ada
    assert "TIDAK lolos pemeriksaan checksum" in capsys.readouterr().out


@hanya_posix
def test_cadangkan_rotasi_40_hari_dengan_waktu_beku(tmp_path, monkeypatch, mysqldump_tiruan):
    """Timer harian disimulasikan 40 hari (UTC 1 Okt - 9 Nov 2026, pukul 20.00) dengan `--rotasi` tiap hari."""
    folder = tmp_path / "hasil"
    jumlah_sql = []
    for i in range(40):
        w = datetime(2026, 10, 1, 20) + timedelta(days=i)
        _bekukan(monkeypatch, w.year, w.month, w.day, 20)
        assert _cadangkan(folder, rotasi=True) == 0
        jumlah_sql.append(len(list(folder.glob("*.sql"))))
    assert jumlah_sql[:7] == [1, 2, 3, 4, 5, 6, 7]  # 7 hari pertama: semuanya harian
    assert max(jumlah_sql) <= 23
    # Perhitungan tangan (lihat DIHARAPKAN_400_HARI): harian UTC 3-9 Nov; mingguan minggu ISO 44 (WIB Minggu 1 Nov = UTC 31 Okt) dan
    # 43 (UTC 24 Okt); bulanan Okt WIB (WIB 31 Okt = UTC 30 Okt). Total 10.
    assert sorted(_stempel_sql(folder)) == sorted([datetime(2026, 11, d, 20) for d in range(3, 10)] + [datetime(2026, 10, 31, 20), datetime(2026, 10, 30, 20), datetime(2026, 10, 24, 20)])
    assert all(len([n for n in _nama_di(folder) if n.startswith(s.dasar)]) == 2 for s in cadangan.daftar_set(folder))  # sql + sha256, tanpa sisa


@hanya_posix
def test_cadangan_yang_gagal_di_hari_ke_41_tidak_menghapus_apa_pun(tmp_path, monkeypatch, mysqldump_tiruan):
    folder = tmp_path / "hasil"
    for i in range(30):
        w = datetime(2026, 10, 1, 20) + timedelta(days=i)
        _bekukan(monkeypatch, w.year, w.month, w.day, 20)
        assert _cadangkan(folder, rotasi=True) == 0
    sebelum = _nama_di(folder)
    mysqldump_tiruan.gagal.write_text("x")
    _bekukan(monkeypatch, 2026, 12, 1, 20)
    assert _cadangkan(folder, rotasi=True) == 1
    assert _nama_di(folder) == sebelum


# ---- jumlah baris untuk uji pemulihan
@hanya_posix
def test_jumlah_baris_dicatat_di_ekor_cadangan_dan_ikut_checksum(tmp_path, monkeypatch, mysqldump_tiruan):
    urutan = iter([{"penjualan": 3, "penjualan_item": 5, "orders": 4}, {"penjualan": 4, "penjualan_item": 6, "orders": 4}])
    monkeypatch.setattr(cadangan, "hitung_baris", lambda url: next(urutan))
    _bekukan(monkeypatch, 2026, 11, 21, 20)
    assert _cadangkan(tmp_path / "a") == 0
    berkas = tmp_path / "a" / "rejonik-20261121-200000.sql"
    teks = berkas.read_text()
    assert "Dump completed" in teks and teks.rstrip().splitlines()[-1].startswith(cadangan.PENANDA_JUMLAH)
    manifest = cadangan.baca_manifest(berkas)
    assert manifest["database"] == "rejonik" and manifest["tabel"] == {"orders": [4, 4], "penjualan": [3, 4], "penjualan_item": [5, 6]}
    assert cadangan.verifikasi_sha256(berkas).ok  # checksum dihitung SESUDAH baris itu ditambahkan


@hanya_posix
def test_hitungan_baris_gagal_tidak_menggagalkan_cadangan(tmp_path, monkeypatch, mysqldump_tiruan, capsys):
    def galat(url):
        raise RuntimeError("tidak ada koneksi")

    monkeypatch.setattr(cadangan, "hitung_baris", galat)
    assert _cadangkan(tmp_path / "a") == 0
    berkas = next((tmp_path / "a").glob("*.sql"))
    assert cadangan.baca_manifest(berkas) is None and cadangan.verifikasi_sha256(berkas).ok
    assert "Jumlah baris sebelum dump tidak tercatat" in capsys.readouterr().out


def test_tutupi_sandi_menyamarkan_sandi_mentah_dan_ter_encode():
    url = "mysql+pymysql://rejonik:p%40ss-rahasia@127.0.0.1:3306/rejonik"
    teks = "gagal: p@ss-rahasia dan p%40ss-rahasia terlihat; x tetap"
    assert cadangan.tutupi_sandi(teks, url) == "gagal: *** dan *** terlihat; x tetap"
    assert cadangan.tutupi_sandi(teks, "mysql://u:x@h/d", "bukan-url", "") == teks  # sandi terlalu pendek / tanpa sandi: tidak diutak-atik


@hanya_posix
def test_pesan_galat_hitungan_baris_tidak_membocorkan_sandi_database(tmp_path, monkeypatch, mysqldump_tiruan, capsys):
    def galat(url):
        raise RuntimeError("Access denied (using password: YES) rahasia-sekali")

    monkeypatch.setenv("DATABASE_URL", "mysql+pymysql://rejonik:rahasia-sekali@127.0.0.1:3399/rejonik")
    monkeypatch.setattr(cadangan, "hitung_baris", galat)
    assert _cadangkan(tmp_path / "a") == 0
    keluar = capsys.readouterr()
    assert "rahasia-sekali" not in keluar.out + keluar.err and "***" in keluar.out


def test_baca_manifest_tanpa_penanda_atau_rusak(tmp_path):
    berkas = tmp_path / "a.sql"
    berkas.write_text("-- Dump completed on 2026\n")
    assert cadangan.baca_manifest(berkas) is None
    berkas.write_text("-- Dump completed on 2026\n" + cadangan.PENANDA_JUMLAH + "{bukan json\n")
    assert cadangan.baca_manifest(berkas) is None
    assert cadangan.baca_manifest(tmp_path / "tidak-ada.sql") is None


# ---- izin berkas
@hanya_posix
def test_izin_berkas_600_dan_folder_700_walau_umask_longgar(tmp_path, monkeypatch, mysqldump_tiruan):
    foto = tmp_path / "uploads"
    foto.mkdir()
    (foto / "a.png").write_bytes(b"x")
    monkeypatch.setenv("UPLOAD_DIR", str(foto))
    folder = tmp_path / "hasil"
    folder.mkdir()
    folder.chmod(0o755)  # folder lama yang terlalu terbuka
    lama = os.umask(0o022)
    try:
        assert _cadangkan(folder) == 0
        assert os.umask(0o022) == 0o022  # umask proses dikembalikan seperti semula
    finally:
        os.umask(lama)
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    berkas = list(folder.iterdir())
    assert len(berkas) == 4  # sql, foto, dan dua .sha256
    for p in berkas:
        assert stat.S_IMODE(p.stat().st_mode) == 0o600, p.name


@hanya_posix
def test_izin_600_dipaksakan_walau_mysqldump_membuat_berkas_644(tmp_path, monkeypatch, mysqldump_tiruan):
    """Izin tidak boleh bergantung pada umask atau pada cara `mysqldump` membuat berkasnya."""
    mysqldump_tiruan.longgar.write_text("x")  # mysqldump tiruan ini membuat .sql berizin 644
    foto = tmp_path / "uploads"
    foto.mkdir()
    (foto / "a.png").write_bytes(b"x")
    monkeypatch.setenv("UPLOAD_DIR", str(foto))
    monkeypatch.setattr(cadangan, "umask_ketat", lambda: __import__("contextlib").nullcontext())  # umask tidak membantu
    assert _cadangkan(tmp_path / "a") == 0
    for p in (tmp_path / "a").iterdir():
        assert stat.S_IMODE(p.stat().st_mode) == 0o600, p.name


@hanya_posix
def test_folder_baru_dibuat_dengan_izin_700(tmp_path, monkeypatch, mysqldump_tiruan):
    lama = os.umask(0o022)
    try:
        assert _cadangkan(tmp_path / "baru") == 0
    finally:
        os.umask(lama)
    assert stat.S_IMODE((tmp_path / "baru").stat().st_mode) == 0o700


# ================================================================ D. enkripsi (gpg, kunci publik)
@butuh_gpg
def test_enkripsi_bisa_dibuka_pemilik_dan_isinya_tidak_terbaca_tanpa_kunci(tmp_path, kunci_pemilik):
    kunci = cadangan.periksa_kunci_publik(kunci_pemilik.publik)
    asli = tmp_path / "rejonik-20261121-200000.sql"
    isi = ("INSERT INTO pembeli VALUES ('Budi Santoso', '081234567890');\n" * 2000).encode()
    asli.write_bytes(isi)
    terenkripsi = cadangan.enkripsi(asli, kunci)
    assert terenkripsi.name == asli.name + ".gpg" and asli.exists()
    mentah = terenkripsi.read_bytes()
    assert b"Budi Santoso" not in mentah and b"081234567890" not in mentah and mentah != isi
    assert cadangan.verifikasi_sha256(terenkripsi).ok  # .gpg.sha256 ikut dibuat
    assert _dekripsi(kunci_pemilik, terenkripsi, tmp_path / "dibuka.sql") == isi  # pemilik (kunci privat) bisa membukanya
    assert not [p for p in tmp_path.iterdir() if p.name.endswith(cadangan.SUFIKS_PARSIAL)]


@butuh_gpg
def test_enkripsi_tidak_membuat_keyring_atau_agen_di_rumah_pengguna(tmp_path, kunci_pemilik, monkeypatch):
    rumah = tmp_path / "rumah"
    rumah.mkdir()
    monkeypatch.setenv("HOME", str(rumah))
    monkeypatch.delenv("GNUPGHOME", raising=False)
    kunci = cadangan.periksa_kunci_publik(kunci_pemilik.publik)
    asli = tmp_path / "rejonik-20261121-200000.sql"
    asli.write_text("data")
    cadangan.enkripsi(asli, kunci)
    assert list(rumah.iterdir()) == []  # ~/.gnupg tidak tersentuh


@butuh_gpg
def test_enkripsi_arsip_foto_gz_dan_berkas_kosong(tmp_path, kunci_pemilik):
    kunci = cadangan.periksa_kunci_publik(kunci_pemilik.publik)
    foto = tmp_path / "rejonik-20261121-200000.uploads.tar.gz"
    foto.write_bytes(os.urandom(5000))
    kosong = tmp_path / "rejonik-20261121-200001.sql"
    kosong.write_bytes(b"")
    for p in (foto, kosong):
        g = cadangan.enkripsi(p, kunci)
        assert _dekripsi(kunci_pemilik, g, tmp_path / ("buka-" + p.name)) == p.read_bytes()


@butuh_gpg
def test_kunci_publik_menolak_kunci_privat_dua_kunci_sampah_dan_berkas_hilang(tmp_path, kunci_pemilik):
    privat = tmp_path / "privat.asc"
    privat.write_text(kunci_pemilik.gpg("--armor", "--export-secret-keys", "uji@example.invalid").stdout)
    assert "PRIVATE KEY" in privat.read_text()
    with pytest.raises(cadangan.KesalahanCadangan, match="kunci PRIVAT"):
        cadangan.periksa_kunci_publik(privat)
    kunci_pemilik.gpg("--quick-generate-key", "Kedua <kedua@example.invalid>", "default", "default", "never")
    dua = tmp_path / "dua.asc"
    dua.write_text(kunci_pemilik.gpg("--armor", "--export").stdout)
    with pytest.raises(cadangan.KesalahanCadangan, match="tepat satu kunci publik"):
        cadangan.periksa_kunci_publik(dua)
    sampah = tmp_path / "sampah.asc"
    sampah.write_text("ini bukan kunci")
    with pytest.raises(cadangan.KesalahanCadangan):
        cadangan.periksa_kunci_publik(sampah)
    with pytest.raises(cadangan.KesalahanCadangan, match="tidak ada"):
        cadangan.periksa_kunci_publik(tmp_path / "tidak-ada.asc")


@butuh_gpg
def test_kunci_publik_kedaluwarsa_ditolak(tmp_path, kunci_pemilik):
    r = kunci_pemilik.gpg("--faked-system-time", "20200101T000000", "--quick-generate-key", "Lama <lama@example.invalid>", "default", "default", "1d")
    assert r.returncode == 0, r.stderr
    lama = tmp_path / "lama.asc"
    lama.write_text(kunci_pemilik.gpg("--armor", "--export", "lama@example.invalid").stdout)
    with pytest.raises(cadangan.KesalahanCadangan, match="kedaluwarsa"):
        cadangan.periksa_kunci_publik(lama)


@butuh_gpg
def test_sidik_jari_kunci_ditampilkan_untuk_dicocokkan_pemilik(kunci_pemilik):
    kunci = cadangan.periksa_kunci_publik(kunci_pemilik.publik)
    r = kunci_pemilik.gpg("--with-colons", "--fingerprint", "uji@example.invalid")
    resmi = next(b.split(":")[9] for b in r.stdout.splitlines() if b.startswith("fpr"))
    assert kunci.sidik_jari == resmi.upper() and re.fullmatch(r"([0-9A-F]{4} ){9}[0-9A-F]{4}", kunci.sidik_jari_rapi)


def test_enkripsi_tanpa_gpg_memberi_petunjuk_pemasangan(tmp_path, monkeypatch):
    monkeypatch.setenv("GPG_PATH", str(tmp_path / "tidak-ada"))
    assert cadangan.cari_gpg() is None
    with pytest.raises(cadangan.KesalahanCadangan, match="apt install gnupg"):
        cadangan.periksa_kunci_publik(tmp_path / "x.asc")


@butuh_gpg
@hanya_posix
def test_cadangkan_enkripsi_membuat_gpg_dan_checksum_dan_menyisakan_polos_lokal(tmp_path, monkeypatch, mysqldump_tiruan, kunci_pemilik, capsys):
    monkeypatch.setenv("CADANGAN_KUNCI_PUBLIK", str(kunci_pemilik.publik))
    _bekukan(monkeypatch, 2026, 11, 21, 20)
    assert _cadangkan(tmp_path / "a", enkripsi=True) == 0
    folder = tmp_path / "a"
    assert _nama_di(folder) == {f"rejonik-20261121-200000.sql{x}" for x in ("", ".sha256", ".gpg", ".gpg.sha256")}
    assert cadangan.verifikasi_sha256(folder / "rejonik-20261121-200000.sql.gpg").ok
    assert b"Dump completed" in (folder / "rejonik-20261121-200000.sql").read_bytes()  # polos tetap ada untuk uji-pulih di server
    assert b"Dump completed" not in (folder / "rejonik-20261121-200000.sql.gpg").read_bytes()
    assert b"Dump completed" in (_dekripsi(kunci_pemilik, folder / "rejonik-20261121-200000.sql.gpg", tmp_path / "x.sql"))
    assert "Kunci publik enkripsi:" in capsys.readouterr().out


@hanya_posix
def test_cadangkan_enkripsi_tanpa_kunci_gagal_jelas_tetapi_cadangan_lokal_tetap_ada(tmp_path, monkeypatch, mysqldump_tiruan, capsys):
    assert _cadangkan(tmp_path / "a", enkripsi=True) == 1
    keluar = capsys.readouterr().out
    assert "CADANGAN_KUNCI_PUBLIK" in keluar and "tetap tersimpan" in keluar
    assert len(list((tmp_path / "a").glob("*.sql"))) == 1 and not list((tmp_path / "a").glob("*.gpg"))


@hanya_posix
def test_cadangkan_menolak_kunci_privat_di_env(tmp_path, monkeypatch, mysqldump_tiruan, kunci_pemilik, capsys):
    privat = tmp_path / "privat.asc"
    privat.write_text(kunci_pemilik.gpg("--armor", "--export-secret-keys", "uji@example.invalid").stdout)
    monkeypatch.setenv("CADANGAN_KUNCI_PUBLIK", str(privat))
    assert _cadangkan(tmp_path / "a", enkripsi=True) == 1
    assert "kunci PRIVAT" in capsys.readouterr().out and not list((tmp_path / "a").glob("*.gpg"))


@butuh_gpg
@hanya_posix
def test_catch_up_enkripsi_hanya_untuk_polos_bercheksum_cocok(tmp_path, monkeypatch, kunci_pemilik):
    kunci = cadangan.periksa_kunci_publik(kunci_pemilik.publik)
    sudah = _buat_set(tmp_path, datetime(2026, 11, 1, 20), gpg=True)
    belum = _buat_set(tmp_path, datetime(2026, 11, 2, 20))  # run kemarin berhenti sebelum sempat mengenkripsi
    rusak = _buat_set(tmp_path, datetime(2026, 11, 3, 20))
    rusak.write_bytes(b"berubah")
    lama = _buat_set(tmp_path, datetime(2026, 11, 4, 20), sidecar=False)  # cadangan sebelum P4
    baru, masalah = cadangan.lengkapi_enkripsi(cadangan.daftar_set(tmp_path, "rejonik"), kunci)
    assert [p.name for p in baru] == [belum.name + ".gpg"]
    assert len(masalah) == 1 and rusak.name in masalah[0] and "TIDAK cocok" in masalah[0]
    assert not (tmp_path / (rusak.name + ".gpg")).exists() and not (tmp_path / (lama.name + ".gpg")).exists()
    assert sudah.exists()


# ================================================================ E. salinan di luar server
@pytest.mark.parametrize("nilai,jenis,alamat", [
    ("/mnt/disk-luar/rejonik", "folder", "/mnt/disk-luar/rejonik"),
    ("folder:/mnt/disk-luar/rejonik", "folder", "/mnt/disk-luar/rejonik"),
    ("FOLDER:C:\\cadangan", "folder", "C:\\cadangan"),
    ("C:\\cadangan\\rejonik", "folder", "C:\\cadangan\\rejonik"),
    ("rsync:pengguna@host.id:/data/rejonik", "rsync", "pengguna@host.id:/data/rejonik"),
    ("rclone:gdrive:rejonik/cadangan", "rclone", "gdrive:rejonik/cadangan"),
    ("  rclone:b2:bucket  ", "rclone", "b2:bucket"),
])
def test_baca_tujuan_bentuk_yang_sah(nilai, jenis, alamat):
    t = cadangan.baca_tujuan(nilai)
    assert (t.jenis, t.alamat) == (jenis, alamat)


@pytest.mark.parametrize("nilai", ["", "   ", "relatif/folder", "folder:relatif", "ftp://host/x", "rsync:", "rsync:-e evil", "folder:-rf", "rclone:-x"])
def test_baca_tujuan_bentuk_yang_ditolak(nilai):
    with pytest.raises(cadangan.KesalahanCadangan):
        cadangan.baca_tujuan(nilai)


def test_berkas_polos_tidak_pernah_boleh_keluar_server(tmp_path):
    polos = tmp_path / "rejonik-20261121-200000.sql"
    polos.write_text("data pelanggan")
    tujuan = tmp_path / "luar"
    tujuan.mkdir()
    for nama in ("rejonik-20261121-200000.sql", "rejonik-20261121-200000.sql.sha256", "rejonik-20261121-200000.uploads.tar.gz"):
        (tmp_path / nama).write_text("x")
        with pytest.raises(cadangan.KesalahanCadangan, match="bukan berkas terenkripsi"):
            cadangan.salin_keluar([tmp_path / nama, tmp_path / "rejonik-20261121-200000.sql.gpg"], cadangan.TujuanLuar("folder", str(tujuan)))
    assert list(tujuan.iterdir()) == []


def test_salin_folder_menyalin_memeriksa_checksum_dan_idempoten(tmp_path):
    sumber, luar = tmp_path / "server", tmp_path / "disk-luar"
    sumber.mkdir()
    luar.mkdir()
    s1 = _buat_set(sumber, datetime(2026, 11, 1, 20), gpg=True)
    s2 = _buat_set(sumber, datetime(2026, 11, 2, 20), gpg=True)
    berkas, masalah = cadangan.berkas_untuk_disalin(cadangan.daftar_set(sumber, "rejonik"))
    assert masalah == [] and sorted(p.name for p in berkas) == sorted([s1.name + ".gpg", s1.name + ".gpg.sha256", s2.name + ".gpg", s2.name + ".gpg.sha256"])
    tujuan = cadangan.TujuanLuar("folder", str(luar))
    assert "4 berkas disalin, 0 sudah ada" in cadangan.salin_keluar(berkas, tujuan)[0]
    assert _nama_di(luar) == {p.name for p in berkas}  # hanya .gpg dan .gpg.sha256, tanpa .sql polos
    assert cadangan.verifikasi_sha256(luar / (s1.name + ".gpg")).ok
    assert "0 berkas disalin, 4 sudah ada" in cadangan.salin_keluar(berkas, tujuan)[0]  # run kedua: tidak ada yang disalin ulang
    assert not [n for n in _nama_di(luar) if n.endswith(cadangan.SUFIKS_PARSIAL)]


def test_salin_folder_mengejar_yang_tertinggal_dan_memperbaiki_salinan_rusak(tmp_path):
    sumber, luar = tmp_path / "server", tmp_path / "disk-luar"
    sumber.mkdir()
    luar.mkdir()
    tujuan = cadangan.TujuanLuar("folder", str(luar))
    s1 = _buat_set(sumber, datetime(2026, 11, 1, 20), gpg=True)
    cadangan.salin_keluar(cadangan.berkas_untuk_disalin(cadangan.daftar_set(sumber))[0], tujuan)
    s2 = _buat_set(sumber, datetime(2026, 11, 2, 20), gpg=True)  # kemarin disk luar belum terpasang; hari ini terpasang lagi
    (luar / (s1.name + ".gpg")).write_bytes(b"rusak di tujuan")  # salinan lama rusak
    ringkas = cadangan.salin_keluar(cadangan.berkas_untuk_disalin(cadangan.daftar_set(sumber))[0], tujuan)
    assert "3 berkas disalin, 1 sudah ada" in ringkas[0]  # s1.gpg diperbaiki, s2 (2 berkas) baru; s1.sha256 sudah identik
    assert cadangan.verifikasi_sha256(luar / (s1.name + ".gpg")).ok and cadangan.verifikasi_sha256(luar / (s2.name + ".gpg")).ok


def test_salin_folder_tidak_membuat_folder_tujuan_yang_tidak_ada(tmp_path):
    s = _buat_set(tmp_path, datetime(2026, 11, 1, 20), gpg=True)
    berkas, _ = cadangan.berkas_untuk_disalin(cadangan.daftar_set(tmp_path))
    luar = tmp_path / "mnt" / "disk-luar"  # disk belum terpasang
    with pytest.raises(cadangan.KesalahanCadangan, match="Folder tujuan tidak ada"):
        cadangan.salin_keluar(berkas, cadangan.TujuanLuar("folder", str(luar)))
    assert not (tmp_path / "mnt").exists() and s.exists()


def test_salinan_yang_rusak_saat_disalin_dibuang_dan_dilaporkan(tmp_path, monkeypatch):
    sumber, luar = tmp_path / "server", tmp_path / "disk-luar"
    sumber.mkdir()
    luar.mkdir()
    _buat_set(sumber, datetime(2026, 11, 1, 20), gpg=True)
    berkas, _ = cadangan.berkas_untuk_disalin(cadangan.daftar_set(sumber))

    def salin_rusak(asal, tujuan):
        Path(tujuan).write_bytes(b"terpotong di tengah jalan")

    monkeypatch.setattr(cadangan.shutil, "copyfile", salin_rusak)  # disk luar bermasalah: isi tiba berbeda
    with pytest.raises(cadangan.KesalahanCadangan, match="tidak sama dengan aslinya"):
        cadangan.salin_keluar(berkas, cadangan.TujuanLuar("folder", str(luar)))
    assert list(luar.iterdir()) == []  # tidak ada salinan rusak yang tertinggal (juga tanpa .parsial)


def test_cadangan_rusak_tidak_ikut_disalin_ke_luar(tmp_path):
    baik = _buat_set(tmp_path, datetime(2026, 11, 1, 20), gpg=True)
    rusak = _buat_set(tmp_path, datetime(2026, 11, 2, 20), gpg=True)
    (tmp_path / (rusak.name + ".gpg")).write_bytes(b"rusak")
    berkas, masalah = cadangan.berkas_untuk_disalin(cadangan.daftar_set(tmp_path))
    assert {p.name for p in berkas} == {baik.name + ".gpg", baik.name + ".gpg.sha256"}
    assert len(masalah) == 1 and rusak.name in masalah[0]


@hanya_posix
def test_salin_rsync_memanggil_rsync_tanpa_shell_dan_alamat_tetap_satu_argumen(tmp_path, monkeypatch):
    catatan = _pasang_perekam(monkeypatch, tmp_path, "rsync")
    s = _buat_set(tmp_path, datetime(2026, 11, 1, 20), gpg=True)
    berkas, _ = cadangan.berkas_untuk_disalin(cadangan.daftar_set(tmp_path))
    cadangan.salin_keluar(berkas, cadangan.baca_tujuan("rsync:pengguna@host:/data/rejonik; rm -rf /"))
    argumen = catatan.read_text().splitlines()
    assert argumen[:5] == ["-a", "--partial", "--chmod=F600", "--timeout=120", "-e"] and argumen[5] == "ssh -o BatchMode=yes"
    assert argumen[-1] == "pengguna@host:/data/rejonik; rm -rf /"  # satu argumen utuh (bukan perintah); tepat satu garis miring penutup
    assert sorted(Path(a).name for a in argumen[6:-1]) == sorted([s.name + ".gpg", s.name + ".gpg.sha256"])
    assert not [a for a in argumen if a.endswith(".sql")]


@hanya_posix
def test_salin_rclone_memakai_daftar_berkas_dan_checksum(tmp_path, monkeypatch):
    catatan = _pasang_perekam(monkeypatch, tmp_path, "rclone")
    s = _buat_set(tmp_path, datetime(2026, 11, 1, 20), gpg=True)
    berkas, _ = cadangan.berkas_untuk_disalin(cadangan.daftar_set(tmp_path))
    cadangan.salin_keluar(berkas, cadangan.baca_tujuan("rclone:gdrive:rejonik"))
    teks = catatan.read_text()
    argumen = teks.split("ISI-DAFTAR:")[0].splitlines()
    assert argumen[:3] == ["copy", "--checksum", "--files-from"] and argumen[-1] == "gdrive:rejonik"
    assert Path(argumen[-2]) == tmp_path  # folder sumber
    isi_daftar = teks.split("ISI-DAFTAR:")[1].split()
    assert sorted(isi_daftar) == sorted([s.name + ".gpg", s.name + ".gpg.sha256"])  # hanya berkas terenkripsi


@hanya_posix
@pytest.mark.parametrize("program", ["rsync", "rclone"])
def test_salin_luar_gagal_dilaporkan_dan_program_tidak_ada_diberi_petunjuk(tmp_path, monkeypatch, program):
    _pasang_perekam(monkeypatch, tmp_path, program, kode=23)
    _buat_set(tmp_path, datetime(2026, 11, 1, 20), gpg=True)
    berkas, _ = cadangan.berkas_untuk_disalin(cadangan.daftar_set(tmp_path))
    with pytest.raises(cadangan.KesalahanCadangan, match=f"{program} gagal \\(kode 23\\)"):
        cadangan.salin_keluar(berkas, cadangan.baca_tujuan(f"{program}:host:/x"))
    monkeypatch.setenv(program.upper() + "_PATH", str(tmp_path / "tidak-ada"))
    monkeypatch.setenv("PATH", str(tmp_path / "kosong"))
    with pytest.raises(cadangan.KesalahanCadangan, match=f"{program} tidak ditemukan"):
        cadangan.salin_keluar(berkas, cadangan.baca_tujuan(f"{program}:host:/x"))


@butuh_gpg
@hanya_posix
def test_cadangkan_salin_luar_ujung_ke_ujung_terenkripsi_dan_berotasi(tmp_path, monkeypatch, mysqldump_tiruan, kunci_pemilik, capsys):
    luar = tmp_path / "disk-luar"
    luar.mkdir()
    monkeypatch.setenv("CADANGAN_KUNCI_PUBLIK", str(kunci_pemilik.publik))
    monkeypatch.setenv("CADANGAN_TUJUAN_LUAR", f"folder:{luar}")
    folder = tmp_path / "hasil"
    for i in range(12):  # 12 hari berturut-turut, persis seperti timer
        w = datetime(2026, 11, 1, 20) + timedelta(days=i)
        _bekukan(monkeypatch, w.year, w.month, w.day, 20)
        assert _cadangkan(folder, rotasi=True, enkripsi=True, salin_luar=True) == 0
    # lokal dirotasi: UTC 1-12 Nov = hari WIB 2-13 Nov, dua minggu ISO (45 dan 46) yang terbaru-nya sudah termasuk 7 harian, jadi tersisa 7
    # (UTC 6-12 Nov); disk luar hanya MENAMBAH, semuanya terenkripsi
    assert sorted(s.waktu.day for s in cadangan.daftar_set(folder)) == [6, 7, 8, 9, 10, 11, 12]
    assert len(list(luar.glob("*.sql.gpg"))) == 12 and len(list(luar.glob("*.sha256"))) == 12
    assert not list(luar.glob("*.sql")) and not [p for p in luar.iterdir() if p.name.endswith(cadangan.SUFIKS_PARSIAL)]
    assert all(cadangan.verifikasi_sha256(p).ok for p in luar.glob("*.sql.gpg"))
    terbaru = luar / "rejonik-20261112-200000.sql.gpg"
    assert b"Dump completed" in _dekripsi(kunci_pemilik, terbaru, tmp_path / "pulih.sql")  # salinan luar bisa dibuka pemilik
    keluar = capsys.readouterr().out
    assert "Salinan di luar server (folder)" in keluar and "Rotasi:" in keluar


@hanya_posix
def test_salin_luar_gagal_kode_1_tetapi_cadangan_lokal_dan_rotasi_tetap_berjalan(tmp_path, monkeypatch, mysqldump_tiruan, kunci_pemilik, capsys):
    if cadangan.cari_gpg() is None:
        pytest.skip("gpg belum terpasang")
    monkeypatch.setenv("CADANGAN_KUNCI_PUBLIK", str(kunci_pemilik.publik))
    monkeypatch.setenv("CADANGAN_TUJUAN_LUAR", f"folder:{tmp_path / 'disk-belum-terpasang'}")
    folder = tmp_path / "hasil"
    folder.mkdir()
    _bekukan(monkeypatch, 2026, 11, 21, 20)
    for i in range(40):
        _buat_set(folder, datetime(2026, 10, 1, 20) + timedelta(days=i))
    assert _cadangkan(folder, rotasi=True, enkripsi=True, salin_luar=True) == 1
    keluar = capsys.readouterr().out
    assert "Folder tujuan tidak ada" in keluar and "Rotasi:" in keluar
    assert (folder / "rejonik-20261121-200000.sql.gpg").is_file()  # enkripsi lokal selesai
    assert len(list(folder.glob("*.sql"))) < 41  # rotasi lokal tidak ikut tertahan oleh salinan luar


@hanya_posix
def test_salin_luar_tanpa_tujuan_gagal_jelas_dan_tidak_mengirim_apa_pun(tmp_path, monkeypatch, mysqldump_tiruan, kunci_pemilik, capsys):
    if cadangan.cari_gpg() is None:
        pytest.skip("gpg belum terpasang")
    monkeypatch.setenv("CADANGAN_KUNCI_PUBLIK", str(kunci_pemilik.publik))
    assert _cadangkan(tmp_path / "a", salin_luar=True) == 1
    assert "CADANGAN_TUJUAN_LUAR" in capsys.readouterr().out


# ================================================================ F. rotasi dan verifikasi lewat manage.py
@hanya_posix
def test_rotasi_cadangan_simulasi_dan_nyata_lewat_manage(tmp_path, monkeypatch, env_cadangan, capsys):
    _bekukan(monkeypatch, 2026, 11, 21, 20)
    (tmp_path / "hasil").mkdir()
    for i in range(40):
        _buat_set(tmp_path / "hasil", datetime(2026, 10, 12, 20) + timedelta(days=i))
    sebelum = _nama_di(tmp_path / "hasil")
    assert manage.perintah_rotasi_cadangan(argparse.Namespace(ke=str(tmp_path / "hasil"), simulasi=True)) == 0
    keluar = capsys.readouterr().out
    assert "SIMULASI" in keluar and "akan dihapus:" in keluar and _nama_di(tmp_path / "hasil") == sebelum
    assert manage.perintah_rotasi_cadangan(argparse.Namespace(ke=str(tmp_path / "hasil"), simulasi=False)) == 0
    assert len(_nama_di(tmp_path / "hasil")) < len(sebelum)
    assert "7 harian, 4 mingguan, 12 bulanan" in capsys.readouterr().out


# ================================================================ G. perbandingan jumlah baris (uji pemulihan)
def test_bandingkan_tabel_buku_harus_berada_di_antara_hitungan_sebelum_dan_sesudah_dump():
    acuan = {"penjualan": [10, 10], "penjualan_item": [25, 27], "orders": [8, 8], "users": [1, 1]}
    b = {x.tabel: x for x in cadangan.bandingkan(acuan, {"penjualan": 10, "penjualan_item": 26, "orders": 8, "users": 1})}
    assert b["penjualan"].status == "sama" and b["penjualan_item"].status == "dalam-rentang" and b["penjualan"].ketat
    assert cadangan.lulus(list(b.values()))
    for pulih in ({"penjualan": 9}, {"penjualan": 11}, {"penjualan_item": 24}, {"penjualan_item": 28}):
        data = {"penjualan": 10, "penjualan_item": 26, "orders": 8, "users": 1, **pulih}
        assert not cadangan.lulus(cadangan.bandingkan(acuan, data)), pulih


def test_bandingkan_tabel_hilang_selalu_gagal_dan_tabel_biasa_hanya_peringatan():
    acuan = {"penjualan": [3, 3], "orders": [8, 8]}
    assert not cadangan.lulus(cadangan.bandingkan(acuan, {"penjualan": 3}))  # tabel orders hilang
    assert not cadangan.lulus(cadangan.bandingkan(acuan, {"orders": 8}))  # tabel buku hilang
    sedikit_beda = cadangan.bandingkan(acuan, {"penjualan": 3, "orders": 6})  # pesanan boleh berubah saat dump
    assert [x.status for x in sedikit_beda] == ["sama", "beda"] and cadangan.lulus(sedikit_beda)
    assert not cadangan.lulus([])


def test_bandingkan_tabel_kunci_tampil_paling_atas():
    acuan = {"zzz": [1, 1], "orders": [1, 1], "penjualan_item": [1, 1], "penjualan": [1, 1], "aaa": [1, 1]}
    urutan = [x.tabel for x in cadangan.bandingkan(acuan, {t: 1 for t in acuan})]
    assert urutan == ["penjualan", "penjualan_item", "orders", "aaa", "zzz"]


def test_bandingkan_tanpa_manifest_memakai_database_hidup_dengan_syarat_lebih_lemah():
    hidup = {"penjualan": 10, "penjualan_item": 25, "orders": 8}
    ok = cadangan.bandingkan(None, {"penjualan": 7, "penjualan_item": 18, "orders": 5, "tabel_lama_yang_sudah_dihapus": 4}, hidup)
    assert cadangan.lulus(ok)  # cadangan lama: lebih sedikit dari yang hidup itu wajar
    assert not cadangan.lulus(cadangan.bandingkan(None, {"penjualan": 11, "penjualan_item": 25}, hidup))  # buku append-only tak mungkin lebih besar
    assert not cadangan.lulus(cadangan.bandingkan(None, {"penjualan": 0, "penjualan_item": 0}, hidup))  # kosong padahal yang hidup berisi
    assert cadangan.lulus(cadangan.bandingkan(None, {"penjualan": 0}, {"penjualan": 0}))  # sama-sama kosong
    assert cadangan.lulus(cadangan.bandingkan(None, {"orders": 99}, hidup)) is True  # tabel biasa tidak menggagalkan


def test_uji_pulih_menolak_dump_yang_bisa_mengenai_database_lain(tmp_path):
    for baris in ("USE rejonik;", "use `rejonik`;", "  CREATE DATABASE rejonik;", "DROP DATABASE rejonik;"):
        berkas = tmp_path / "rejonik-20261121-200000.sql"
        berkas.write_text(f"-- dump\n{baris}\nCREATE TABLE x (id int);\n-- Dump completed on 2026-11-21\n")
        assert cadangan.pindai_perintah_berbahaya(berkas) is not None
        with pytest.raises(cadangan.KesalahanCadangan, match="database lain"):  # ditolak SEBELUM menyentuh server mana pun
            cadangan.uji_pulih(berkas, url_sumber="x", url_server="mysql+pymysql://u:p@127.0.0.1:1/", nama_produksi="rejonik", klien_mysql="/bin/false", sambung={})
    aman = tmp_path / "aman.sql"
    aman.write_text("-- dump\nINSERT INTO t VALUES ('USE rejonik; DROP DATABASE x');\nCREATE TABLE `use_x` (id int);\n")
    assert cadangan.pindai_perintah_berbahaya(aman) is None


def test_riwayat_uji_pulih_dicatat_dan_berhasil_terakhir_tidak_hilang_saat_gagal(tmp_path, monkeypatch):
    berkas = tmp_path / "rejonik-20261121-200000.sql"
    _bekukan(monkeypatch, 2026, 11, 21, 10)
    cadangan.catat_uji_pulih(tmp_path, berkas, True)
    _bekukan(monkeypatch, 2027, 2, 1, 10)
    cadangan.catat_uji_pulih(tmp_path, berkas, False)
    data = cadangan.baca_uji_pulih(tmp_path)
    assert data["hasil"] == "gagal" and data["terakhir_berhasil_utc"] == "2026-11-21T10:00:00" and data["waktu_utc"] == "2027-02-01T10:00:00"
    assert cadangan.baca_uji_pulih(tmp_path / "tidak-ada") is None
    assert cadangan.daftar_set(tmp_path) == []  # berkas catatan tidak dianggap cadangan (dan tak tersentuh rotasi)


# ---- alur uji-pulih dengan klien mysql TIRUAN dan database sementara TIRUAN (jalan tanpa MySQL; yang ASLI ada di bagian I)
SKRIP_MYSQL = """#!/bin/sh
printf '%s\\n' "$@" > "__CATATAN__"
printf '%s\\n' "$MYSQL_PWD" > "__CATATAN__.sandi"
cat > "__CATATAN__.masukan"
exit __KODE__
"""


def _pasang_mysql_tiruan(monkeypatch, folder: Path, kode=0) -> Path:
    catatan = folder / "catatan-mysql"
    skrip = folder / "mysql-tiruan"
    skrip.write_text(SKRIP_MYSQL.replace("__CATATAN__", str(catatan)).replace("__KODE__", str(kode)), encoding="utf-8")
    skrip.chmod(skrip.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("MYSQL_PATH", str(skrip))
    return catatan


def _pasang_database_sementara_tiruan(monkeypatch, pulih: dict, hidup: dict | None = None) -> SimpleNamespace:
    """`database_sementara` dan `hitung_baris` tiruan: mencatat dibuat/dibuang dan mengembalikan hitungan yang ditentukan tes."""
    import contextlib

    catatan = SimpleNamespace(dibuat=[], dibuang=[], url_dihitung=[])

    @contextlib.contextmanager
    def sementara(url_server, nama_produksi):
        nama = "rejonik_0a1b2c3d_uji"
        catatan.dibuat.append((url_server, nama_produksi, nama))
        try:
            yield nama, "mysql+pymysql://u:p@127.0.0.1:3306/" + nama
        finally:
            catatan.dibuang.append(nama)

    def hitung(url):
        catatan.url_dihitung.append(url)
        return dict(pulih if url.endswith("_uji") else (hidup or {}))

    monkeypatch.setattr(cadangan, "database_sementara", sementara)
    monkeypatch.setattr(cadangan, "hitung_baris", hitung)
    return catatan


def _cadangan_dengan_manifest(folder: Path, tabel: dict, nama="rejonik-20261121-200000.sql") -> Path:
    folder.mkdir(exist_ok=True)
    berkas = folder / nama
    berkas.write_text("-- dump\nCREATE TABLE x (id int);\n-- Dump completed on 2026-11-21\n")
    cadangan.tambah_manifest(berkas, "rejonik", {t: v[0] for t, v in tabel.items()}, {t: v[1] for t, v in tabel.items()})
    cadangan.tulis_sha256(berkas)
    return berkas


@hanya_posix
def test_muat_sql_mengirim_dump_lewat_stdin_dan_sandi_lewat_mysql_pwd(tmp_path, monkeypatch):
    catatan = _pasang_mysql_tiruan(monkeypatch, tmp_path)
    berkas = tmp_path / "x.sql"
    berkas.write_text("CREATE TABLE a (id int);\n")
    monkeypatch.setenv("MYSQL_PWD", "sandi-lama-dari-lingkungan")
    cadangan.muat_sql(berkas, os.environ["MYSQL_PATH"], {"host": "127.0.0.1", "port": 3306, "user": "uji", "sandi": "p@ss"}, "rejonik_0a1b2c3d_uji")
    argumen = catatan.read_text().splitlines()
    assert argumen == ["--protocol=TCP", "-h", "127.0.0.1", "-P", "3306", "-u", "uji", "--default-character-set=utf8mb4", "rejonik_0a1b2c3d_uji"]
    assert (tmp_path / "catatan-mysql.sandi").read_text().strip() == "p@ss" and "p@ss" not in " ".join(argumen)
    assert (tmp_path / "catatan-mysql.masukan").read_text() == "CREATE TABLE a (id int);\n"


@hanya_posix
def test_muat_sql_gagal_dilaporkan_tanpa_menampilkan_sandi(tmp_path, monkeypatch):
    skrip = tmp_path / "mysql-gagal"
    skrip.write_text("#!/bin/sh\ncat > /dev/null\necho 'ERROR 1146 (42S02): Table x doesn not exist' >&2\nexit 1\n")
    skrip.chmod(0o755)
    berkas = tmp_path / "x.sql"
    berkas.write_text("x")
    with pytest.raises(cadangan.KesalahanCadangan, match="kode 1.*ERROR 1146"):
        cadangan.muat_sql(berkas, str(skrip), {"host": "h", "port": 1, "user": "u", "sandi": "rahasia-sekali"}, "rejonik_0a1b2c3d_uji")


@hanya_posix
def test_perintah_uji_pulih_alur_lengkap_dengan_acuan_dari_berkas(tmp_path, monkeypatch, env_cadangan, capsys):
    catatan_mysql = _pasang_mysql_tiruan(monkeypatch, tmp_path)
    tabel = {"penjualan": [10, 10], "penjualan_item": [25, 26], "orders": [8, 8], "users": [1, 1]}
    folder = tmp_path / "hasil"
    berkas = _cadangan_dengan_manifest(folder, tabel)
    db = _pasang_database_sementara_tiruan(monkeypatch, {"penjualan": 10, "penjualan_item": 26, "orders": 8, "users": 1})
    monkeypatch.setenv("UJI_PULIH_DATABASE_URL", "mysql+pymysql://rejonik_uji_pulih:sandi-uji@127.0.0.1:3306/")
    _bekukan(monkeypatch, 2026, 11, 21, 10)
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=None, ke=str(folder))) == 0
    keluar = capsys.readouterr().out
    assert "UJI PEMULIHAN BERHASIL" in keluar and "hitungan di dalam berkas cadangan" in keluar and "tidak lengkap" not in keluar
    assert re.search(r"penjualan\s+10\s+10\s+sama", keluar) and re.search(r"penjualan_item\s+25\.\.26\s+26\s+dalam rentang", keluar)
    assert keluar.index("penjualan ") < keluar.index("orders") and "wajib cocok" in keluar
    assert db.dibuat == [("mysql+pymysql://rejonik_uji_pulih:sandi-uji@127.0.0.1:3306/", "rejonik", "rejonik_0a1b2c3d_uji")] and db.dibuang == ["rejonik_0a1b2c3d_uji"]
    assert catatan_mysql.read_text().splitlines()[-1] == "rejonik_0a1b2c3d_uji" and (tmp_path / "catatan-mysql.sandi").read_text().strip() == "sandi-uji"
    assert "sandi-uji" not in keluar
    assert cadangan.baca_uji_pulih(folder)["hasil"] == "berhasil" and cadangan.baca_uji_pulih(folder)["berkas"] == berkas.name


@hanya_posix
def test_perintah_uji_pulih_gagal_bila_baris_buku_kurang_dan_database_sementara_tetap_dibuang(tmp_path, monkeypatch, env_cadangan, capsys):
    _pasang_mysql_tiruan(monkeypatch, tmp_path)
    folder = tmp_path / "hasil"
    _cadangan_dengan_manifest(folder, {"penjualan": [10, 10], "penjualan_item": [25, 25], "orders": [8, 8]})
    db = _pasang_database_sementara_tiruan(monkeypatch, {"penjualan": 9, "penjualan_item": 25, "orders": 3})  # 1 baris buku hilang; pesanan juga beda
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=None, ke=str(folder))) == 1
    keluar = capsys.readouterr().out
    assert "UJI PEMULIHAN GAGAL" in keluar
    penjualan = next(b for b in keluar.splitlines() if " penjualan " in b and "BERBEDA" in b)
    assert penjualan.startswith("[GAGAL]") and "wajib cocok" in penjualan
    pesanan = next(b for b in keluar.splitlines() if " orders " in b)
    assert pesanan.startswith("[ !! ]") and "boleh berubah" in pesanan  # tabel biasa: hanya peringatan
    assert db.dibuang == ["rejonik_0a1b2c3d_uji"] and cadangan.baca_uji_pulih(folder)["hasil"] == "gagal"


@hanya_posix
def test_perintah_uji_pulih_tabel_hilang_dan_pemuatan_gagal(tmp_path, monkeypatch, env_cadangan, capsys):
    _pasang_mysql_tiruan(monkeypatch, tmp_path)
    folder = tmp_path / "hasil"
    _cadangan_dengan_manifest(folder, {"penjualan": [10, 10], "penjualan_item": [25, 25]})
    _pasang_database_sementara_tiruan(monkeypatch, {"penjualan": 10})  # penjualan_item tidak ada setelah pemulihan
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=None, ke=str(folder))) == 1
    assert "TABEL HILANG" in capsys.readouterr().out
    _pasang_mysql_tiruan(monkeypatch, tmp_path, kode=1)  # klien mysql gagal memuat
    db = _pasang_database_sementara_tiruan(monkeypatch, {"penjualan": 10, "penjualan_item": 25})
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=None, ke=str(folder))) == 1
    assert "mysql gagal memuat cadangan" in capsys.readouterr().out and db.dibuang == ["rejonik_0a1b2c3d_uji"]


@hanya_posix
def test_perintah_uji_pulih_tanpa_hitungan_di_berkas_memakai_database_hidup_dan_menyatakannya(tmp_path, monkeypatch, env_cadangan, capsys):
    _pasang_mysql_tiruan(monkeypatch, tmp_path)
    folder = tmp_path / "hasil"
    folder.mkdir()
    lama = _buat_set(folder, datetime(2026, 11, 20, 20), isi="-- dump\nCREATE TABLE x (id int);\n-- Dump completed on 2026-11-20\n")
    _pasang_database_sementara_tiruan(monkeypatch, {"penjualan": 7, "penjualan_item": 18}, hidup={"penjualan": 10, "penjualan_item": 25})
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=str(lama), ke=str(folder))) == 0
    keluar = capsys.readouterr().out
    assert "LEBIH LEMAH" in keluar and "Tanpa hitungan di dalam berkas" in keluar and "UJI PEMULIHAN BERHASIL" in keluar
    _pasang_database_sementara_tiruan(monkeypatch, {"penjualan": 11, "penjualan_item": 25}, hidup={"penjualan": 10, "penjualan_item": 25})
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=str(lama), ke=str(folder))) == 1  # buku pulihan lebih besar dari yang hidup: mustahil


@hanya_posix
def test_perintah_uji_pulih_memilih_sql_polos_terbaru_dan_menolak_yang_rusak_atau_tidak_ada(tmp_path, monkeypatch, env_cadangan, capsys):
    _pasang_mysql_tiruan(monkeypatch, tmp_path)
    folder = tmp_path / "hasil"
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=None, ke=str(folder))) == 1  # folder belum ada
    assert "Tidak ada cadangan .sql" in capsys.readouterr().out
    folder.mkdir()
    _buat_set(folder, datetime(2026, 11, 20, 20), gpg=True)  # hanya yang terenkripsi
    for p in folder.glob("*.sql"):
        p.unlink()
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=None, ke=str(folder))) == 1
    assert "Yang ada hanya yang terenkripsi" in capsys.readouterr().out
    baru = _cadangan_dengan_manifest(folder, {"penjualan": [1, 1]}, nama="rejonik-20261121-200000.sql")
    db = _pasang_database_sementara_tiruan(monkeypatch, {"penjualan": 1})
    baru.write_bytes(baru.read_bytes()[:-5])  # terpotong sesudah checksum ditulis
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=None, ke=str(folder))) == 1
    assert "Checksum" in capsys.readouterr().out and db.dibuat == []  # database sementara bahkan tidak dibuat
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=str(folder / "tidak-ada.sql"), ke=str(folder))) == 1


@butuh_gpg
@hanya_posix
def test_perintah_uji_pulih_membuka_gpg_dengan_kunci_privat_dan_membuang_hasil_dekripsi(tmp_path, monkeypatch, env_cadangan, kunci_pemilik, capsys):
    _pasang_mysql_tiruan(monkeypatch, tmp_path)
    folder = tmp_path / "hasil"
    polos = _cadangan_dengan_manifest(folder, {"penjualan": [4, 4]})
    terenkripsi = cadangan.enkripsi(polos, cadangan.periksa_kunci_publik(kunci_pemilik.publik))
    polos.unlink()
    db = _pasang_database_sementara_tiruan(monkeypatch, {"penjualan": 4})
    monkeypatch.setenv("GNUPGHOME", kunci_pemilik.rumah)  # keyring pemilik (berisi kunci privat); server tidak punya
    sebelum = set(Path(tempfile.gettempdir()).glob("rejonik-uji-pulih-*"))
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=str(terenkripsi), ke=str(folder))) == 0
    keluar = capsys.readouterr().out
    assert "Cadangan terenkripsi berhasil dibuka" in keluar and "UJI PEMULIHAN BERHASIL" in keluar
    assert set(Path(tempfile.gettempdir()).glob("rejonik-uji-pulih-*")) == sebelum  # hasil dekripsi (data pelanggan) sudah dibuang
    assert "Dump completed" in (tmp_path / "catatan-mysql.masukan").read_text()  # yang dimuat adalah isi hasil dekripsi


@butuh_gpg
@hanya_posix
def test_perintah_uji_pulih_gpg_tanpa_kunci_privat_gagal_jelas(tmp_path, monkeypatch, env_cadangan, kunci_pemilik, capsys):
    """Di server (tanpa kunci privat) cadangan terenkripsi memang tidak bisa dibuka: itu sifat yang diinginkan."""
    _pasang_mysql_tiruan(monkeypatch, tmp_path)
    folder = tmp_path / "hasil"
    polos = _cadangan_dengan_manifest(folder, {"penjualan": [4, 4]})
    terenkripsi = cadangan.enkripsi(polos, cadangan.periksa_kunci_publik(kunci_pemilik.publik))
    kosong = tempfile.mkdtemp(prefix="rj-gpg-")
    monkeypatch.setenv("GNUPGHOME", kosong)  # keyring tanpa kunci privat
    try:
        assert manage.perintah_uji_pulih(argparse.Namespace(berkas=str(terenkripsi), ke=str(folder))) == 1
    finally:
        subprocess.run(["gpgconf", "--homedir", kosong, "--kill", "gpg-agent"], capture_output=True)
        shutil.rmtree(kosong, ignore_errors=True)
    assert "tidak bisa dibuka" in capsys.readouterr().out


# ================================================================ H. manage.py cek: bagian cadangan (hanya peringatan)
def _kumpulkan_cek(monkeypatch, tmp_path, **env):
    for k, v in env.items():
        monkeypatch.setenv(k, str(v))
    baris = []
    manage._periksa_cadangan(lambda ok, teks, peringatan=False: baris.append((ok, peringatan, teks)))
    return baris


def test_cek_menyarankan_semua_yang_belum_ada_sebagai_peringatan(tmp_path, monkeypatch, env_cadangan):
    baris = _kumpulkan_cek(monkeypatch, tmp_path, CADANGAN_DIR=tmp_path / "kosong", MYSQLDUMP_PATH=tmp_path / "tidak-ada")
    teks = "\n".join(t for _, _, t in baris)
    for kata in ("mysqldump tidak ditemukan", "CADANGAN_KUNCI_PUBLIK kosong", "CADANGAN_TUJUAN_LUAR kosong", "Belum ada cadangan", "Uji pemulihan belum pernah berhasil"):
        assert kata in teks, kata
    assert all(peringatan for ok, peringatan, _ in baris if not ok)  # tidak ada yang menggagalkan `cek`


@butuh_gpg
def test_cek_cadangan_baru_dan_uji_pulih_baru_tampil_ok(tmp_path, monkeypatch, env_cadangan, kunci_pemilik):
    folder = tmp_path / "hasil"
    folder.mkdir()
    _buat_set(folder, datetime(2026, 11, 21, 20))
    _bekukan(monkeypatch, 2026, 11, 1, 9)
    cadangan.catat_uji_pulih(folder, folder / "x.sql", True)
    _bekukan(monkeypatch, 2026, 11, 21, 21)
    baris = _kumpulkan_cek(monkeypatch, tmp_path, CADANGAN_DIR=folder, CADANGAN_KUNCI_PUBLIK=kunci_pemilik.publik, CADANGAN_TUJUAN_LUAR=f"folder:{tmp_path}", DATABASE_URL="mysql+pymysql://u:p@127.0.0.1:3399/rejonik")
    teks = {t.split(":")[0]: ok for ok, _, t in baris}
    assert teks["Kunci publik enkripsi cadangan"] and teks["Salinan di luar server diatur"]
    assert any(ok and t.startswith("Cadangan terakhir 1 jam lalu") for ok, _, t in baris)
    assert any(ok and "Uji pemulihan terakhir berhasil 20 hari lalu" in t for ok, _, t in baris)


def test_cek_memperingatkan_cadangan_basi_dan_uji_pulih_lewat_satu_kuartal(tmp_path, monkeypatch, env_cadangan):
    folder = tmp_path / "hasil"
    folder.mkdir()
    _buat_set(folder, datetime(2026, 11, 10, 20))
    _bekukan(monkeypatch, 2026, 8, 1, 9)
    cadangan.catat_uji_pulih(folder, folder / "x.sql", True)
    _bekukan(monkeypatch, 2026, 11, 21, 20)
    teks = "\n".join(t for ok, _, t in _kumpulkan_cek(monkeypatch, tmp_path, CADANGAN_DIR=folder, DATABASE_URL="mysql+pymysql://u:p@127.0.0.1:3399/rejonik") if not ok)
    assert "Cadangan terakhir sudah 11 hari lalu" in teks and "rejonik-cadangan" in teks
    assert "lebih dari satu kuartal" in teks


# ================================================================ I. MySQL asli: jumlah baris buku sesudah pemulihan
def _database_uji_sisa() -> set[str]:
    from sqlalchemy import text

    from app.database import engine

    with engine.connect() as k:
        return {r[0] for r in k.execute(text("SELECT schema_name FROM information_schema.schemata WHERE schema_name REGEXP '^rejonik_[0-9a-f]{8}_uji$'")).all()}


def _siapkan_buku(klien, admin, varian) -> tuple[int, int]:
    from test_buku_penjualan import buku, pesanan_terverifikasi

    pesanan_terverifikasi(klien, admin, varian["id"], jumlah=2)
    pesanan_terverifikasi(klien, admin, varian["id"], jumlah=3)
    baris = buku()
    return len(baris), sum(len(b["items"]) for b in baris)


@butuh_klien_mysql
def test_hitung_baris_sama_dengan_count_tiap_tabel(klien, admin, varian):
    from sqlalchemy import text

    from app.database import engine

    n_buku, n_item = _siapkan_buku(klien, admin, varian)
    hitungan = cadangan.hitung_baris(os.environ["DATABASE_URL"])
    assert hitungan["penjualan"] == n_buku == 2 and hitungan["penjualan_item"] == n_item
    assert {"penjualan", "penjualan_item", "mutasi_stok", "orders", "produk_varian"} <= set(hitungan)
    with engine.connect() as k:  # setiap tabel sama dengan COUNT(*) langsung
        for tabel, jumlah in hitungan.items():
            assert jumlah == k.execute(text(f"SELECT COUNT(*) FROM `{tabel}`")).scalar_one(), tabel


@butuh_klien_mysql
def test_cadangkan_mysqldump_asli_mencatat_jumlah_baris_buku_di_ekor_cadangan(monkeypatch, tmp_path, klien, admin, varian, env_cadangan):
    n_buku, n_item = _siapkan_buku(klien, admin, varian)
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    assert _cadangkan(tmp_path / "hasil") == 0
    berkas = next((tmp_path / "hasil").glob("*.sql"))
    manifest = cadangan.baca_manifest(berkas)
    assert manifest["tabel"]["penjualan"] == [n_buku, n_buku] and manifest["tabel"]["penjualan_item"] == [n_item, n_item]
    assert manifest["tabel"]["mutasi_stok"][0] == manifest["tabel"]["mutasi_stok"][1] > 0
    assert cadangan.verifikasi_sha256(berkas).ok


@butuh_klien_mysql
def test_uji_pulih_buku_penjualan_sama_dan_database_sementara_dihapus(monkeypatch, tmp_path, klien, admin, varian, env_cadangan, capsys):
    n_buku, n_item = _siapkan_buku(klien, admin, varian)
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    folder = tmp_path / "hasil"
    assert _cadangkan(folder) == 0
    sisa_sebelum = _database_uji_sisa()
    capsys.readouterr()
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=None, ke=str(folder))) == 0
    keluar = capsys.readouterr().out
    assert "UJI PEMULIHAN BERHASIL" in keluar and "hitungan di dalam berkas cadangan" in keluar
    assert re.search(rf"\bpenjualan\s+{n_buku}\s+{n_buku}\s+sama", keluar)  # baris buku: sama dengan yang dicatat saat cadangan dibuat
    assert re.search(rf"\bpenjualan_item\s+{n_item}\s+{n_item}\s+sama", keluar)
    assert re.search(r"\bmutasi_stok\s+\d+\s+\d+\s+sama", keluar)
    assert _database_uji_sisa() == sisa_sebelum  # database sementara sudah dihapus
    assert cadangan.baca_uji_pulih(folder)["hasil"] == "berhasil"


@butuh_klien_mysql
def test_uji_pulih_gagal_bila_buku_di_cadangan_kurang_dari_yang_dicatat(monkeypatch, tmp_path, klien, admin, varian, env_cadangan, capsys):
    """Simulasi cadangan yang kehilangan baris buku: hitungan yang tercatat 5, isi dump hanya 2."""
    n_buku, _ = _siapkan_buku(klien, admin, varian)
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    folder = tmp_path / "hasil"
    assert _cadangkan(folder) == 0
    berkas = next(folder.glob("*.sql"))
    teks = berkas.read_text(encoding="utf-8")
    assert f'"penjualan":[{n_buku},{n_buku}]' in teks
    berkas.write_text(teks.replace(f'"penjualan":[{n_buku},{n_buku}]', '"penjualan":[5,5]'), encoding="utf-8")
    cadangan.tulis_sha256(berkas)  # checksum cocok: yang dilanggar HANYA jumlah baris
    capsys.readouterr()
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=None, ke=str(folder))) == 1
    keluar = capsys.readouterr().out
    assert "UJI PEMULIHAN GAGAL" in keluar and "BERBEDA" in keluar
    assert cadangan.baca_uji_pulih(folder)["hasil"] == "gagal"


@butuh_klien_mysql
def test_uji_pulih_menolak_cadangan_rusak_sebelum_menyentuh_database(monkeypatch, tmp_path, klien, admin, varian, env_cadangan, capsys):
    _siapkan_buku(klien, admin, varian)
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    folder = tmp_path / "hasil"
    assert _cadangkan(folder) == 0
    berkas = next(folder.glob("*.sql"))
    berkas.write_bytes(berkas.read_bytes()[:-50])
    sisa = _database_uji_sisa()
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=None, ke=str(folder))) == 1
    assert "Checksum" in capsys.readouterr().out and _database_uji_sisa() == sisa


@butuh_klien_mysql
def test_uji_pulih_cadangan_lama_tanpa_hitungan_memakai_pembanding_yang_lebih_lemah(monkeypatch, tmp_path, klien, admin, varian, env_cadangan, capsys):
    n_buku, _ = _siapkan_buku(klien, admin, varian)
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    folder = tmp_path / "hasil"
    assert _cadangkan(folder) == 0
    berkas = next(folder.glob("*.sql"))
    isi = berkas.read_text(encoding="utf-8")
    berkas.write_text(isi[:isi.index(cadangan.PENANDA_JUMLAH)], encoding="utf-8")  # seolah dibuat sebelum P4
    cadangan.tulis_sha256(berkas)
    capsys.readouterr()
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=str(berkas), ke=str(folder))) == 0
    keluar = capsys.readouterr().out
    assert "LEBIH LEMAH" in keluar and "UJI PEMULIHAN BERHASIL" in keluar


@butuh_klien_mysql
@butuh_gpg
def test_uji_pulih_dari_cadangan_terenkripsi_dengan_kunci_privat_pemilik(monkeypatch, tmp_path, klien, admin, varian, env_cadangan, kunci_pemilik, capsys):
    """Seperti uji kuartalan di komputer pemilik: salinan luar (.gpg) dibuka dengan kunci privat lalu dipulihkan."""
    n_buku, _ = _siapkan_buku(klien, admin, varian)
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("CADANGAN_KUNCI_PUBLIK", str(kunci_pemilik.publik))
    folder = tmp_path / "hasil"
    assert _cadangkan(folder, enkripsi=True) == 0
    terenkripsi = next(folder.glob("*.sql.gpg"))
    monkeypatch.setenv("GNUPGHOME", kunci_pemilik.rumah)  # keyring pemilik (berisi kunci privat); server tidak punya
    capsys.readouterr()
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=str(terenkripsi), ke=str(folder))) == 0
    assert "UJI PEMULIHAN BERHASIL" in capsys.readouterr().out
    assert not [p for p in Path(tempfile.gettempdir()).glob("rejonik-uji-pulih-*") if (p / terenkripsi.name[:-4]).exists()]  # hasil dekripsi sudah dibuang


@butuh_klien_mysql
def test_uji_pulih_tanpa_hak_membuat_database_gagal_dengan_petunjuk_grant(monkeypatch, tmp_path, klien, admin, varian, env_cadangan, capsys):
    from sqlalchemy.engine import make_url

    _siapkan_buku(klien, admin, varian)
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    folder = tmp_path / "hasil"
    assert _cadangkan(folder) == 0
    url_salah = make_url(os.environ["TEST_DATABASE_URL"]).set(password="sandi-yang-salah").render_as_string(hide_password=False)
    monkeypatch.setenv("UJI_PULIH_DATABASE_URL", url_salah)
    capsys.readouterr()
    assert manage.perintah_uji_pulih(argparse.Namespace(berkas=None, ke=str(folder))) == 1
    keluar = capsys.readouterr().out
    assert "database sementara" in keluar and "GRANT" in keluar and "sandi-yang-salah" not in keluar


def test_manage_cek_menampilkan_bagian_cadangan_dan_tetap_berhasil(db_sementara, tmp_path):
    from test_perbaikan_lanjutan import _manage as jalankan

    assert jalankan(db_sementara, tmp_path, "siapkan").returncode == 0
    c = jalankan(db_sementara, tmp_path, "cek", CADANGAN_DIR=str(tmp_path / "kosong"))
    keluar = c.stdout + c.stderr
    assert "CADANGAN_KUNCI_PUBLIK kosong" in keluar and "Uji pemulihan belum pernah berhasil" in keluar, keluar
    for baris in keluar.splitlines():  # semua temuan cadangan berupa peringatan, tidak ada yang berstatus GAGAL
        if any(k in baris for k in ("CADANGAN_", "Belum ada cadangan", "Uji pemulihan", "mysqldump")):
            assert not baris.startswith("[GAGAL]"), baris


# ================================================================ J. berkas deploy, dokumen, dan kebersihan repo
def _isi(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _baris_unit(nama: str) -> list[str]:
    return [b.strip() for b in _isi(DEPLOY / nama).splitlines() if b.strip() and not b.strip().startswith("#")]


def test_unit_service_cadangan_oneshot_dengan_opsi_lengkap_dan_tanpa_rahasia():
    baris = _baris_unit("rejonik-cadangan.service")
    assert "Type=oneshot" in baris and "User=__USER__" in baris and "WorkingDirectory=__BACKEND__" in baris
    assert "ExecStart=__PYTHON__ __BACKEND__/manage.py cadangkan --rotasi --enkripsi --salin-luar" in baris
    assert "UMask=0077" in baris and "NoNewPrivileges=true" in baris
    assert not [b for b in baris if b.startswith(("Restart=", "EnvironmentFile=", "Environment=CADANGAN", "Environment=DATABASE"))]  # konfigurasi hanya di backend/.env
    assert {"User=__USER__", "WorkingDirectory=__BACKEND__"} <= set(_baris_unit("rejonik-backend.service"))


def test_unit_timer_cadangan_dalam_utc_persistent_dan_sesudah_tutup_hari():
    baris = _baris_unit("rejonik-cadangan.timer")
    assert "OnCalendar=*-*-* 20:00:00 UTC" in baris  # 03.00 WIB
    assert "Persistent=true" in baris and "WantedBy=timers.target" in baris
    jam = lambda nama: next(b for b in _baris_unit(nama) if b.startswith("OnCalendar=")).split()[1]  # noqa: E731
    assert jam("rejonik-tutup-hari.timer") < jam("rejonik-cadangan.timer")  # foto stok hari yang baru berakhir ikut tercadangkan


@pytest.mark.skipif(shutil.which("systemd-analyze") is None, reason="systemd-analyze tidak ada di mesin ini")
def test_jadwal_timer_cadangan_valid_menurut_systemd_dan_jatuh_pukul_03_wib():
    ekspresi = next(b.split("=", 1)[1] for b in _baris_unit("rejonik-cadangan.timer") if b.startswith("OnCalendar="))
    r = subprocess.run(["systemd-analyze", "calendar", ekspresi, "--iterations=3"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(re.findall(r"20:00:00 UTC", r.stdout)) >= 3


@pytest.mark.parametrize("unit", ["rejonik-cadangan.service", "rejonik-cadangan.timer"])
def test_unit_cadangan_tidak_menyisakan_tanda_dan_berakhir_baris_lf(unit):
    terisi = _isi(DEPLOY / unit).replace("__USER__", "pemilik").replace("__BACKEND__", "/srv/rejonik/backend").replace("__PYTHON__", "/srv/rejonik/.venv/bin/python")
    assert "__" not in terisi and "\r" not in terisi
    assert "*.timer    text eol=lf" in _isi(RAIZ / ".gitattributes")


def test_deploy_sh_memasang_timer_cadangan_dan_sintaksnya_benar():
    isi = _isi(DEPLOY / "deploy.sh")
    assert 'TIMER_CADANGAN="rejonik-cadangan"' in isi
    assert 'for unit in "$TIMER_CADANGAN.service" "$TIMER_CADANGAN.timer"' in isi
    assert 'systemctl enable "$TIMER_CADANGAN.timer"' in isi and 'systemctl restart "$TIMER_CADANGAN.timer"' in isi
    assert isi.index('systemctl enable "$TIMER_CADANGAN.timer"') > isi.index('systemctl enable "$TIMER_HARIAN.timer"')  # timer tutup-hari (P3) tetap terpasang
    assert isi.rindex("daemon-reload", 0, isi.index('systemctl enable "$TIMER_CADANGAN.timer"')) > isi.index('for unit in "$TIMER_CADANGAN.service"')  # unit baru dibaca dulu
    assert "CADANGAN_KUNCI_PUBLIK" in isi and "CADANGAN_TUJUAN_LUAR" in isi  # peringatan bila belum diisi
    assert '[ -f "/etc/systemd/system/$TIMER_CADANGAN.timer" ] || CADANGAN_BARU=1' in isi  # cadangan pertama hanya pada pemasangan pertama
    assert 'ls "$FOLDER_CADANGAN"/*.sql' in isi and "rotasi-cadangan --simulasi" in isi  # cadangan lama ada: tidak langsung merotasi, pratinjau dulu
    assert isi.index("rotasi-cadangan --simulasi") < isi.index('sudo systemctl start "$TIMER_CADANGAN.service"')
    assert "\r" not in isi
    if shutil.which("bash"):
        r = subprocess.run(["bash", "-n", str(DEPLOY / "deploy.sh")], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        r = subprocess.run(["bash", str(DEPLOY / "deploy.sh"), "--help"], capture_output=True, text=True)
        assert r.returncode == 0 and "--tanpa-nginx" in r.stdout and "rejonik-cadangan.timer" in r.stdout


def test_keamanan_md_memuat_prosedur_cadangan_enkripsi_salinan_luar_uji_pulih_dan_anonimisasi():
    isi = _isi(RAIZ / "docs" / "KEAMANAN.md")
    for kata in (
        "rejonik-cadangan.timer", "--rotasi", "7 harian, 4 mingguan, 12 bulanan", "sha256sum -c", "verifikasi-cadangan", "gpg", "kunci publik",
        "CADANGAN_KUNCI_PUBLIK", "CADANGAN_TUJUAN_LUAR", "rsync:", "rclone:", "folder:", "uji-pulih", "tiap kuartal", "UJI_PULIH_DATABASE_URL",
        "rejonik\\_%\\_uji", "600", "700",
    ):
        assert kata in isi, kata
    # butir 8: setelah memulihkan cadangan, pembersihan data pembeli harus dijalankan ulang (alatnya dari P17 dan P18)
    assert re.search(r"P17.*P18|P18.*P17", isi, re.S) and "dianonimkan" in isi and "dijalankan ulang" in isi


@pytest.mark.parametrize("berkas", ["backend/.env.example", "deploy/backend.env.example"])
def test_contoh_env_memuat_variabel_cadangan_tanpa_nilai_rahasia(berkas):
    isi = _isi(RAIZ / berkas)
    for nama in ("CADANGAN_KUNCI_PUBLIK", "CADANGAN_TUJUAN_LUAR", "UJI_PULIH_DATABASE_URL", "GPG_PATH"):
        assert re.search(rf"^{nama}=$", isi, re.M), nama  # ada, dan kosong
    assert "rejonik\\_%\\_uji" in isi


def test_gitignore_menutup_cadangan_terenkripsi_dan_kunci():
    isi = _isi(RAIZ / ".gitignore")
    for pola in ("backups/", "*.gpg", "*.sql.sha256", "*.uploads.tar.gz", "*.parsial", "secring.*"):
        assert pola in isi.splitlines(), pola


def test_tidak_ada_kunci_privat_atau_sandi_cadangan_di_repo():
    """Kunci dan sandi tidak boleh ada di repo: hanya nama variabel di contoh .env (kosong) yang boleh muncul."""
    for folder in ("backend", "deploy", "docs"):
        for p in (RAIZ / folder).rglob("*"):
            if not p.is_file() or p.suffix in (".pyc", ".png", ".jpg", ".gz", ".gpg") or "__pycache__" in p.parts or "tests" in p.parts:
                continue
            try:
                teks = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            assert "BEGIN PGP PRIVATE KEY" not in teks, p
            assert not re.search(r"^\s*CADANGAN_(KUNCI_PUBLIK|TUJUAN_LUAR)=\S", teks, re.M), p  # contoh selalu kosong


def test_tidak_ada_modul_aplikasi_web_yang_mengimpor_cadangan():
    """Cadangan dijalankan timer lewat manage.py, bukan di worker uvicorn (--workers 2)."""
    for p in (BACKEND / "app").rglob("*.py"):
        if p.name == "cadangan.py":
            continue
        teks = p.read_text(encoding="utf-8")
        assert not re.search(r"(from app import [^\n]*\bcadangan\b|import app\.cadangan|from app\.cadangan)", teks), p
