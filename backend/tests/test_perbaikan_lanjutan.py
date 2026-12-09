"""Perbaikan lanjutan: hapus pesanan kedaluwarsa, token pelacakan, alamat API lama, konten cadangan saat database mati,
produk contoh opsional, sesi cookie HttpOnly, penjagaan rahasia, migrasi berat yang tidak merusak data, dan cadangan
otomatis sebelum migrasi."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app import bootstrap, konten_skema, seed
from app.database import SessionLocal
from app.kedaluwarsa import batalkan_order_kedaluwarsa
from app.main import app
from app.models import KontenSitus, Order, OrderItem, Produk, ProdukVarian, User
from app.routers import konten as router_konten
from app.security import get_password_hash, sandi_admin_lemah
from app.storage import UPLOAD_DIR

BACKEND = Path(__file__).resolve().parents[1]
TELP = "081234567890"
ALAMAT = dict(provinsi="Jawa Timur", kota="Kabupaten Situbondo", kecamatan="Panji", kode_pos="68323", nama_jalan="Jl. Raya Sumberejo No. 10")
HEAD_LAMA = "e5b1c7a92d40"  # revisi sebelum migrasi berat DOUBLE dan kolom status pembayaran
SANDI = "Rahasia#123"


def badan(varian_id, jumlah=1, **ubah):
    data = dict(nama_pembeli="Budi Santoso", no_telepon=TELP, metode="kirim", items=[{"produk_varian_id": varian_id, "jumlah": jumlah}], **ALAMAT)
    data.update(ubah)
    return data


def stok(varian_id):
    with SessionLocal() as db:
        return db.get(ProdukVarian, varian_id).stok


def total_item_bawaan():
    return sum(len(b["item"]) for b in konten_skema.daftar_bagian())


# ---------------------------------------------------------------- admin menghapus pesanan (status apa pun)
def test_admin_hapus_pesanan_semua_status_dengan_stok_yang_benar(klien, varian, admin):
    awal = stok(varian["id"])

    def konfirmasi(oid, status):
        return klien.patch(f"/order/{oid}/konfirmasi", json={"status_konfirmasi": status, "ongkir": 0}, headers=admin)

    def bayar(oid):
        return klien.patch(f"/order/{oid}/pembayaran", json={"status_pembayaran": "dikonfirmasi"}, headers=admin)

    # menunggu: stok yang ditahan DIKEMBALIKAN
    menunggu = klien.post("/order", json=badan(varian["id"], 4)).json()
    assert stok(varian["id"]) == awal - 4
    r = klien.delete(f"/order/{menunggu['id']}", headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["status_sebelumnya"] == "menunggu" and r.json()["stok_dikembalikan"] is True
    assert stok(varian["id"]) == awal
    # pembeli yang masih menunggu: pelacakan kini 404 (frontend lalu mengembalikannya ke langkah 1)
    assert klien.get(f"/order/lacak/{menunggu['id']}", headers={"X-Token-Lacak": menunggu["token_lacak"]}).status_code == 404

    # dikonfirmasi (pembayaran terverifikasi) = penjualan: TIDAK bisa dihapus (409). Dikoreksi lewat Batalkan penjualan
    # (stok tidak dikembalikan secara bawaan); baru setelah itu pesanannya boleh dihapus tanpa mengubah stok.
    terjual = klien.post("/order", json=badan(varian["id"], 3)).json()
    assert konfirmasi(terjual["id"], "dikonfirmasi").status_code == 200
    assert bayar(terjual["id"]).status_code == 200
    r = klien.delete(f"/order/{terjual['id']}", headers=admin)
    assert r.status_code == 409 and "Batalkan penjualan" in r.json()["detail"]
    assert stok(varian["id"]) == awal - 3
    with SessionLocal() as db:
        assert db.get(Order, terjual["id"]) is not None
    r = klien.post(f"/order/{terjual['id']}/batalkan-penjualan", json={"alasan": "Pembeli membatalkan"}, headers=admin)
    assert r.status_code == 200, r.text
    r = klien.delete(f"/order/{terjual['id']}", headers=admin)
    assert r.status_code == 200 and r.json()["status_sebelumnya"] == "dibatalkan" and r.json()["stok_dikembalikan"] is False
    assert stok(varian["id"]) == awal - 3

    # ditolak: stok sudah dikembalikan saat ditolak, jadi tidak berubah lagi
    ditolak = klien.post("/order", json=badan(varian["id"], 2)).json()
    assert konfirmasi(ditolak["id"], "ditolak").status_code == 200
    assert stok(varian["id"]) == awal - 3
    r = klien.delete(f"/order/{ditolak['id']}", headers=admin)
    assert r.status_code == 200 and r.json()["stok_dikembalikan"] is False
    assert stok(varian["id"]) == awal - 3

    # kedaluwarsa: sama
    kedaluwarsa = klien.post("/order", json=badan(varian["id"], 5)).json()
    assert batalkan_order_kedaluwarsa(jam=-0.01) == 1
    assert stok(varian["id"]) == awal - 3
    r = klien.delete(f"/order/{kedaluwarsa['id']}", headers=admin)
    assert r.status_code == 200 and r.json()["status_sebelumnya"] == "kedaluwarsa" and r.json()["stok_dikembalikan"] is False
    assert stok(varian["id"]) == awal - 3

    with SessionLocal() as db:
        assert db.query(Order).count() == 0
        assert db.query(OrderItem).count() == 0  # item pesanan ikut terhapus
    assert klien.delete(f"/order/{menunggu['id']}").status_code == 401  # harus login
    assert klien.delete(f"/order/{menunggu['id']}", headers=admin).status_code == 404  # sudah tidak ada


def test_hapus_pesanan_menunggu_mengembalikan_stok_semua_varian(klien, varian, admin):
    with SessionLocal() as db:
        kedua = ProdukVarian(produk_id=varian["produk_id"], berat=2, harga=60000, stok=10)
        db.add(kedua)
        db.commit()
        id_kedua = kedua.id
    o = klien.post("/order", json=dict(badan(varian["id"], 3), items=[{"produk_varian_id": varian["id"], "jumlah": 3}, {"produk_varian_id": id_kedua, "jumlah": 2}])).json()
    assert (stok(varian["id"]), stok(id_kedua)) == (47, 8)
    assert klien.delete(f"/order/{o['id']}", headers=admin).status_code == 200
    assert (stok(varian["id"]), stok(id_kedua)) == (50, 10)


def test_hapus_massal_aturan_stok_dan_izin_dikonfirmasi(klien, varian, admin):
    awal = stok(varian["id"])

    def pesan(jumlah):
        return klien.post("/order", json=badan(varian["id"], jumlah)).json()

    def ubah(o, status):
        return klien.patch(f"/order/{o['id']}/konfirmasi", json={"status_konfirmasi": status, "ongkir": 0}, headers=admin)

    m1, m2, terjual, ditolak = pesan(2), pesan(3), pesan(1), pesan(4)
    assert ubah(terjual, "dikonfirmasi").status_code == 200 and ubah(ditolak, "ditolak").status_code == 200
    assert klien.patch(f"/order/{terjual['id']}/pembayaran", json={"status_pembayaran": "dikonfirmasi"}, headers=admin).status_code == 200
    assert stok(varian["id"]) == awal - 6  # 2 + 3 + 1 tertahan; yang ditolak sudah kembali

    ids = [m1["id"], m2["id"], terjual["id"], ditolak["id"], 999_999]
    r = klien.post("/order/hapus-massal", json={"ids": ids}, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json() == {"terhapus": 3, "dilewati_dikonfirmasi": 1, "tidak_ditemukan": 1, "stok_dikembalikan": 2, "per_status": {"menunggu": 2, "ditolak": 1}}
    assert stok(varian["id"]) == awal - 1  # stok yang ditahan pesanan menunggu kembali; yang terjual tetap terjual
    with SessionLocal() as db:
        assert db.query(Order).count() == 1 and db.get(Order, terjual["id"]) is not None  # dikonfirmasi dilewati tanpa izin

    # Opsi lama termasuk_dikonfirmasi sudah tidak didukung: penjualan terverifikasi tidak boleh dihapus (409, tidak ada yang berubah).
    r = klien.post("/order/hapus-massal", json={"ids": [terjual["id"]], "termasuk_dikonfirmasi": True}, headers=admin)
    assert r.status_code == 409, r.text
    assert stok(varian["id"]) == awal - 1
    with SessionLocal() as db:
        assert db.get(Order, terjual["id"]) is not None

    # Setelah penjualannya dibatalkan (tanpa mengembalikan stok), pesanannya boleh dihapus; jejaknya ada di buku penjualan.
    assert klien.post(f"/order/{terjual['id']}/batalkan-penjualan", json={"alasan": "Pembeli membatalkan"}, headers=admin).status_code == 200
    r = klien.post("/order/hapus-massal", json={"ids": [terjual["id"]]}, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["terhapus"] == 1 and r.json()["per_status"] == {"dibatalkan": 1} and r.json()["stok_dikembalikan"] == 0
    assert stok(varian["id"]) == awal - 1  # stok tidak berubah saat menghapus
    with SessionLocal() as db:
        assert db.query(Order).count() == 0 and db.query(OrderItem).count() == 0


def test_hapus_massal_validasi_dan_login(klien, admin):
    assert klien.post("/order/hapus-massal", json={"ids": [1]}).status_code == 401
    for salah in ({"ids": []}, {"ids": [0]}, {"ids": list(range(1, 502))}, {}, {"ids": ["a"]}):
        assert klien.post("/order/hapus-massal", json=salah, headers=admin).status_code == 422, salah


# ---------------------------------------------------------------- pelacakan pesanan butuh token rahasia
def test_lacak_butuh_token_rahasia(klien, varian, admin):
    o = klien.post("/order", json=badan(varian["id"])).json()
    token = o["token_lacak"]
    assert isinstance(token, str) and len(token) == 32
    url = f"/order/lacak/{o['id']}"
    ok = klien.get(url, headers={"X-Token-Lacak": token})
    assert ok.status_code == 200 and ok.json()["nama_pembeli"] == "Budi Santoso" and ok.json()["token_lacak"] is None
    # Cara lama (nomor pesanan berurutan + nomor HP) tidak cukup lagi, dan jawabannya sama dengan "tidak ada".
    assert klien.get(url, params={"no_telepon": TELP}).status_code == 404
    assert klien.get(url).status_code == 404
    assert klien.get(url, headers={"X-Token-Lacak": "0" * 32}).status_code == 404
    o2 = klien.post("/order", json=badan(varian["id"])).json()
    assert o2["token_lacak"] != token
    assert klien.get(f"/order/lacak/{o2['id']}", headers={"X-Token-Lacak": token}).status_code == 404  # token pesanan lain
    assert all("token_lacak" not in x for x in klien.get("/order", headers=admin).json())  # tidak bocor ke daftar admin


# ---------------------------------------------------------------- alamat API versi lama
def test_alamat_api_lama_masih_bekerja_untuk_klien_api(situs, varian):
    r = situs.get("/produk")  # tanpa /api, seperti Frontend/Postman versi lama
    assert r.status_code == 200 and r.json()[0]["nama"] == "Original"
    assert r.headers["deprecation"] == "true" and "/api/produk" in r.headers["link"]
    assert situs.get("/api/produk").headers.get("deprecation") is None
    assert situs.post("/login", data={"username": "x", "password": "y"}).status_code == 401
    assert situs.get("/order").status_code == 401  # alamat lama tetap terlindungi login


def test_alamat_api_lama_tidak_merusak_halaman_situs(situs):
    # /produk juga rute halaman. Peramban yang membuka halaman harus tetap mendapat situs, bukan JSON API.
    for kepala in ({"Accept": "text/html,application/xhtml+xml", "Sec-Fetch-Mode": "navigate"}, {"Accept": "text/html"}):
        r = situs.get("/produk", headers=kepala)
        assert "text/html" in r.headers["content-type"] and "deprecation" not in r.headers


def test_gambar_unggahan_lama_dan_dokumentasi_diarahkan(situs):
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    berkas = UPLOAD_DIR / "uji-api-lama.png"
    berkas.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16)
    try:
        r = situs.get("/uploads/uji-api-lama.png")
        assert r.status_code == 200 and r.content.startswith(b"\x89PNG") and r.headers["deprecation"] == "true"
    finally:
        berkas.unlink(missing_ok=True)
    for lama in ("/docs", "/redoc", "/openapi.json"):
        r = situs.get(lama, follow_redirects=False)
        assert r.status_code == 307 and r.headers["location"] == "/api" + lama


def test_alamat_api_lama_bisa_dimatikan(situs, monkeypatch):
    monkeypatch.setenv("API_LAMA_AKTIF", "false")
    assert "application/json" not in situs.get("/produk").headers.get("content-type", "")  # jatuh ke halaman situs
    assert situs.post("/login", data={"username": "x", "password": "y"}).status_code in (404, 405)


# ---------------------------------------------------------------- situs tetap tampil saat database mati
def test_konten_memakai_isi_bawaan_saat_database_mati(klien, monkeypatch):
    def rusak(db):
        raise OperationalError("SELECT ...", {}, Exception("MySQL server has gone away"))

    monkeypatch.setattr(router_konten, "_query_urut", rusak)
    r = klien.get("/konten")
    assert r.status_code == 200 and r.headers["x-konten-sumber"] == "bawaan"
    j = r.json()
    assert len(j) == total_item_bawaan() and all(x["id"] < 0 and x["aktif"] for x in j)
    hero = next(x for x in j if (x["halaman"], x["bagian"]) == ("home", "hero"))
    assert hero["judul"] == "Sumberejo Organik" and hero["gambar_url"].endswith("/brand-beras.webp")
    assert {x["halaman"] for x in klien.get("/konten", params={"halaman": "home"}).json()} == {"home"}


def test_konten_normal_tidak_membawa_penanda_bawaan(klien):
    seed.isi_awal()
    r = klien.get("/konten")
    assert r.status_code == 200 and "x-konten-sumber" not in r.headers and all(x["id"] > 0 for x in r.json())


# ---------------------------------------------------------------- isi awal: produk contoh hanya bila diminta
def test_produk_contoh_hanya_dibuat_bila_diminta(monkeypatch):
    monkeypatch.delenv("ISI_PRODUK_CONTOH", raising=False)
    hasil = seed.isi_awal()
    assert hasil["konten"] == total_item_bawaan() and hasil["produk"] == 0
    with SessionLocal() as db:
        assert db.query(Produk).count() == 0  # bawaan: tidak ada produk palsu di toko sungguhan
    monkeypatch.setenv("ISI_PRODUK_CONTOH", "true")
    banyak = len(konten_skema.katalog_bawaan()["produk"])
    assert seed.isi_awal()["produk"] == banyak
    with SessionLocal() as db:
        assert db.query(Produk).count() == banyak


def test_setel_ulang_bagian_mengembalikan_isi_bawaan():
    seed.isi_awal()
    with SessionLocal() as db:
        db.query(KontenSitus).filter(KontenSitus.halaman == "home", KontenSitus.bagian == "hero").one().judul = "Diubah admin"
        db.commit()
        assert seed.setel_ulang_bagian(db, "home", "hero") == 1
        with pytest.raises(ValueError):
            seed.setel_ulang_bagian(db, "home", "tidak-ada")
    with SessionLocal() as db:
        assert db.query(KontenSitus).filter(KontenSitus.halaman == "home", KontenSitus.bagian == "hero").one().judul == "Sumberejo Organik"


# ---------------------------------------------------------------- sesi admin lewat cookie HttpOnly
@pytest.fixture()
def akun_admin():
    with SessionLocal() as db:
        db.add(User(username="admin", hashed_password=get_password_hash(SANDI), peran="pemilik"))
        db.commit()


def _klien_api(skema="http"):
    return TestClient(app, base_url=f"{skema}://testserver/api")


def test_login_memasang_cookie_httponly_dan_sesi_terbaca(akun_admin):
    c = _klien_api()
    r = c.post("/login", data={"username": "admin", "password": SANDI})
    assert r.status_code == 200 and r.json()["access_token"]  # token di badan tetap ada untuk Postman/skrip
    kuki = r.headers["set-cookie"].lower()
    assert "rejonik_sesi=" in kuki and "httponly" in kuki and "samesite=strict" in kuki and "path=/api" in kuki
    assert "secure" not in kuki  # http biasa (mis. http://IP-SERVER): cookie Secure tidak akan tersimpan peramban
    assert c.get("/sesi").json() == {"username": "admin", "peran": "pemilik"}  # dari cookie, tanpa header Authorization; peran ditambahkan P16
    assert _klien_api().get("/sesi").status_code == 401


def test_sesi_admin_berlaku_6_jam(akun_admin):
    """Token JWT dan cookie sesi sama-sama berumur 6 jam sejak login."""
    from datetime import UTC, datetime

    import jwt

    from app.security import ALGORITHM, SECRET_KEY

    r = _klien_api().post("/login", data={"username": "admin", "password": SANDI})
    assert r.status_code == 200
    assert "max-age=21600" in r.headers["set-cookie"].lower()  # 6 x 3600 detik
    sisa = jwt.decode(r.json()["access_token"], SECRET_KEY, algorithms=[ALGORITHM])["exp"] - datetime.now(UTC).timestamp()
    assert 6 * 3600 - 120 < sisa <= 6 * 3600


def test_cookie_butuh_header_khusus_untuk_mengubah_data(akun_admin):
    c = _klien_api()
    c.post("/login", data={"username": "admin", "password": SANDI})
    assert c.post("/kategori", json={"nama": "Beras"}).status_code == 403  # cookie saja (mis. dikirim situs lain) ditolak
    r = c.post("/kategori", json={"nama": "Beras"}, headers={"X-Requested-With": "rejonik-admin"})
    assert r.status_code == 200, r.text


def test_logout_menghapus_cookie(akun_admin):
    c = _klien_api()
    c.post("/login", data={"username": "admin", "password": SANDI})
    assert c.get("/sesi").status_code == 200
    r = c.post("/logout")
    assert r.status_code == 200 and "rejonik_sesi" in r.headers["set-cookie"]
    assert c.get("/sesi").status_code == 401


def test_cookie_secure_mengikuti_https(akun_admin, monkeypatch):
    masuk = lambda skema: _klien_api(skema).post("/login", data={"username": "admin", "password": SANDI}).headers["set-cookie"].lower()  # noqa: E731
    assert "secure" in masuk("https")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    assert "secure" not in masuk("https")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    assert "secure" in masuk("http")


def test_header_authorization_tetap_dipakai_tanpa_cookie(klien, admin):
    assert klien.get("/sesi", headers=admin).json() == {"username": "admin", "peran": "pemilik"}  # peran ditambahkan P16


# ---------------------------------------------------------------- penjagaan rahasia
def _impor_security(**env):
    e = {**os.environ, "REJONIK_TANPA_DOTENV": "1", **env}
    return subprocess.run([sys.executable, "-c", "import app.security"], cwd=BACKEND, env=e, capture_output=True, text=True, timeout=120)


def test_kunci_contoh_ditolak_di_production_dan_hanya_diperingatkan_di_lokal():
    r = _impor_security(SECRET_KEY="rahasia123", APP_ENV="production")
    assert r.returncode != 0 and "SECRET_KEY" in r.stderr
    lokal = _impor_security(SECRET_KEY="rahasia123", APP_ENV="development")
    assert lokal.returncode == 0 and "mudah ditebak" in lokal.stderr
    assert _impor_security(SECRET_KEY="k" * 40 + "z", APP_ENV="production").returncode == 0


def test_sandi_admin_lemah_dikenali():
    assert all(sandi_admin_lemah(s) for s in ("admin123", "Admin123", "pendek", "", "password"))
    assert not sandi_admin_lemah("Kx9-vR2pLq7Ws")


def test_berkas_env_salah_nama_terdeteksi(tmp_path):
    for nama in ("env", "a.env", "backend.env", ".env.bak", ".env", ".env.example", "backend.env.example", "catatan.txt", "environment.py"):
        (tmp_path / nama).write_text("X=1")
    (tmp_path / "env2").mkdir()
    assert [p.name for p in bootstrap.berkas_env_nyasar([tmp_path, tmp_path / "tidak-ada"])] == [".env.bak", "a.env", "backend.env", "env"]


# ---------------------------------------------------------------- migrasi berat dan cadangan otomatis (database sementara)
def _env_proses(db, tmp_path, **env):
    e = {k: v for k, v in os.environ.items() if k not in ("DATABASE_URL", "TEST_DATABASE_URL")}
    e.update(
        DATABASE_URL=db.url, REJONIK_TANPA_DOTENV="1", SECRET_KEY="kunci-uji-" + "x" * 40, APP_ENV="development",
        UPLOAD_DIR=str(tmp_path / "uploads"), RATE_LIMIT_AKTIF="false", CAPTCHA_AKTIF="false",
    )
    e.update(env)
    return e


def _manage(db, tmp_path, *perintah, **env):
    return subprocess.run([sys.executable, "manage.py", *perintah], cwd=BACKEND, env=_env_proses(db, tmp_path, **env), capture_output=True, text=True, timeout=240)


def _alembic(db, tmp_path, *argumen):
    r = subprocess.run([sys.executable, "-m", "alembic", "-c", "alembic.ini", *argumen], cwd=BACKEND, env=_env_proses(db, tmp_path), capture_output=True, text=True, timeout=240)
    assert r.returncode == 0, f"alembic {' '.join(argumen)} gagal:\n{r.stdout}\n{r.stderr}"


def _versi(db) -> str:
    with db.engine.connect() as k:
        return k.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


def _head() -> str:
    return ScriptDirectory.from_config(bootstrap._konfigurasi_alembic()).get_current_head()


def _isi_versi_lama(db, tmp_path):
    _alembic(db, tmp_path, "upgrade", HEAD_LAMA)
    with db.engine.begin() as k:
        k.execute(text("INSERT INTO kategori(nama) VALUES ('Beras')"))


def test_migrasi_berat_tidak_menghilangkan_digit_asli(db_sementara, tmp_path):
    _alembic(db_sementara, tmp_path, "upgrade", HEAD_LAMA)
    with db_sementara.engine.begin() as k:
        for sql in (
            "INSERT INTO kategori(nama) VALUES ('Beras')",
            "INSERT INTO produk(nama, kategori_id) VALUES ('Original', 1)",
            "INSERT INTO produk_varian(produk_id, berat, harga, stok) VALUES (1, 0.1234, 5000, 10), (1, 1.23456, 50000, 10), (1, 2.2, 1000, 10)",
        ):
            k.execute(text(sql))
    _alembic(db_sementara, tmp_path, "upgrade", "head")
    with db_sementara.engine.connect() as k:
        # Dulu semuanya dibulatkan paksa ke 3 desimal (0,123 / 1,235). Kini hanya derau FLOAT yang dirapikan.
        assert [r[0] for r in k.execute(text("SELECT berat FROM produk_varian ORDER BY id")).all()] == [0.1234, 1.23456, 2.2]


def test_manage_siapkan_membatalkan_migrasi_bila_cadangan_gagal(db_sementara, tmp_path):
    _isi_versi_lama(db_sementara, tmp_path)
    kosong = tmp_path / "kosong"
    kosong.mkdir()
    r = _manage(db_sementara, tmp_path, "siapkan", PATH=str(kosong), MYSQLDUMP_PATH=str(kosong / "mysqldump"))  # mysqldump tidak ada
    keluaran = r.stdout + r.stderr
    assert r.returncode == 1 and "DIBATALKAN" in keluaran, keluaran
    assert _versi(db_sementara) == HEAD_LAMA  # database tidak diubah sama sekali
    ok = _manage(db_sementara, tmp_path, "siapkan", "--tanpa-cadangan", PATH=str(kosong))
    assert ok.returncode == 0, ok.stdout + ok.stderr
    assert "TANPA cadangan" in ok.stdout and _versi(db_sementara) == _head()


@pytest.mark.skipif(shutil.which("mysqldump") is None, reason="mysqldump belum terpasang")
def test_manage_siapkan_mencadangkan_otomatis_sebelum_migrasi(db_sementara, tmp_path):
    _isi_versi_lama(db_sementara, tmp_path)
    cadangan = tmp_path / "cadangan"
    r = _manage(db_sementara, tmp_path, "siapkan", CADANGAN_DIR=str(cadangan))
    assert r.returncode == 0, r.stdout + r.stderr
    assert list(cadangan.glob("*.sql")), "cadangan otomatis tidak dibuat sebelum migrasi"
    assert _versi(db_sementara) == _head()


def test_manage_menolak_sandi_admin_lemah_di_production(db_sementara, tmp_path):
    r = _manage(db_sementara, tmp_path, "siapkan", APP_ENV="production", ADMIN_USERNAME="pemilik", ADMIN_PASSWORD="admin123")
    assert r.returncode == 1 and "terlalu lemah" in r.stdout + r.stderr, r.stdout + r.stderr
    with db_sementara.engine.connect() as k:
        assert k.execute(text("SELECT COUNT(*) FROM users")).scalar_one() == 0
    ok = _manage(db_sementara, tmp_path, "siapkan", APP_ENV="production", ADMIN_USERNAME="pemilik", ADMIN_PASSWORD="Kx9-vR2pLq7Ws-banget")
    assert ok.returncode == 0, ok.stdout + ok.stderr


def test_manage_cek_memperingatkan_rahasia_lemah_dan_cors_keliru(db_sementara, tmp_path):
    assert _manage(db_sementara, tmp_path, "siapkan").returncode == 0
    c = _manage(db_sementara, tmp_path, "cek", SECRET_KEY="rahasia123", ADMIN_PASSWORD="admin123", CORS_ORIGINS="http://localhost:3306,http://127.0.0.1:8000")
    keluaran = c.stdout + c.stderr
    assert "SECRET_KEY lemah" in keluaran and "ADMIN_PASSWORD lemah" in keluaran and "port 3306" in keluaran, keluaran
    assert c.returncode == 0  # di luar production semuanya peringatan, bukan kegagalan


def test_manage_konten_bawaan_daftar_dan_timpa(db_sementara, tmp_path):
    assert _manage(db_sementara, tmp_path, "siapkan").returncode == 0
    d = _manage(db_sementara, tmp_path, "konten-bawaan", "--daftar")
    assert d.returncode == 0 and "home/hero" in d.stdout
    tanpa_ya = _manage(db_sementara, tmp_path, "konten-bawaan", "--timpa", "home/hero")
    assert tanpa_ya.returncode == 1 and "--ya" in tanpa_ya.stdout
    with db_sementara.engine.begin() as k:
        k.execute(text("UPDATE konten_situs SET judul = 'Diubah' WHERE halaman = 'home' AND bagian = 'hero'"))
    assert _manage(db_sementara, tmp_path, "konten-bawaan", "--timpa", "home/hero", "--ya").returncode == 0
    with db_sementara.engine.connect() as k:
        assert k.execute(text("SELECT judul FROM konten_situs WHERE halaman = 'home' AND bagian = 'hero'")).scalar_one() == "Sumberejo Organik"
    assert _manage(db_sementara, tmp_path, "konten-bawaan", "--timpa", "home/tidak-ada", "--ya").returncode == 1


def test_cari_dump_menghormati_mysqldump_path(tmp_path, monkeypatch):
    import importlib.util

    spesifikasi = importlib.util.spec_from_file_location("manage_uji", BACKEND / "manage.py")
    manage = importlib.util.module_from_spec(spesifikasi)
    cwd = os.getcwd()
    try:
        spesifikasi.loader.exec_module(manage)
    finally:
        os.chdir(cwd)  # manage.py pindah ke folder backend saat diimpor
    palsu = tmp_path / "mysqldump"
    palsu.write_text("#!/bin/sh\n")
    monkeypatch.setenv("MYSQLDUMP_PATH", str(palsu))
    assert manage._cari_dump() == str(palsu)
    monkeypatch.setenv("MYSQLDUMP_PATH", str(tmp_path / "tidak-ada"))
    assert manage._cari_dump() is None  # alamat khusus yang salah tidak diam-diam diganti yang lain
