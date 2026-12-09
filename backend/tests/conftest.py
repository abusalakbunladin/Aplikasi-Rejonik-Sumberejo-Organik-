"""Fixture uji. Seluruh tes berjalan di MySQL (bukan SQLite): database yang sama jenisnya dengan production, sehingga
kunci baris (SELECT ... FOR UPDATE), tipe kolom (DOUBLE), migrasi Alembic, dan pengurutan berperilaku seperti sungguhan.

Database uji diberikan lewat TEST_DATABASE_URL, mis.
    mysql+pymysql://rejonik_uji:SANDI@127.0.0.1:3306/rejonik_uji
dan namanya WAJIB berakhiran _uji atau _test: seluruh isinya dihapus setiap sesi tes, jadi tes menolak berjalan di
database lain (mis. database 'rejonik' yang berisi data sungguhan). Cara menyiapkannya ada di backend/README-TES.md.
"""
import os
import tempfile
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy.engine import make_url

# backend/.env sungguhan (kunci rahasia dan konfigurasi lokal) tidak boleh memengaruhi tes.
os.environ["REJONIK_TANPA_DOTENV"] = "1"

PETUNJUK_DATABASE_UJI = (
    "Tes memakai MySQL. Siapkan database khusus tes (isinya DIHAPUS tiap sesi, jadi jangan pakai database sungguhan):\n"
    "    CREATE DATABASE rejonik_uji CHARACTER SET utf8mb4;\n"
    "    CREATE USER 'rejonik_uji'@'%' IDENTIFIED BY 'SANDI';\n"
    "    GRANT ALL PRIVILEGES ON `rejonik\\_%`.* TO 'rejonik_uji'@'%';\n"
    "lalu isi variabel lingkungan (nama database wajib berakhiran _uji atau _test):\n"
    "    TEST_DATABASE_URL=mysql+pymysql://rejonik_uji:SANDI@127.0.0.1:3306/rejonik_uji\n"
    "Rincian: backend/README-TES.md"
)


def _url_uji_valid() -> str:
    url = (os.getenv("TEST_DATABASE_URL") or "").strip()
    if not url:
        pytest.exit("TEST_DATABASE_URL belum diisi.\n" + PETUNJUK_DATABASE_UJI, returncode=2)
    try:
        u = make_url(url)
    except Exception:
        pytest.exit("TEST_DATABASE_URL bukan alamat database yang valid.\n" + PETUNJUK_DATABASE_UJI, returncode=2)
    if u.get_backend_name() not in ("mysql", "mariadb") or u.get_driver_name() != "pymysql":
        pytest.exit(f"TEST_DATABASE_URL harus mysql+pymysql://..., bukan '{u.drivername}'.\n" + PETUNJUK_DATABASE_UJI, returncode=2)
    if not (u.database or "").lower().endswith(("_uji", "_test")):
        pytest.exit(
            f"Nama database uji '{u.database}' tidak berakhiran _uji atau _test. Tes menghapus seluruh isi database ini, "
            "jadi menolak berjalan di database yang mungkin berisi data sungguhan.\n" + PETUNJUK_DATABASE_UJI,
            returncode=2,
        )
    return url


URL_UJI = _url_uji_valid()

_TMP = Path(tempfile.mkdtemp(prefix="rejonik-uji-"))
os.environ["DATABASE_URL"] = URL_UJI
os.environ["SECRET_KEY"] = "kunci-uji-" + "x" * 40
os.environ["ADMIN_WA_NUMBER"] = "6281234567890"
os.environ["UPLOAD_DIR"] = str(_TMP / "uploads")
os.environ["RATE_LIMIT_AKTIF"] = "false"
os.environ["CAPTCHA_AKTIF"] = "false"
os.environ["APP_ENV"] = "development"
for nama in ("MEDIA_BASE_URL", "ORDER_KEDALUWARSA_JAM", "ORDER_KEDALUWARSA_PEMBAYARAN_JAM", "ORDER_PENGINGAT_PEMBAYARAN_JAM", "RATE_LIMIT_ORDER_MAKS", "RATE_LIMIT_LOGIN_MAKS", "RATE_LIMIT_LACAK_MAKS", "RATE_LIMIT_CEK_MAKS", "RATE_LIMIT_KONTAK_MAKS", "RATE_LIMIT_CAPTCHA_MAKS", "CAPTCHA_BERLAKU_DETIK", "CAPTCHA_MIN_DETIK", "FRONTEND_DIST", "ISI_AWAL", "API_LAMA_AKTIF", "COOKIE_SECURE", "COOKIE_SAMESITE", "CADANGAN_DIR", "RETENSI_BULAN", "RETENSI_KEPUTUSAN_PEMILIK", "RETENSI_KONSULTAN_TERVERIFIKASI", "RETENSI_KONSULTAN_REFERENSI"):
    os.environ.pop(nama, None)
# Tes seed memakai produk contoh seperti dulu. Perilaku bawaan (mati) diuji di test_perbaikan_lanjutan.py.
os.environ["ISI_PRODUK_CONTOH"] = "true"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, event, text  # noqa: E402

from app import bootstrap, rate_limit, mutasi_stok  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import PERAN_ADMIN, PERAN_PEMILIK, Kategori, Produk, ProdukVarian, User  # noqa: E402
from app.security import get_password_hash  # noqa: E402

assert engine.dialect.name in ("mysql", "mariadb"), "tes hanya boleh memakai MySQL"
assert engine.url.database.lower().endswith(("_uji", "_test"))


@event.listens_for(engine, "connect")
def _batasi_tunggu_kunci(koneksi, _):
    """Kunci yang tersangkut (tes bocor transaksi) membuat tes gagal dalam detik, bukan menggantung sampai batas
    bawaan MySQL (metadata lock: 1 tahun)."""
    kursor = koneksi.cursor()
    kursor.execute("SET SESSION lock_wait_timeout = 20")
    kursor.execute("SET SESSION innodb_lock_wait_timeout = 20")
    kursor.close()


def hapus_semua_tabel(eng=engine):
    """Hapus SEMUA tabel di database yang ditunjuk `eng` (termasuk alembic_version)."""
    with eng.begin() as k:
        k.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        try:
            for (nama,) in k.execute(text("SHOW TABLES")).all():
                k.execute(text(f"DROP TABLE IF EXISTS `{nama}`"))
        finally:
            k.execute(text("SET FOREIGN_KEY_CHECKS = 1"))


@pytest.fixture(scope="session", autouse=True)
def skema_uji():
    """Skema dibuat SEKALI per sesi lewat migrasi Alembic yang sama dengan production (alembic upgrade head), bukan dari
    model. Jadi migrasi dari database kosong ikut teruji di setiap pemanggilan pytest."""
    hapus_semua_tabel()
    bootstrap.siapkan_database()
    yield


@pytest.fixture(autouse=True)
def db_bersih(skema_uji):
    """Kosongkan semua tabel data (alembic_version dibiarkan) dan setel ulang AUTO_INCREMENT sebelum tiap tes."""
    with engine.begin() as k:
        k.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        try:
            for tabel in reversed(Base.metadata.sorted_tables):
                k.execute(text(f"TRUNCATE TABLE `{tabel.name}`"))
        finally:
            k.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
    for pembatas in (rate_limit.batasi_order, rate_limit.batasi_login, rate_limit.batasi_lacak, rate_limit.batasi_cek, rate_limit.batasi_kontak, rate_limit.batasi_captcha):
        pembatas._catatan.clear()
    rate_limit.batasi_cek_telepon._catatan.clear()
    yield


@pytest.fixture()
def db_sementara():
    """Database MySQL kosong sementara di server yang sama (nama rejonik_<acak>_uji), dihapus setelah tes.

    Untuk tes yang membangun/menaikkan/menurunkan skema (migrasi, manage.py siapkan) tanpa mengganggu database
    uji bersama. Berisi: nama, url (lengkap dengan sandi, untuk DATABASE_URL proses lain), engine.
    """
    nama = f"rejonik_{uuid.uuid4().hex[:8]}_uji"
    try:
        with engine.begin() as k:
            k.execute(text(f"CREATE DATABASE `{nama}` CHARACTER SET utf8mb4"))
    except Exception as e:  # pragma: no cover - hanya bila hak akses pengguna uji kurang
        pytest.fail(
            "Tes ini membuat database sementara di server uji, tetapi pengguna di TEST_DATABASE_URL tidak boleh "
            "membuatnya. Beri hak pada semua database berawalan rejonik_:\n"
            "    GRANT ALL PRIVILEGES ON `rejonik\\_%`.* TO 'rejonik_uji'@'%';\n"
            f"Galat asli: {e}"
        )
    url = make_url(URL_UJI).set(database=nama).render_as_string(hide_password=False)
    eng = create_engine(url)
    try:
        yield SimpleNamespace(nama=nama, url=url, engine=eng)
    finally:
        eng.dispose()
        with engine.begin() as k:
            k.execute(text(f"DROP DATABASE IF EXISTS `{nama}`"))


@pytest.fixture()
def klien():
    """Klien untuk API: alamat relatif otomatis berawalan /api (mis. klien.get("/produk") -> GET /api/produk)."""
    return TestClient(app, base_url="http://testserver/api")


@pytest.fixture()
def situs():
    """Klien tanpa awalan, untuk alamat di luar API (halaman situs, berkas gambar di /api/uploads)."""
    return TestClient(app)


def _masuk(klien, username, sandi, peran):
    """Buat akun berperan `peran`, masuk, dan kembalikan header Authorization-nya."""
    with SessionLocal() as db:
        db.add(User(username=username, hashed_password=get_password_hash(sandi), peran=peran))
        db.commit()
    r = klien.post("/login", data={"username": username, "password": sandi})
    assert r.status_code == 200, r.text
    # Login juga memasang cookie sesi di klien ini. Kosongkan: tes memakai header Authorization secara eksplisit, jadi
    # tes "tanpa login -> 401" tidak boleh diam-diam terautentikasi oleh cookie. Alur cookie diuji terpisah.
    klien.cookies.clear()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def admin(klien):
    """Akun "admin" yang berperan PEMILIK (P16): satu-satunya akun pada instalasi biasa adalah pemilik, jadi tes lama yang memakai
    fixture ini tetap mewakili pemilik yang melakukan tindakannya. Untuk admin biasa (tanpa hak pemilik) pakai `admin_biasa`."""
    return _masuk(klien, "admin", "Rahasia#123", PERAN_PEMILIK)


@pytest.fixture()
def buat_akun(klien):
    """Pabrik akun tambahan: buat_akun("nama", "pemilik" | "admin") -> header Authorization-nya."""
    def _buat(username, peran, sandi="Rahasia#789"):
        return _masuk(klien, username, sandi, peran)
    return _buat


@pytest.fixture()
def admin_biasa(klien, admin):
    """Akun "staf" berperan ADMIN biasa. Bergantung pada `admin` supaya sistem selalu punya pemilik, seperti di dunia nyata."""
    return _masuk(klien, "staf", "Rahasia#456", PERAN_ADMIN)


@pytest.fixture()
def varian():
    """Produk 'Original' dengan satu varian 1 kg: Rp35.000, stok 50."""
    with SessionLocal() as db:
        kategori = Kategori(nama="Beras")
        db.add(kategori)
        db.flush()
        produk = Produk(nama="Original", kategori_id=kategori.id)
        db.add(produk)
        db.flush()
        v = ProdukVarian(produk_id=produk.id, berat=1.0, harga=35000)
        db.add(v)
        db.flush()
        mutasi_stok.ubah_stok(
            db, v.id, 50, "saldo_awal", rujukan_jenis="fixture", rujukan_id=v.id, oleh="tes",
        )
        db.commit()
        return {"produk_id": produk.id, "id": v.id}
