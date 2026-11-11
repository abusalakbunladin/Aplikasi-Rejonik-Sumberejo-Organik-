import os
import tempfile
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy.engine import make_url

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
for nama in ("MEDIA_BASE_URL", "ORDER_KEDALUWARSA_JAM", "RATE_LIMIT_ORDER_MAKS", "RATE_LIMIT_LOGIN_MAKS", "RATE_LIMIT_LACAK_MAKS", "RATE_LIMIT_KONTAK_MAKS", "TURNSTILE_SITE_KEY", "TURNSTILE_SECRET_KEY", "FRONTEND_DIST", "ISI_AWAL"):
    os.environ.pop(nama, None)

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text

from app import bootstrap, rate_limit
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import Kategori, Produk, ProdukVarian, User
from app.security import get_password_hash

assert engine.dialect.name in ("mysql", "mariadb"), "tes hanya boleh memakai MySQL"
assert engine.url.database.lower().endswith(("_uji", "_test"))


@event.listens_for(engine, "connect")
def _batasi_tunggu_kunci(koneksi, _):
    kursor = koneksi.cursor()
    kursor.execute("SET SESSION lock_wait_timeout = 20")
    kursor.execute("SET SESSION innodb_lock_wait_timeout = 20")
    kursor.close()


def hapus_semua_tabel(eng=engine):
    with eng.begin() as k:
        k.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        try:
            for (nama,) in k.execute(text("SHOW TABLES")).all():
                k.execute(text(f"DROP TABLE IF EXISTS `{nama}`"))
        finally:
            k.execute(text("SET FOREIGN_KEY_CHECKS = 1"))


@pytest.fixture(scope="session", autouse=True)
def skema_uji():
    hapus_semua_tabel()
    bootstrap.siapkan_database()
    yield


@pytest.fixture(autouse=True)
def db_bersih(skema_uji):
    with engine.begin() as k:
        k.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        try:
            for tabel in reversed(Base.metadata.sorted_tables):
                k.execute(text(f"TRUNCATE TABLE `{tabel.name}`"))
        finally:
            k.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
    for pembatas in (rate_limit.batasi_order, rate_limit.batasi_login, rate_limit.batasi_lacak, rate_limit.batasi_kontak):
        pembatas._catatan.clear()
    yield


@pytest.fixture()
def db_sementara():
    nama = f"rejonik_{uuid.uuid4().hex[:8]}_uji"
    try:
        with engine.begin() as k:
            k.execute(text(f"CREATE DATABASE `{nama}` CHARACTER SET utf8mb4"))
    except Exception as e:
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
    return TestClient(app, base_url="http://testserver/api")


@pytest.fixture()
def situs():
    return TestClient(app)


@pytest.fixture()
def admin(klien):
    with SessionLocal() as db:
        db.add(User(username="admin", hashed_password=get_password_hash("Rahasia#123")))
        db.commit()
    r = klien.post("/login", data={"username": "admin", "password": "Rahasia#123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def varian():
    with SessionLocal() as db:
        kategori = Kategori(nama="Beras")
        db.add(kategori)
        db.flush()
        produk = Produk(nama="Original", kategori_id=kategori.id)
        db.add(produk)
        db.flush()
        v = ProdukVarian(produk_id=produk.id, berat=1.0, harga=35000, stok=50)
        db.add(v)
        db.commit()
        return {"produk_id": produk.id, "id": v.id}
