"""Tes rilis 1.1.0: semua teks/gambar situs ada di backend, formulir kontak, dan satu server untuk situs + API."""
import re
from typing import get_args

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import bootstrap, konten_skema, rate_limit, seed
from app.database import SessionLocal, engine
from app.frontend import pasang_frontend
from app.models import KontenSitus, Media, PesanKontak, Produk
from app.schemas import HalamanSitus, KontenCreate

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
KOLOM_STANDAR = {"judul", "subjudul", "deskripsi", "gambar", "gambar2"}


def total_item_bawaan() -> int:
    return sum(len(b["item"]) for b in konten_skema.daftar_bagian())


# ---------- skema & isi bawaan konsisten ----------
def test_skema_konsisten():
    muat = konten_skema.muat()
    kode_halaman = {h["kode"] for h in muat["halaman"]}
    assert kode_halaman == set(get_args(HalamanSitus))
    terlihat = set()
    for b in muat["bagian"]:
        kunci = (b["halaman"], b["nama"])
        assert b["halaman"] in kode_halaman and kunci not in terlihat, kunci
        terlihat.add(kunci)
        assert re.fullmatch(r"[a-z0-9_]{1,50}", b["nama"]) and b["label"]
        nama_kolom = [k["nama"] for k in b["kolom"]]
        assert len(nama_kolom) == len(set(nama_kolom)), kunci
        for k in b["kolom"]:
            assert k["jenis"] in {"teks", "teks_panjang", "gambar", "url"} and k["label"]
            assert k["nama"] in KOLOM_STANDAR or re.fullmatch(r"data\.[a-z0-9_]{1,50}", k["nama"]), (kunci, k["nama"])
        assert b["item"], f"{kunci} tidak punya isi bawaan"
        for it in b["item"]:
            for bidang in it:
                assert bidang in KOLOM_STANDAR | {"data"}, (kunci, bidang)
                if bidang != "data":
                    assert bidang in nama_kolom, f"{kunci}: '{bidang}' terisi tetapi tidak ada di kolom"
            for kd in it.get("data", {}):
                assert f"data.{kd}" in nama_kolom, f"{kunci}: data.{kd} tidak dideklarasikan"
            for gambar in (it.get("gambar"), it.get("gambar2")):
                if gambar:
                    assert gambar in muat["media"], gambar
                    assert (seed.FOLDER_SEED_MEDIA / gambar).is_file(), gambar
            # isi bawaan harus lolos validasi yang sama dengan yang dipakai admin
            KontenCreate(halaman=b["halaman"], bagian=b["nama"], judul=it.get("judul"), subjudul=it.get("subjudul"),
                         deskripsi=it.get("deskripsi"), data=it.get("data", {}),
                         gambar_id=1 if it.get("gambar") else None)  # id contoh: item yang isinya hanya gambar tetap sah


# ---------- pengisian awal ----------
def test_isi_awal_membuat_konten_dan_katalog(situs):
    hasil = seed.isi_awal()
    assert hasil == {"konten": total_item_bawaan(), "produk": 3}

    publik = situs.get("/api/konten").json()
    assert len(publik) == total_item_bawaan()
    hero = next(k for k in publik if (k["halaman"], k["bagian"]) == ("home", "hero"))
    assert hero["judul"] == "Sumberejo Organik" and hero["gambar_url"].startswith("/api/uploads/seed") is False  # nama berkas bawaan
    assert situs.get(hero["gambar_url"]).status_code == 200  # gambar benar-benar disajikan backend

    produk = situs.get("/api/produk").json()
    assert {p["nama"] for p in produk} == {"Beras Original", "Beras Aromatik", "Beras Merah"}
    assert all(p["gambar_url"] and p["varian"][0]["harga"] == 35250 for p in produk)
    assert situs.get(produk[0]["gambar_url"]).headers["content-type"] == "image/webp"


def test_isi_awal_aman_diulang_dan_tidak_menimpa(klien, admin):
    seed.isi_awal()
    hero = next(k for k in klien.get("/konten", params={"halaman": "home"}).json() if k["bagian"] == "hero")
    klien.put(f"/konten/{hero['id']}", json={"halaman": "home", "bagian": "hero", "judul": "Judul Baru"}, headers=admin)
    for k in klien.get("/konten", params={"halaman": "faq"}).json():
        if k["bagian"] == "pemesanan":
            assert klien.delete(f"/konten/{k['id']}", headers=admin).status_code == 200

    assert seed.isi_awal() == {"konten": 0, "produk": 0}
    publik = klien.get("/konten", params={"halaman": "home"}).json()
    assert next(k for k in publik if k["bagian"] == "hero")["judul"] == "Judul Baru"
    assert not [k for k in klien.get("/konten", params={"halaman": "faq"}).json() if k["bagian"] == "pemesanan"]


def test_katalog_bawaan_dilewati_bila_sudah_ada_produk(varian):
    assert seed.isi_awal()["produk"] == 0
    with SessionLocal() as db:
        assert [p.nama for p in db.query(Produk).all()] == ["Original"]


def test_konten_lama_di_bagian_asing_tidak_mengganggu(klien, admin):
    with SessionLocal() as db:
        db.add(KontenSitus(halaman="home", bagian="pengumuman_lama", urutan=0, judul="Libur", aktif=True))
        db.commit()
    assert seed.isi_awal()["konten"] == total_item_bawaan()
    assert any(k["bagian"] == "pengumuman_lama" for k in klien.get("/konten/semua", headers=admin).json())


# ---------- aturan konten untuk admin ----------
def test_skema_hanya_untuk_admin(klien, admin):
    assert klien.get("/konten/skema").status_code == 401
    skema = klien.get("/konten/skema", headers=admin).json()
    assert {h["kode"] for h in skema["halaman"]} == set(get_args(HalamanSitus))
    hero = next(b for b in skema["bagian"] if (b["halaman"], b["nama"]) == ("home", "hero"))
    assert hero["daftar"] is False and hero["maks"] == 1 and "item" not in hero
    faq = next(b for b in skema["bagian"] if (b["halaman"], b["nama"]) == ("faq", "pemesanan"))
    assert faq["daftar"] is True and faq["maks"] is None


def test_bagian_tetap_tidak_bisa_ditambah_dihapus_atau_dipindah(klien, admin):
    seed.isi_awal()
    hero = next(k for k in klien.get("/konten", params={"halaman": "home"}).json() if k["bagian"] == "hero")
    isi = {"halaman": "home", "bagian": "hero", "judul": "Baru"}
    assert klien.post("/konten", json=isi, headers=admin).status_code == 400  # tempatnya cuma satu
    assert klien.delete(f"/konten/{hero['id']}", headers=admin).status_code == 400
    assert klien.put(f"/konten/{hero['id']}", json={**isi, "halaman": "tentang", "bagian": "hero"}, headers=admin).status_code == 400
    # urutan dan status aktif dipatok: letak item di desain halaman tidak boleh bergeser
    r = klien.put(f"/konten/{hero['id']}", json={**isi, "urutan": 9, "aktif": False}, headers=admin).json()
    assert (r["judul"], r["urutan"], r["aktif"]) == ("Baru", hero["urutan"], True)
    assert klien.put("/konten/urutan", json={"urutan": [{"id": hero["id"], "urutan": 3}]}, headers=admin).status_code == 400


def test_kolom_data_harus_dikenal(klien, admin):
    dasar = {"halaman": "umum", "bagian": "kontak"}
    assert klien.post("/konten", json={**dasar, "data": {"asal_tulis": "x"}}, headers=admin).status_code == 422
    assert klien.post("/konten", json={**dasar, "data": {"Huruf-Besar": "x"}}, headers=admin).status_code == 422
    ok = klien.post("/konten", json={**dasar, "data": {"email": "  a@b.co  ", "alamat": "  "}}, headers=admin)
    assert ok.status_code == 200 and ok.json()["data"] == {"email": "a@b.co"}  # nilai dirapikan, kosong dibuang


def test_urutan_daftar_bisa_disusun_ulang(klien, admin):
    seed.isi_awal()
    faq = [k for k in klien.get("/konten", params={"halaman": "faq"}).json() if k["bagian"] == "produk"]
    ids = [k["id"] for k in faq]
    assert len(ids) == 3
    balik = [{"id": i, "urutan": n} for n, i in enumerate(reversed(ids))]
    assert klien.put("/konten/urutan", json={"urutan": balik}, headers=admin).status_code == 200
    sesudah = [k["id"] for k in klien.get("/konten", params={"halaman": "faq"}).json() if k["bagian"] == "produk"]
    assert sesudah == list(reversed(ids))
    assert klien.put("/konten/urutan", json={"urutan": [{"id": ids[0], "urutan": 0}, {"id": ids[0], "urutan": 1}]}, headers=admin).status_code == 422
    assert klien.put("/konten/urutan", json={"urutan": [{"id": 99999, "urutan": 0}]}, headers=admin).status_code == 404
    assert klien.put("/konten/urutan", json={"urutan": balik}).status_code == 401


def test_gambar_kedua_ikut_menjaga_media(klien, admin):
    m = klien.post("/media", files={"file": ("d.png", PNG, "image/png")}, headers=admin).json()
    k = klien.post("/konten", json={"halaman": "sertifikasi", "bagian": "sertifikat", "judul": "SNI", "gambar2_id": m["id"]}, headers=admin)
    assert k.status_code == 200 and k.json()["gambar2_url"] == m["url"]
    d = klien.delete(f"/media/{m['id']}", headers=admin)
    assert d.status_code == 400 and "konten" in d.json()["detail"].lower()
    assert klien.post("/konten", json={"halaman": "sertifikasi", "bagian": "sertifikat", "judul": "x", "gambar2_id": 9999}, headers=admin).status_code == 404


# ---------- pesan dari formulir Kontak ----------
PESAN = {"nama": "Budi", "kontak": "budi@mail.com", "subjek": "Tanya stok", "pesan": "Apakah beras merah masih ada?"}


def test_pesan_kontak_alur_lengkap(klien, admin):
    assert klien.post("/pesan-kontak", json=PESAN).status_code == 200
    assert klien.get("/pesan-kontak").status_code == 401
    daftar = klien.get("/pesan-kontak", headers=admin).json()
    assert len(daftar) == 1 and daftar[0]["nama"] == "Budi" and daftar[0]["sudah_dibaca"] is False
    assert klien.get("/pesan-kontak/ringkasan", headers=admin).json() == {"total": 1, "belum_dibaca": 1}

    pid = daftar[0]["id"]
    assert klien.patch(f"/pesan-kontak/{pid}", json={"sudah_dibaca": True}, headers=admin).json()["sudah_dibaca"] is True
    assert klien.get("/pesan-kontak/ringkasan", headers=admin).json()["belum_dibaca"] == 0
    assert klien.get("/pesan-kontak", params={"belum_dibaca": True}, headers=admin).json() == []
    assert klien.delete(f"/pesan-kontak/{pid}").status_code == 401
    assert klien.delete(f"/pesan-kontak/{pid}", headers=admin).status_code == 200
    assert klien.patch(f"/pesan-kontak/{pid}", json={"sudah_dibaca": True}, headers=admin).status_code == 404


@pytest.mark.parametrize("ubah", [
    {"kontak": "bukan-kontak"}, {"kontak": "08123"}, {"nama": "   "}, {"pesan": "hai"}, {"pesan": "x" * 3001}, {"nama": ""},
])
def test_pesan_kontak_validasi(klien, ubah):
    assert klien.post("/pesan-kontak", json={**PESAN, **ubah}).status_code == 422


def test_pesan_kontak_menerima_nomor_wa_dan_merapikannya(klien, admin):
    assert klien.post("/pesan-kontak", json={**PESAN, "kontak": "0812-3456 7890"}).status_code == 200
    assert klien.get("/pesan-kontak", headers=admin).json()[0]["kontak"] == "081234567890"


def test_pesan_kontak_jebakan_bot_tidak_disimpan(klien):
    r = klien.post("/pesan-kontak", json={**PESAN, "situs_web": "http://spam.example"})
    assert r.status_code == 200  # bot dibuat percaya berhasil
    with SessionLocal() as db:
        assert db.query(PesanKontak).count() == 0


def test_pesan_kontak_captcha_lokal_dan_batas_laju(klien, monkeypatch):
    monkeypatch.setenv("CAPTCHA_AKTIF", "true")
    assert klien.post("/pesan-kontak", json=PESAN).status_code == 400

    monkeypatch.setenv("CAPTCHA_AKTIF", "false")
    monkeypatch.setenv("RATE_LIMIT_AKTIF", "true")
    assert rate_limit.batasi_kontak.maks == 5
    rate_limit.batasi_kontak._catatan.clear()
    kode = [klien.post("/pesan-kontak", json=PESAN).status_code for _ in range(6)]
    assert kode == [200] * 5 + [429]


# ---------- satu server untuk situs + API ----------
def test_header_keamanan_dan_cache_api(situs):
    r = situs.get("/api/konfigurasi")
    assert r.status_code == 200
    assert r.headers["x-frame-options"] == "DENY" and r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["referrer-policy"] == "strict-origin-when-cross-origin"  # kebijakan referrer tetap ketat
    assert r.headers["cache-control"] == "no-store"
    assert situs.get("/api/docs").status_code == 200  # dokumentasi API ada di /api/docs saat bukan produksi


def test_gambar_unggahan_aman_dan_di_cache(klien, situs, admin):
    m = klien.post("/media", files={"file": ("f.png", PNG, "image/png")}, headers=admin).json()
    r = situs.get(m["url"])
    assert r.status_code == 200 and "max-age" in r.headers["cache-control"]
    assert "sandbox" in r.headers["content-security-policy"]  # SVG/HTML nyasar tidak boleh menjalankan skrip


@pytest.fixture()
def dist(tmp_path, monkeypatch):
    d = tmp_path / "dist"
    (d / "assets").mkdir(parents=True)
    (d / "index.html").write_text("<html>SPA-REJONIK</html>")
    (d / "assets" / "app-abc123.js").write_text("console.log('x')")
    (d / "robots.txt").write_text("User-agent: *")
    monkeypatch.setenv("FRONTEND_DIST", str(d))
    return d


def aplikasi_uji() -> TestClient:
    app = FastAPI()

    @app.get("/api/ping")
    def ping():
        return {"ok": True}

    pasang_frontend(app)
    return TestClient(app)


def test_frontend_disajikan_dengan_fallback_spa(dist):
    c = aplikasi_uji()
    for alamat in ("/", "/produk", "/FAQ", "/admin/konten", "/pesan"):
        r = c.get(alamat)
        assert r.status_code == 200 and "SPA-REJONIK" in r.text and r.headers["cache-control"] == "no-cache", alamat
    assert c.head("/produk").status_code == 200

    aset = c.get("/assets/app-abc123.js")
    assert aset.status_code == 200 and "immutable" in aset.headers["cache-control"]
    assert c.get("/robots.txt").text == "User-agent: *"
    assert c.get("/favicon.ico").status_code == 404  # berekstensi tapi tidak ada: jangan dijawab dengan HTML
    assert c.get("/assets/tidak-ada.js").status_code == 404

    assert c.get("/api/ping").json() == {"ok": True}
    salah = c.get("/api/tidak-ada")
    assert salah.status_code == 404 and salah.headers["content-type"].startswith("application/json")


def test_frontend_tidak_membocorkan_berkas_di_luar_dist(dist, tmp_path):
    (tmp_path / "rahasia").write_text("ISI-RAHASIA")
    c = aplikasi_uji()
    for alamat in ("/%2e%2e/rahasia", "/..%2frahasia", "/assets/..%2f..%2frahasia"):
        assert "ISI-RAHASIA" not in c.get(alamat).text, alamat


def test_frontend_belum_dibangun_memberi_petunjuk(tmp_path, monkeypatch):
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path / "kosong"))
    r = aplikasi_uji().get("/")
    assert r.status_code == 503 and "npm run build" in r.text
    assert aplikasi_uji().get("/api/ping").json() == {"ok": True}  # API tetap jalan


# ---------- persiapan database & admin ----------
def test_siapkan_database_mysql_dan_admin():
    # Database uji sudah dibangun conftest lewat Alembic; siapkan_database() aman diulang dan melaporkan MySQL.
    # (Membangun database KOSONG dari nol diuji di test_migrasi_mysql.py, pada database sementara.)
    assert bootstrap.siapkan_database().startswith("mysql")
    assert bootstrap.kolom_yang_kurang() == []
    with engine.connect() as k:
        from sqlalchemy import text
        from alembic.script import ScriptDirectory

        # head skrip migrasi saat ini, bukan nomor revisi yang dipaku (migrasi baru tidak boleh mematahkan tes ini)
        kepala = ScriptDirectory.from_config(bootstrap._konfigurasi_alembic()).get_current_head()
        assert k.execute(text("SELECT version_num FROM alembic_version")).scalar() == kepala

    with SessionLocal() as db:
        assert bootstrap.pastikan_admin(db, "pemilik", "Sandi-Awal-1") == "dibuat"
        assert bootstrap.pastikan_admin(db, "pemilik", "lain") == "sudah ada"
        assert bootstrap.pastikan_admin(db, "pemilik", "Sandi-Baru-2", perbarui_sandi=True) == "sandi diperbarui"


def test_akun_admin_hasil_manage_bisa_login(klien):
    with SessionLocal() as db:
        bootstrap.pastikan_admin(db, "pemilik", "Sandi-Baru-2")
    assert klien.post("/login", data={"username": "pemilik", "password": "Sandi-Baru-2"}).status_code == 200
    assert klien.post("/login", data={"username": "pemilik", "password": "salah"}).status_code == 401


def test_media_bawaan_tercatat_sekali(situs):
    seed.isi_awal()
    with SessionLocal() as db:
        nama = [m.nama_file for m in db.query(Media).all()]
    assert len(nama) == len(set(nama)) and len(nama) >= 30


# ---------- nomor WhatsApp pesanan ----------
def test_nomor_wa_pesanan_mengikuti_kontak_bila_env_kosong(klien, varian, admin, monkeypatch):
    badan = dict(
        nama_pembeli="Budi", no_telepon="081234567890", metode="ambil",
        items=[{"produk_varian_id": varian["id"], "jumlah": 1}],
    )
    monkeypatch.setenv("ADMIN_WA_NUMBER", "")
    assert klien.post("/order", json=badan).json()["wa_link"] is None  # belum ada nomor di mana pun

    klien.post("/konten", json={"halaman": "umum", "bagian": "kontak", "data": {"whatsapp": "0895-3471-47286"}}, headers=admin)
    assert klien.post("/order", json=badan).json()["wa_link"].startswith("https://wa.me/62895347147286?text=")

    monkeypatch.setenv("ADMIN_WA_NUMBER", "6281234567890")  # pengaturan .env tetap menang
    assert klien.post("/order", json=badan).json()["wa_link"].startswith("https://wa.me/6281234567890?text=")


# ---------- pengisian awal aman untuk beberapa worker ----------
def test_isi_awal_dilewati_saat_proses_lain_sedang_mengisi():
    from datetime import UTC, datetime
    from app.models import Pengaturan

    with SessionLocal() as db:
        db.add(Pengaturan(kunci=seed.KUNCI_KUNCI, nilai=datetime.now(UTC).isoformat()))
        db.commit()
    assert seed.isi_awal() == {"konten": 0, "produk": 0}
    with SessionLocal() as db:
        assert db.query(KontenSitus).count() == 0  # tidak ada yang diisi ganda
        assert db.get(Pengaturan, seed.KUNCI_KUNCI) is not None  # kunci milik proses lain tidak boleh dilepas


def test_kunci_pengisian_basi_diambil_alih_dan_dilepas():
    from datetime import UTC, datetime, timedelta
    from app.models import Pengaturan

    lama = (datetime.now(UTC) - timedelta(seconds=seed.BATAS_KUNCI_DETIK + 30)).isoformat()
    with SessionLocal() as db:
        db.add(Pengaturan(kunci=seed.KUNCI_KUNCI, nilai=lama))
        db.commit()
    assert seed.isi_awal()["konten"] == total_item_bawaan()
    with SessionLocal() as db:
        assert db.get(Pengaturan, seed.KUNCI_KUNCI) is None  # dilepas setelah selesai
    assert seed.isi_awal() == {"konten": 0, "produk": 0}  # dan bisa diulang aman
