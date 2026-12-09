"""Cadangan terjadwal (P4): nama berstempel waktu, rotasi, checksum, enkripsi, salinan luar, dan uji pemulihan.

Modul ini dipakai oleh `manage.py cadangkan | verifikasi-cadangan | rotasi-cadangan | uji-pulih`. Aplikasi web TIDAK
mengimpornya (tugas terjadwal berjalan lewat timer systemd, bukan di worker uvicorn). Saat diimpor, modul ini hanya
membutuhkan pustaka standar; SQLAlchemy baru dimuat di dalam fungsi yang mengakses database.

Satu "cadangan" (SetCadangan) = semua berkas yang berbagi stempel waktu yang sama:

    rejonik-20261121-200003.sql                      dump MySQL (+ baris jumlah baris di ekornya, lihat bawah)
    rejonik-20261121-200003.sql.sha256               checksum (format `sha256sum -c`)
    rejonik-20261121-200003.uploads.tar.gz           foto unggahan (hanya bila ada foto)
    rejonik-20261121-200003.uploads.tar.gz.sha256
    rejonik-20261121-200003.sql.gpg                  salinan TERENKRIPSI (hanya bila kunci publik diatur)
    rejonik-20261121-200003.sql.gpg.sha256
    rejonik-20261121-200003.uploads.tar.gz.gpg(.sha256)

Stempel waktu = UTC (waktu.sekarang_utc()). Berkas lain di folder yang sama (log, catatan, berkas buatan Anda) tidak
dikenali polanya dan TIDAK PERNAH disentuh rotasi.

Pilihan enkripsi: gpg dengan kunci PUBLIK (lihat docs/KEAMANAN.md). Server hanya memegang kunci publik, jadi siapa pun
yang membobol server tidak bisa membuka cadangan lama yang sudah disalin keluar; kunci privatnya dipegang pemilik di luar
server. Tidak ada kunci atau sandi yang disimpan di repo atau di kode ini.

Jumlah baris untuk uji pemulihan: `cadangkan` menghitung COUNT(*) tiap tabel sebelum dan sesudah dump lalu menyisipkan
satu baris komentar SQL di ujung berkas .sql (`-- REJONIK-JUMLAH-BARIS {...}`), sehingga ikut ter-checksum dan ikut
terenkripsi. Tabel yang hanya bertambah (buku penjualan, snapshot stok, buku mutasi stok, rekap tutup bulan) wajib berada di antara hitungan sebelum dan
sesudah dump; itu bukti yang ketat tanpa harus menghentikan toko selama dump.
"""
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from app import waktu

HARIAN, MINGGUAN, BULANAN = 7, 4, 12  # rotasi: berapa harian, mingguan, dan bulanan yang dipertahankan

# Tabel yang HANYA BERTAMBAH (penjaga ORM before_update/before_delete): hitungan setelah pemulihan wajib berada di antara
# hitungan sebelum dan sesudah dump. Tabel lain hanya diberi peringatan, karena barisnya boleh berubah selama dump.
TABEL_HANYA_BERTAMBAH = ("penjualan", "penjualan_item", "snapshot_stok", "mutasi_stok", "rekap_bulanan", "penghapusan_data")
# Tabel yang ditampilkan paling atas pada laporan uji pemulihan.
TABEL_KUNCI = ("penjualan", "penjualan_item", "snapshot_stok", "mutasi_stok", "rekap_bulanan", "penghapusan_data", "orders", "order_items", "produk_varian", "users")
# captcha_terpakai tetap ikut dump MySQL standar (tidak ada daftar pengecualian tabel); isinya sementara dan tidak termasuk tabel bisnis yang hanya bertambah.

PENANDA_JUMLAH = "-- REJONIK-JUMLAH-BARIS "
BERKAS_UJI_PULIH = "uji-pulih-terakhir.json"
SUFIKS_PARSIAL = ".parsial"

# <db>-<YYYYMMDD>-<HHMMSS>.<sql|uploads.tar.gz>[.gpg][.sha256]
POLA_NAMA = re.compile(r"^(?P<db>.+)-(?P<tgl>\d{8})-(?P<jam>\d{6})(?P<sisa>\.(?:sql|uploads\.tar\.gz)(?:\.gpg)?(?:\.sha256)?)$")
POLA_SHA256 = re.compile(r"^(?P<hash>[0-9a-fA-F]{64})[ \t]+\*?(?P<nama>.+)$")


class KesalahanCadangan(Exception):
    """Galat yang pesannya aman ditampilkan apa adanya kepada pemilik (tanpa sandi atau kunci)."""


def tutupi_sandi(teks: str, *alamat: str) -> str:
    """Ganti sandi yang ada di alamat database (bentuk mentah dan bentuk ter-encode) dengan *** pada `teks`. Pesan galat driver
    jarang memuat sandi, tetapi pesan yang dicetak ke log timer tidak boleh bergantung pada \"jarang\"."""
    from urllib.parse import unquote, urlsplit

    for a in alamat:
        try:
            sandi = urlsplit(a or "").password
        except ValueError:
            sandi = None
        for bentuk in {sandi, unquote(sandi or "")}:
            if bentuk and len(bentuk) >= 4:
                teks = teks.replace(bentuk, "***")
    return teks


# ================================================================ nama dan daftar cadangan
def nama_dasar(nama_db: str, sekarang: datetime) -> str:
    return f"{nama_db}-{sekarang:%Y%m%d-%H%M%S}"


def nama_dasar_unik(folder: Path, nama_db: str, sekarang: datetime) -> str:
    """Nama dasar yang belum dipakai. Dua cadangan dalam detik yang sama (mis. waktu dibekukan di tes, atau cadangan
    sebelum migrasi tepat saat timer berbunyi) TIDAK boleh saling menimpa: bila bentrok, stempel dimajukan satu detik."""
    while True:
        dasar = nama_dasar(nama_db, sekarang)
        if not any((folder / (dasar + akhir)).exists() for akhir in (".sql", ".sql" + SUFIKS_PARSIAL, ".sql.gpg", ".sql.sha256")):
            return dasar
        sekarang += timedelta(seconds=1)


@dataclass(frozen=True)
class SetCadangan:
    db: str
    waktu: datetime  # dari stempel nama: UTC naif (cadangan sebelum P4: waktu lokal server, dibaca apa adanya)
    folder: Path
    berkas: tuple[Path, ...]  # data dan .sha256

    @property
    def dasar(self) -> str:
        return nama_dasar(self.db, self.waktu)

    @property
    def data(self) -> tuple[Path, ...]:
        return tuple(p for p in self.berkas if not p.name.endswith(".sha256"))

    @property
    def terenkripsi(self) -> tuple[Path, ...]:
        return tuple(p for p in self.data if p.name.endswith(".gpg"))

    @property
    def polos(self) -> tuple[Path, ...]:
        return tuple(p for p in self.data if not p.name.endswith(".gpg"))


def daftar_set(folder: Path, nama_db: str | None = None) -> list[SetCadangan]:
    """Semua cadangan di `folder` (hanya yang punya minimal satu berkas data), terbaru lebih dulu. `nama_db` membatasi ke
    satu database. Berkas berpola lain, berakhiran .parsial, atau berstempel tanggal mustahil diabaikan."""
    if not folder.is_dir():
        return []
    kelompok: dict[tuple[str, datetime], list[Path]] = {}
    for p in folder.iterdir():
        if not p.is_file():
            continue
        m = POLA_NAMA.match(p.name)
        if not m or (nama_db is not None and m["db"] != nama_db):
            continue
        try:
            w = datetime.strptime(m["tgl"] + m["jam"], "%Y%m%d%H%M%S")
        except ValueError:
            continue
        kelompok.setdefault((m["db"], w), []).append(p)
    hasil = []
    for (db, w), isi in kelompok.items():
        if any(not p.name.endswith(".sha256") for p in isi):
            hasil.append(SetCadangan(db=db, waktu=w, folder=folder, berkas=tuple(sorted(isi))))
    return sorted(hasil, key=lambda s: (s.waktu, s.db), reverse=True)


# ================================================================ izin berkas
@contextlib.contextmanager
def umask_ketat():
    """Berkas baru lahir 600 dan folder baru 700 (bukan 644/755 lalu diperketat belakangan)."""
    lama = os.umask(0o077)
    try:
        yield
    finally:
        os.umask(lama)


def amankan(path: Path) -> None:
    with contextlib.suppress(OSError):
        os.chmod(path, 0o600)


def siapkan_folder(folder: Path) -> None:
    """Buat folder cadangan (700) dan perketat bila folder itu milik kita. Folder milik pengguna lain tidak diubah."""
    folder.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        if hasattr(os, "getuid") and folder.stat().st_uid != os.getuid():
            return
        os.chmod(folder, 0o700)


# ================================================================ checksum
def hitung_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for potongan in iter(lambda: f.read(1024 * 1024), b""):
            h.update(potongan)
    return h.hexdigest()


def tulis_sha256(path: Path, hex_hash: str | None = None, *, nama_akhir: str | None = None) -> Path:
    """Tulis `<path>.sha256` berformat `sha256sum` (dua spasi), secara atomik, izin 600. `nama_akhir` dipakai bila berkasnya
    masih bernama sementara (.parsial) dan baru diganti namanya sesudah checksum-nya ada."""
    hex_hash = hex_hash or hitung_sha256(path)
    nama = nama_akhir or path.name
    tujuan = path.with_name(nama + ".sha256")
    sementara = tujuan.with_name(tujuan.name + SUFIKS_PARSIAL)
    sementara.write_text(f"{hex_hash}  {nama}\n", encoding="utf-8")
    amankan(sementara)
    os.replace(sementara, tujuan)
    return tujuan


@dataclass(frozen=True)
class HasilChecksum:
    berkas: Path
    status: str  # "cocok" | "rusak" | "tanpa-checksum" | "format-salah"
    rinci: str = ""
    sha256: str | None = None

    @property
    def ok(self) -> bool:
        return self.status == "cocok"


def verifikasi_sha256(path: Path) -> HasilChecksum:
    """Bandingkan isi `path` dengan `<path>.sha256`. Berkas hilang/terpotong/berubah satu bit pun = \"rusak\"."""
    sidecar = path.with_name(path.name + ".sha256")
    if not path.is_file():
        return HasilChecksum(path, "rusak", "berkas tidak ada")
    if not sidecar.is_file():
        return HasilChecksum(path, "tanpa-checksum", "tidak ada berkas .sha256 (cadangan sebelum P4, atau terhapus)")
    try:
        baris = next((b.strip() for b in sidecar.read_text(encoding="utf-8").splitlines() if b.strip()), "")
    except (OSError, UnicodeDecodeError) as e:
        return HasilChecksum(path, "format-salah", f"berkas .sha256 tidak terbaca ({e})")
    m = POLA_SHA256.match(baris)
    if not m:
        return HasilChecksum(path, "format-salah", "isi berkas .sha256 bukan format `sha256sum` (64 digit heksa + nama berkas)")
    try:
        sebenarnya = hitung_sha256(path)
    except OSError as e:
        return HasilChecksum(path, "rusak", f"berkas tidak terbaca ({e})")
    if sebenarnya.lower() != m["hash"].lower():
        return HasilChecksum(path, "rusak", "checksum TIDAK cocok: berkas rusak, terpotong, atau diubah", sebenarnya)
    return HasilChecksum(path, "cocok", "", sebenarnya)


def verifikasi_set(s: SetCadangan) -> list[HasilChecksum]:
    return [verifikasi_sha256(p) for p in s.data]


# ================================================================ rotasi (7 harian, 4 mingguan, 12 bulanan)
def pilih_rotasi(daftar: list[SetCadangan], harian: int = HARIAN, mingguan: int = MINGGUAN, bulanan: int = BULANAN) -> tuple[list[SetCadangan], list[SetCadangan]]:
    """Mana yang disimpan dan mana yang dihapus (fungsi murni; tidak menyentuh berkas).

    Seperti `restic forget --keep-daily/weekly/monthly`: untuk N hari terakhir YANG PUNYA cadangan, simpan yang terbaru
    di tiap hari; sama untuk N minggu ISO dan N bulan terakhir. Hari/minggu/bulan menurut kalender WIB (seperti seluruh
    laporan). Cadangan disimpan bila SALAH SATU aturan menyimpannya, jadi yang terbaru selalu aman dan jumlah maksimum
    adalah harian + mingguan + bulanan (23). Bila jumlah yang ada lebih sedikit, tidak ada yang dihapus."""
    if min(harian, mingguan, bulanan) < 1:
        raise KesalahanCadangan("Jumlah yang dipertahankan harus minimal 1 untuk harian, mingguan, dan bulanan.")
    urut = sorted(daftar, key=lambda s: (s.waktu, s.db), reverse=True)  # terbaru dulu
    simpan: set[SetCadangan] = set()

    def ambil(kunci, jumlah: int) -> None:
        terlihat: list = []
        for s in urut:
            k = kunci(waktu.ke_wib(s.waktu))
            if k in terlihat:  # yang lebih baru dalam wadah yang sama sudah diambil
                continue
            if len(terlihat) >= jumlah:
                break
            terlihat.append(k)
            simpan.add(s)

    ambil(lambda w: w.date(), harian)
    ambil(lambda w: tuple(w.isocalendar())[:2], mingguan)
    ambil(lambda w: (w.year, w.month), bulanan)
    return [s for s in urut if s in simpan], [s for s in urut if s not in simpan]


class RotasiDibatalkan(KesalahanCadangan):
    pass


@dataclass
class HasilRotasi:
    simpan: list[SetCadangan] = field(default_factory=list)
    hapus: list[SetCadangan] = field(default_factory=list)
    diabaikan_masa_depan: list[SetCadangan] = field(default_factory=list)
    sudah_dihapus: bool = False


def rotasi(folder: Path, nama_db: str, *, simulasi: bool = False, harian: int = HARIAN, mingguan: int = MINGGUAN, bulanan: int = BULANAN, sekarang: datetime | None = None) -> HasilRotasi:
    """Terapkan rotasi pada cadangan `nama_db` di `folder`.

    Aturan keselamatan (tidak bisa dilonggarkan lewat parameter):
    - Tidak ada yang dihapus sebelum cadangan TERBARU lolos checksum (setiap berkas datanya dibaca ulang dan harus cocok
      dengan .sha256-nya). Cadangan baru yang gagal/rusak berarti tidak ada penghapusan sama sekali.
    - Cadangan berstempel lebih dari sehari di depan jam server (jam pernah salah) tidak dihitung dan tidak dihapus.
    - Hanya berkas berpola cadangan milik `nama_db` yang bisa terhapus."""
    sekarang = sekarang or waktu.sekarang_utc()
    semua = daftar_set(folder, nama_db)
    hasil = HasilRotasi()
    hasil.diabaikan_masa_depan = [s for s in semua if s.waktu > sekarang + timedelta(days=1)]
    dihitung = [s for s in semua if s not in hasil.diabaikan_masa_depan]
    if not dihitung:
        return hasil
    terbaru = dihitung[0]
    gagal = [h for h in verifikasi_set(terbaru) if not h.ok]
    if gagal:
        rincian = "; ".join(f"{h.berkas.name}: {h.rinci or h.status}" for h in gagal)
        raise RotasiDibatalkan(f"Rotasi dibatalkan, tidak ada yang dihapus: cadangan terbaru ({terbaru.dasar}) belum lolos checksum ({rincian}).")
    hasil.simpan, hasil.hapus = pilih_rotasi(dihitung, harian, mingguan, bulanan)
    if not simulasi:
        for s in hasil.hapus:
            for p in s.berkas:
                with contextlib.suppress(FileNotFoundError):
                    p.unlink()
        hasil.sudah_dihapus = True
    return hasil


# ================================================================ jumlah baris (untuk uji pemulihan)
def hitung_baris(url: str) -> dict[str, int]:
    """COUNT(*) semua tabel di database `url`. Koneksi tersendiri yang singkat (tanpa pool); galat dilempar ke pemanggil."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.pool import NullPool

    eng = create_engine(url, poolclass=NullPool, connect_args={"connect_timeout": 10})
    try:
        with eng.connect() as k:
            tabel = [r[0] for r in k.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE' ORDER BY table_name")).all()]
            return {t: int(k.execute(text(f"SELECT COUNT(*) FROM `{t.replace('`', '')}`")).scalar_one()) for t in tabel}
    finally:
        eng.dispose()


def tambah_manifest(berkas_sql: Path, nama_db: str, sebelum: dict[str, int], sesudah: dict[str, int]) -> None:
    """Sisipkan hitungan baris sebagai komentar SQL di ujung dump (setelah baris `Dump completed`). Komentar tidak
    berpengaruh saat dump dimuat dengan klien mysql."""
    tabel = {t: [sebelum.get(t, 0), sesudah.get(t, 0)] for t in sorted(set(sebelum) | set(sesudah))}
    isi = {"versi": 1, "database": nama_db, "dicatat_utc": waktu.sekarang_utc().isoformat(), "tabel": tabel}
    with open(berkas_sql, "ab") as f:
        f.write(("\n" + PENANDA_JUMLAH + json.dumps(isi, separators=(",", ":"), sort_keys=True) + "\n").encode("utf-8"))


def baca_manifest(berkas_sql: Path) -> dict | None:
    """Baca hitungan baris dari ujung berkas .sql; None bila tidak ada (cadangan sebelum P4 atau database tak terjangkau)."""
    try:
        ukuran = berkas_sql.stat().st_size
        with open(berkas_sql, "rb") as f:
            f.seek(max(0, ukuran - 65536))
            ekor = f.read().decode("utf-8", errors="replace")
    except OSError:
        return None
    for baris in reversed(ekor.splitlines()):
        if baris.startswith(PENANDA_JUMLAH):
            try:
                data = json.loads(baris[len(PENANDA_JUMLAH):])
            except ValueError:
                return None
            return data if isinstance(data, dict) and isinstance(data.get("tabel"), dict) else None
    return None


# ================================================================ enkripsi (gpg, kunci publik)
def cari_gpg() -> str | None:
    khusus = os.getenv("GPG_PATH")
    if khusus:
        return khusus if Path(khusus).is_file() else None
    for nama in ("gpg", "gpg2"):
        ada = shutil.which(nama)
        if ada:
            return ada
    return None


PESAN_TANPA_GPG = "gpg tidak ditemukan. Ubuntu/Debian: sudo apt install gnupg   (atau isi GPG_PATH di backend/.env dengan alamat lengkap gpg)."


@contextlib.contextmanager
def rumah_gpg_sementara():
    """Folder rumah gpg baru (700) yang dibuang sesudahnya: tidak menyentuh ~/.gnupg dan tidak meninggalkan agen/keyring.
    Enkripsi dengan kunci publik dari berkas tidak butuh keyring, kunci privat, maupun gpg-agent."""
    folder = tempfile.mkdtemp(prefix="rejonik-gpg-")
    try:
        yield folder
    finally:
        shutil.rmtree(folder, ignore_errors=True)


@dataclass(frozen=True)
class KunciPublik:
    berkas: Path
    sidik_jari: str
    id_kunci: frozenset  # 16 digit heksa kunci utama dan subkunci yang bisa mengenkripsi

    @property
    def sidik_jari_rapi(self) -> str:
        return " ".join(self.sidik_jari[i:i + 4] for i in range(0, len(self.sidik_jari), 4))


def _jalankan_gpg(gpg: str, rumah: str, argumen: list[str], *, timeout: int = 600) -> subprocess.CompletedProcess:
    perintah = [gpg, "--batch", "--no-tty", "--homedir", rumah, *argumen]
    try:
        return subprocess.run(perintah, capture_output=True, text=True, timeout=timeout, env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired) as e:
        raise KesalahanCadangan(f"gpg tidak bisa dijalankan: {e}") from None


def periksa_kunci_publik(berkas: Path, gpg: str | None = None) -> KunciPublik:
    """Pastikan `berkas` berisi TEPAT satu kunci PUBLIK yang masih bisa mengenkripsi. Berkas yang memuat kunci PRIVAT
    ditolak: kunci privat tidak boleh ada di server, karena itulah yang membuka seluruh cadangan."""
    gpg = gpg or cari_gpg()
    if not gpg:
        raise KesalahanCadangan(PESAN_TANPA_GPG)
    if not berkas.is_file():
        raise KesalahanCadangan(f"Berkas kunci publik tidak ada: {berkas}")
    with rumah_gpg_sementara() as rumah:
        r = _jalankan_gpg(gpg, rumah, ["--show-keys", "--with-colons", "--fingerprint", "--fingerprint", str(berkas)], timeout=60)
    if r.returncode != 0:
        galat = (r.stderr or "").strip().splitlines()
        raise KesalahanCadangan(f"gpg tidak bisa membaca {berkas.name}: {galat[-1] if galat else 'berkas rusak?'}")
    catatan = [b.split(":") for b in r.stdout.splitlines()]
    if any(c[0] in ("sec", "ssb") for c in catatan):
        raise KesalahanCadangan(f"{berkas.name} memuat kunci PRIVAT. Jangan taruh kunci privat di server: ekspor hanya kunci publik (gpg --armor --export ID > kunci-publik.asc), lalu hapus berkas ini dari server.")
    utama = [c for c in catatan if c[0] == "pub"]
    if len(utama) != 1:
        raise KesalahanCadangan(f"{berkas.name} harus berisi tepat satu kunci publik (ditemukan {len(utama)}).")
    if utama[0][1] in ("e", "r", "d"):
        raise KesalahanCadangan(f"Kunci publik di {berkas.name} sudah {'kedaluwarsa' if utama[0][1] == 'e' else 'dicabut atau dinonaktifkan'}.")
    pantas = [c for c in catatan if c[0] in ("pub", "sub") and len(c) > 11 and "e" in c[11].lower() and c[1] not in ("e", "r", "d")]
    if not pantas:
        raise KesalahanCadangan(f"Kunci publik di {berkas.name} tidak punya (sub)kunci enkripsi yang berlaku.")
    sidik = next((c[9] for c in catatan if c[0] == "fpr"), "")
    return KunciPublik(berkas=berkas, sidik_jari=sidik.upper(), id_kunci=frozenset(c[4].upper() for c in pantas))


def enkripsi(sumber: Path, kunci: KunciPublik, gpg: str | None = None) -> Path:
    """`sumber` -> `sumber.gpg` (+ `.sha256`), tanpa meninggalkan berkas setengah jadi di nama akhir. Berkas yang dihasilkan
    diperiksa strukturnya (`gpg --list-packets`): harus berupa pesan OpenPGP yang ditujukan ke kunci publik tadi."""
    gpg = gpg or cari_gpg()
    if not gpg:
        raise KesalahanCadangan(PESAN_TANPA_GPG)
    tujuan = sumber.with_name(sumber.name + ".gpg")
    parsial = tujuan.with_name(tujuan.name + SUFIKS_PARSIAL)
    perintah = ["--yes", "--trust-model", "always", "--cipher-algo", "AES256"]
    if sumber.name.endswith(".gz"):
        perintah += ["-z", "0"]  # sudah terkompresi
    perintah += ["--recipient-file", str(kunci.berkas), "--encrypt", "--output", str(parsial), str(sumber)]
    try:
        with rumah_gpg_sementara() as rumah:
            r = _jalankan_gpg(gpg, rumah, perintah, timeout=3600)
            if r.returncode != 0 or not parsial.is_file():
                raise KesalahanCadangan(f"gpg gagal mengenkripsi {sumber.name}: {' | '.join((r.stderr or '').strip().splitlines()[-3:]) or 'tanpa pesan'}")
            amankan(parsial)
            p = _jalankan_gpg(gpg, rumah, ["--list-packets", str(parsial)], timeout=120)
            # Kode keluar --list-packets sengaja tidak dipakai: di rumah gpg kosong (tanpa kunci privat) gpg mengeluh "tidak bisa
            # mendekripsi" dan berkode non-nol padahal daftar penerimanya tercetak benar.
            id_penerima = {m.upper() for m in re.findall(r"keyid ([0-9A-Fa-f]{16})", p.stdout)}
            if not (id_penerima & kunci.id_kunci):
                raise KesalahanCadangan(f"Hasil enkripsi {sumber.name} tidak ditujukan ke kunci publik yang diatur (penerima: {sorted(id_penerima) or 'tidak ada'}); berkas dibuang.")
        tulis_sha256(parsial, nama_akhir=tujuan.name)  # checksum lebih dulu, nama akhir paling akhir
        os.replace(parsial, tujuan)
    except BaseException:
        with contextlib.suppress(OSError):
            parsial.unlink()
        raise
    return tujuan


def lengkapi_enkripsi(daftar: list[SetCadangan], kunci: KunciPublik, gpg: str | None = None) -> tuple[list[Path], list[str]]:
    """Enkripsi berkas polos yang belum punya padanan .gpg (catch-up bila run sebelumnya terhenti sebelum selesai). Hanya
    berkas yang checksum-nya cocok yang dienkripsi (tidak mengenkripsi berkas yang sudah rusak). Mengembalikan
    (berkas .gpg baru, daftar masalah)."""
    baru, masalah = [], []
    for s in daftar:
        for p in s.polos:
            if p.with_name(p.name + ".gpg").is_file():
                continue
            hasil = verifikasi_sha256(p)
            if not hasil.ok:
                if hasil.status != "tanpa-checksum":  # cadangan lama tanpa .sha256 dilewati tanpa ribut
                    masalah.append(f"{p.name}: tidak dienkripsi, {hasil.rinci}")
                continue
            try:
                baru.append(enkripsi(p, kunci, gpg))
            except KesalahanCadangan as e:
                masalah.append(str(e))
    return baru, masalah


# ================================================================ salinan di luar server
def berkas_untuk_disalin(daftar: list[SetCadangan]) -> tuple[list[Path], list[str]]:
    """Berkas terenkripsi (+ .sha256) yang boleh dikirim ke luar server. Hanya berkas yang checksum-nya cocok: cadangan rusak
    tidak boleh menggantikan salinan luar yang baik. Mengembalikan (berkas, masalah)."""
    berkas, masalah = [], []
    for s in daftar:
        for p in s.terenkripsi:
            h = verifikasi_sha256(p)
            if h.ok:
                berkas += [p, p.with_name(p.name + ".sha256")]
            else:
                masalah.append(f"{p.name}: tidak disalin keluar, {h.rinci or h.status}")
    return berkas, masalah


@dataclass(frozen=True)
class TujuanLuar:
    jenis: str  # "folder" | "rsync" | "rclone"
    alamat: str

    @property
    def gambaran(self) -> str:
        return f"{self.jenis}:{self.alamat}"


def baca_tujuan(nilai: str) -> TujuanLuar:
    """`CADANGAN_TUJUAN_LUAR`: `folder:/mnt/disk-luar/rejonik` | `rsync:pengguna@host:/jalur/rejonik` | `rclone:namaremote:folder`.
    Jalur absolut tanpa awalan dianggap `folder:`. Kredensial TIDAK ditulis di sini: kunci SSH ada di ~/.ssh milik pengguna
    layanan, konfigurasi rclone di rclone.conf miliknya."""
    nilai = (nilai or "").strip()
    if not nilai:
        raise KesalahanCadangan("CADANGAN_TUJUAN_LUAR kosong.")
    awalan, _, sisa = nilai.partition(":")
    if awalan.lower() in ("folder", "rsync", "rclone") and sisa.strip():
        jenis, alamat = awalan.lower(), sisa.strip()
    elif nilai.startswith("/") or re.match(r"^[A-Za-z]:[\\/]", nilai):
        jenis, alamat = "folder", nilai
    else:
        raise KesalahanCadangan("CADANGAN_TUJUAN_LUAR tidak dikenali. Bentuk yang sah: folder:/jalur/absolut | rsync:pengguna@host:/jalur | rclone:namaremote:folder")
    if alamat.startswith("-"):
        raise KesalahanCadangan("CADANGAN_TUJUAN_LUAR tidak boleh diawali tanda minus.")
    if jenis == "folder" and not (alamat.startswith("/") or re.match(r"^[A-Za-z]:[\\/]", alamat)):
        raise KesalahanCadangan("Tujuan folder harus berupa jalur absolut (mis. folder:/mnt/disk-luar/rejonik).")
    return TujuanLuar(jenis, alamat)


def _hanya_terenkripsi(berkas: list[Path]) -> None:
    """Penjaga terakhir: berkas polos (data pelanggan) tidak pernah boleh keluar dari server."""
    for p in berkas:
        if not (p.name.endswith(".gpg") or p.name.endswith(".gpg.sha256")):
            raise KesalahanCadangan(f"Ditolak: {p.name} bukan berkas terenkripsi (.gpg), jadi tidak disalin ke luar server.")


def salin_keluar(berkas: list[Path], tujuan: TujuanLuar, *, timeout: int = 3600) -> list[str]:
    """Salin berkas terenkripsi ke luar server (hanya MENAMBAH; tidak menghapus apa pun di tujuan). Idempoten: yang sudah
    ada dan identik dilewati, jadi salinan yang gagal kemarin ikut terkejar hari ini. Mengembalikan baris ringkasan."""
    berkas = sorted(berkas)
    _hanya_terenkripsi(berkas)
    if not berkas:
        return ["tidak ada berkas terenkripsi untuk disalin"]
    if tujuan.jenis == "folder":
        return _salin_folder(berkas, Path(tujuan.alamat))
    if tujuan.jenis == "rsync":
        return _salin_rsync(berkas, tujuan.alamat, timeout)
    return _salin_rclone(berkas, tujuan.alamat, timeout)


def _salin_folder(berkas: list[Path], tujuan: Path) -> list[str]:
    if not tujuan.is_dir():
        # Sengaja TIDAK dibuat: bila disk luar belum terpasang, membuat folder di sini akan diam-diam mengisi disk server
        # dan terlihat seperti salinan luar yang berhasil.
        raise KesalahanCadangan(f"Folder tujuan tidak ada: {tujuan}. Disk luar sudah terpasang (mount)? Buat dulu subfoldernya di disk itu.")
    disalin, dilewati = 0, 0
    for p in berkas:
        akhir = tujuan / p.name
        asal = hitung_sha256(p)
        try:
            if akhir.is_file() and akhir.stat().st_size == p.stat().st_size and hitung_sha256(akhir) == asal:
                dilewati += 1
                continue
            sementara = tujuan / ("." + p.name + SUFIKS_PARSIAL)
            shutil.copyfile(p, sementara)
            try:
                if hitung_sha256(sementara) != asal:
                    raise KesalahanCadangan(f"Salinan {p.name} di {tujuan} tidak sama dengan aslinya (checksum berbeda); salinan dibuang.")
                amankan(sementara)
                os.replace(sementara, akhir)
            except BaseException:
                with contextlib.suppress(OSError):
                    sementara.unlink()
                raise
            disalin += 1
        except OSError as e:
            raise KesalahanCadangan(f"Gagal menyalin {p.name} ke {tujuan}: {e}") from None
    return [f"{disalin} berkas disalin, {dilewati} sudah ada dan identik (checksum dicek ulang di tujuan)"]


def _jalankan_luar(perintah: list[str], timeout: int, nama: str) -> subprocess.CompletedProcess:
    try:
        r = subprocess.run(perintah, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise KesalahanCadangan(f"{nama} melewati batas waktu {timeout} detik.") from None
    except OSError as e:
        raise KesalahanCadangan(f"{nama} tidak bisa dijalankan: {e}") from None
    if r.returncode != 0:
        raise KesalahanCadangan(f"{nama} gagal (kode {r.returncode}): {' | '.join((r.stderr or r.stdout or '').strip().splitlines()[-3:]) or 'tanpa pesan'}")
    return r


def _cari_program(env: str, nama: str) -> str | None:
    khusus = os.getenv(env)
    if khusus:
        return khusus if Path(khusus).is_file() else None
    return shutil.which(nama)


def _salin_rsync(berkas: list[Path], alamat: str, timeout: int) -> list[str]:
    rsync = _cari_program("RSYNC_PATH", "rsync")
    if not rsync:
        raise KesalahanCadangan("rsync tidak ditemukan. Ubuntu/Debian: sudo apt install rsync")
    # BatchMode: tidak pernah menunggu ketikan sandi; kunci SSH dan known_hosts diambil dari ~/.ssh pengguna layanan.
    perintah = [rsync, "-a", "--partial", "--chmod=F600", "--timeout=120", "-e", "ssh -o BatchMode=yes", *map(str, berkas), alamat.rstrip("/") + "/"]
    _jalankan_luar(perintah, timeout, "rsync")
    return [f"{len(berkas)} berkas diserahkan ke rsync (rsync memeriksa integritas transfer; yang sudah identik dilewati)"]


def _salin_rclone(berkas: list[Path], alamat: str, timeout: int) -> list[str]:
    rclone = _cari_program("RCLONE_PATH", "rclone")
    if not rclone:
        raise KesalahanCadangan("rclone tidak ditemukan. Ubuntu/Debian: sudo apt install rclone (lalu atur remote dengan `rclone config`).")
    folder = berkas[0].parent
    with tempfile.TemporaryDirectory(prefix="rejonik-rclone-") as sementara:
        daftar = Path(sementara) / "berkas.txt"
        daftar.write_text("\n".join(p.name for p in berkas) + "\n", encoding="utf-8")
        _jalankan_luar([rclone, "copy", "--checksum", "--files-from", str(daftar), str(folder), alamat], timeout, "rclone")
    return [f"{len(berkas)} berkas diserahkan ke rclone (rclone membandingkan checksum; yang sudah identik dilewati)"]


# ================================================================ uji pemulihan
def _urut_tabel(nama: str) -> tuple:
    return (nama not in TABEL_KUNCI, TABEL_KUNCI.index(nama) if nama in TABEL_KUNCI else 0, nama)


@dataclass
class BarisBanding:
    tabel: str
    acuan_min: int | None
    acuan_maks: int | None
    pulih: int | None
    ketat: bool  # tabel yang hanya bertambah: ketidaksesuaian = GAGAL
    status: str  # "sama" | "dalam-rentang" | "beda" | "hilang"

    @property
    def ok(self) -> bool:
        return self.status in ("sama", "dalam-rentang")


def bandingkan(acuan: dict[str, list[int]] | None, pulih: dict[str, int], hidup: dict[str, int] | None = None) -> list[BarisBanding]:
    """Bandingkan jumlah baris hasil pemulihan dengan acuan.

    `acuan` = {tabel: [sebelum_dump, sesudah_dump]} dari berkas cadangan. Tabel yang hanya bertambah harus berada di
    antara keduanya (tepat sama bila tidak ada penjualan baru saat dump). Tabel yang barisnya boleh berubah (pesanan,
    varian, dsb.) di luar rentang hanya diberi peringatan, karena bisa saja berubah di tengah dump.

    Tanpa `acuan` (cadangan sebelum P4) dipakai `hidup` (database yang sedang berjalan): tabel yang hanya bertambah tidak
    boleh lebih BESAR dari yang hidup dan tidak boleh kosong bila yang hidup berisi. Ini bukti yang lebih lemah dan
    pemanggil wajib mengatakannya."""
    hasil: list[BarisBanding] = []
    if acuan is not None:
        for t in sorted(acuan, key=_urut_tabel):
            lo, hi = min(acuan[t]), max(acuan[t])
            if t not in pulih:
                status = "hilang"
            elif lo == hi == pulih[t]:
                status = "sama"
            elif lo <= pulih[t] <= hi:
                status = "dalam-rentang"
            else:
                status = "beda"
            hasil.append(BarisBanding(t, lo, hi, pulih.get(t), t in TABEL_HANYA_BERTAMBAH, status))
        return hasil
    hidup = hidup or {}
    for t in sorted(pulih, key=_urut_tabel):  # tabel yang baru ditambah migrasi sesudah cadangan dibuat memang tidak ada di sini
        h = hidup.get(t)
        if h is None:
            status = "dalam-rentang"
        elif pulih[t] == h:
            status = "sama"
        elif pulih[t] > h or (pulih[t] == 0 and t in TABEL_HANYA_BERTAMBAH):
            status = "beda"
        else:
            status = "dalam-rentang"
        hasil.append(BarisBanding(t, 0 if h is not None else None, h, pulih[t], t in TABEL_HANYA_BERTAMBAH, status))
    return hasil


def lulus(baris: list[BarisBanding]) -> bool:
    """Gagal bila ada tabel yang hilang, atau tabel yang hanya bertambah yang jumlahnya di luar acuan."""
    return bool(baris) and not any(b.status == "hilang" or (b.ketat and not b.ok) for b in baris)


POLA_BERBAHAYA = re.compile(rb"^\s*(USE\s|CREATE\s+DATABASE|DROP\s+DATABASE)", re.IGNORECASE)


def pindai_perintah_berbahaya(berkas_sql: Path) -> str | None:
    """Dump `mysqldump NAMA_DB` tidak memuat USE/CREATE DATABASE. Berkas yang memuatnya (mis. dibuat dengan --databases)
    bisa mengenai database LAIN, termasuk database produksi, saat dimuat; uji pemulihan menolaknya."""
    with open(berkas_sql, "rb") as f:
        for nomor, baris in enumerate(f, 1):
            if POLA_BERBAHAYA.match(baris):
                return f"baris {nomor}: {baris[:60].decode('utf-8', 'replace').strip()}"
    return None


@dataclass
class HasilUjiPulih:
    berkas: Path
    database_sementara: str = ""
    pembanding: str = ""  # "berkas cadangan" | "database yang berjalan (lebih lemah)"
    baris: list[BarisBanding] = field(default_factory=list)
    peringatan: list[str] = field(default_factory=list)
    lulus: bool = False


@contextlib.contextmanager
def database_sementara(url_server: str, nama_produksi: str):
    """Database kosong rejonik_<acak>_uji di server `url_server` (pola yang sama dengan fixture `db_sementara` di tes),
    dihapus lagi sesudahnya. Namanya dibuat di sini, bukan dari masukan siapa pun, dan tidak pernah sama dengan produksi.
    Berikan akun MySQL yang HANYA berhak atas `rejonik\\_%\\_uji` (docs/KEAMANAN.md), jadi database produksi
    mustahil tersentuh walau ada kesalahan."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import URL, make_url
    from sqlalchemy.pool import NullPool

    nama = f"rejonik_{uuid.uuid4().hex[:8]}_uji"
    if nama == nama_produksi:  # mustahil secara praktis; dijaga karena DROP DATABASE di bawah
        raise KesalahanCadangan("Nama database sementara bentrok dengan database produksi.")
    u = make_url(url_server)
    # URL.set(database=None) TIDAK menghapus nama database (nilai None diabaikan), jadi URL dibangun ulang tanpa database.
    eng = create_engine(URL.create(u.drivername, u.username, u.password, u.host, u.port, query=u.query), poolclass=NullPool, connect_args={"connect_timeout": 10})
    try:
        try:
            with eng.begin() as k:
                k.execute(text(f"CREATE DATABASE `{nama}` CHARACTER SET utf8mb4"))
        except Exception as e:
            raise KesalahanCadangan(
                "Tidak bisa membuat database sementara. Akun MySQL yang dipakai harus boleh membuat database berawalan rejonik_ "
                "(isi UJI_PULIH_DATABASE_URL dengan akun khusus, lihat docs/KEAMANAN.md):\n"
                "       GRANT ALL PRIVILEGES ON `rejonik\\_%\\_uji`.* TO 'rejonik_uji_pulih'@'localhost';\n"
                f"       Galat asli: {tutupi_sandi(str(e).splitlines()[0][:200], url_server)}"
            ) from None
        try:
            yield nama, u.set(database=nama).render_as_string(hide_password=False)
        finally:
            try:
                with eng.begin() as k:
                    k.execute(text(f"DROP DATABASE IF EXISTS `{nama}`"))
            except Exception as e:  # pragma: no cover - hanya bila MySQL mati di tengah uji
                print(f"[ !! ] Database sementara {nama} gagal dihapus ({tutupi_sandi(str(e).splitlines()[0][:120], url_server)}); hapus manual: DROP DATABASE `{nama}`;")
    finally:
        eng.dispose()


def muat_sql(berkas_sql: Path, klien_mysql: str, sambung: dict, nama_db: str, batas_detik: int = 3600) -> None:
    """Muat dump ke `nama_db` dengan klien mysql (sandi lewat MYSQL_PWD, bukan argumen)."""
    env = dict(os.environ)
    env.pop("MYSQL_PWD", None)
    if sambung["sandi"]:
        env["MYSQL_PWD"] = sambung["sandi"]
    perintah = [klien_mysql, "--protocol=TCP", "-h", sambung["host"], "-P", str(sambung["port"]), "-u", sambung["user"], "--default-character-set=utf8mb4", nama_db]
    try:
        with open(berkas_sql, "rb") as f:
            r = subprocess.run(perintah, stdin=f, env=env, capture_output=True, text=True, timeout=batas_detik)
    except subprocess.TimeoutExpired:
        raise KesalahanCadangan(f"Memuat cadangan melewati batas waktu {batas_detik} detik.") from None
    except OSError as e:
        raise KesalahanCadangan(f"Klien mysql tidak bisa dijalankan: {e}") from None
    if r.returncode != 0:
        raise KesalahanCadangan(f"mysql gagal memuat cadangan (kode {r.returncode}): {' | '.join((r.stderr or '').strip().splitlines()[:3]) or 'tanpa pesan'}")


def dekripsi_untuk_uji(berkas_gpg: Path, folder_sementara: Path, gpg: str | None = None) -> Path:
    """Buka `.gpg` dengan kunci PRIVAT di keyring pengguna yang menjalankan (gpg meminta sandi kunci di terminal bila perlu).
    Hasilnya ditaruh di folder sementara 700 milik pemanggil dan wajib dihapus pemanggil."""
    gpg = gpg or cari_gpg()
    if not gpg:
        raise KesalahanCadangan(PESAN_TANPA_GPG)
    keluar = folder_sementara / re.sub(r"\.gpg$", "", berkas_gpg.name)
    try:
        r = subprocess.run([gpg, "--yes", "--output", str(keluar), "--decrypt", str(berkas_gpg)], timeout=3600)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise KesalahanCadangan(f"gpg tidak bisa dijalankan: {e}") from None
    if r.returncode != 0 or not keluar.is_file():
        raise KesalahanCadangan("Cadangan terenkripsi tidak bisa dibuka. Kunci PRIVAT pasangan kunci publik di server harus ada di keyring gpg pengguna ini (di server memang tidak ada; jalankan di komputer pemilik).")
    amankan(keluar)
    return keluar


def uji_pulih(berkas_sql: Path, *, url_sumber: str, url_server: str, nama_produksi: str, klien_mysql: str, sambung: dict, batas_detik: int = 3600, cetak=print) -> HasilUjiPulih:
    """Pulihkan `berkas_sql` ke database sementara, hitung baris tiap tabel, bandingkan dengan acuan, lalu hapus database
    sementaranya. `url_sumber` = database yang berjalan (pembanding cadangan lama tanpa manifest). Galat nyata (berkas tak
    bisa dimuat, dsb.) dilempar sebagai KesalahanCadangan; ketidaksesuaian jumlah baris dikembalikan di hasil."""
    hasil = HasilUjiPulih(berkas=berkas_sql)
    bahaya = pindai_perintah_berbahaya(berkas_sql)
    if bahaya:
        raise KesalahanCadangan(f"Uji pemulihan ditolak: berkas memuat perintah yang bisa mengenai database lain ({bahaya}). Cadangan normal dibuat dengan `mysqldump NAMA_DB` tanpa --databases.")
    manifest = baca_manifest(berkas_sql)
    with database_sementara(url_server, nama_produksi) as (nama, url_sementara):
        hasil.database_sementara = nama
        cetak(f"       database sementara: {nama}")
        muat_sql(berkas_sql, klien_mysql, sambung, nama, batas_detik)
        pulih = hitung_baris(url_sementara)
    if not pulih:
        raise KesalahanCadangan("Cadangan berhasil dimuat tetapi tidak menghasilkan satu tabel pun (berkas kosong atau bukan dump database).")
    if manifest is not None:
        hasil.pembanding = "hitungan di dalam berkas cadangan (sebelum dan sesudah dump)"
        hasil.baris = bandingkan(manifest["tabel"], pulih)
    else:
        hasil.pembanding = "database yang sedang berjalan (LEBIH LEMAH: cadangan ini dibuat sebelum P4 atau hitungannya gagal dicatat)"
        try:
            hidup = hitung_baris(url_sumber)
        except Exception as e:
            raise KesalahanCadangan(f"Cadangan ini tidak membawa hitungan baris dan database yang berjalan tidak bisa dihubungi sebagai pembanding: {tutupi_sandi(str(e).splitlines()[0][:160], url_sumber)}") from None
        hasil.baris = bandingkan(None, pulih, hidup)
        hasil.peringatan.append("Tanpa hitungan di dalam berkas, uji ini hanya membuktikan bahwa cadangan bisa dimuat dan tidak berisi LEBIH banyak baris daripada database yang berjalan.")
    if not any(b.tabel in ("penjualan", "penjualan_item") for b in hasil.baris):
        hasil.peringatan.append("Tabel buku penjualan (penjualan, penjualan_item) tidak ada di cadangan ini, jadi buku penjualan tidak ikut dibuktikan.")
    if not any(b.tabel == "mutasi_stok" for b in hasil.baris):
        hasil.peringatan.append("Tabel buku mutasi stok (mutasi_stok) tidak ada di cadangan ini, jadi riwayat perubahan stok tidak ikut dibuktikan.")
    hasil.lulus = lulus(hasil.baris)
    return hasil


def catat_uji_pulih(folder: Path, berkas: Path, berhasil: bool) -> None:
    """Catat hasil uji terakhir di folder cadangan (dibaca `manage.py cek` untuk mengingatkan uji tiap kuartal)."""
    data = {"waktu_utc": waktu.sekarang_utc().isoformat(), "berkas": berkas.name, "hasil": "berhasil" if berhasil else "gagal"}
    lama = baca_uji_pulih(folder) or {}
    if not berhasil and lama.get("terakhir_berhasil_utc"):
        data["terakhir_berhasil_utc"] = lama["terakhir_berhasil_utc"]
    if berhasil:
        data["terakhir_berhasil_utc"] = data["waktu_utc"]
    sementara = folder / (BERKAS_UJI_PULIH + SUFIKS_PARSIAL)
    sementara.write_text(json.dumps(data, indent=1), encoding="utf-8")
    amankan(sementara)
    os.replace(sementara, folder / BERKAS_UJI_PULIH)


def baca_uji_pulih(folder: Path) -> dict | None:
    try:
        data = json.loads((folder / BERKAS_UJI_PULIH).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None
