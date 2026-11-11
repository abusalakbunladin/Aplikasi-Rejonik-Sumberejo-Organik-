from pathlib import Path

import pytest

from app import __version__, rate_limit
from app.database import SessionLocal
from app.models import ProdukVarian

ALAMAT = dict(provinsi="Jawa Timur", kota="Situbondo", kecamatan="Panji", kode_pos="68323", nama_jalan="Jl. Raya Sumberejo No. 10")
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
TELP = "081234567890"


def badan_order(varian_id, jumlah=2, **ubah):
    data = dict(nama_pembeli="Budi Santoso", no_telepon=TELP, metode="kirim", items=[{"produk_varian_id": varian_id, "jumlah": jumlah}], **ALAMAT)
    data.update(ubah)
    return data


def stok(varian_id):
    with SessionLocal() as db:
        return db.get(ProdukVarian, varian_id).stok


def test_alembic_hanya_satu_head():
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    akar = Path(__file__).resolve().parents[1]
    cfg = Config(str(akar / "alembic.ini"))
    cfg.set_main_option("script_location", str(akar / "alembic"))
    skrip = ScriptDirectory.from_config(cfg)
    assert skrip.get_heads() == ["7a3c9e1b5d28"]
    assert skrip.get_revision("7a3c9e1b5d28").down_revision == "e5b1c7a92d40"
    assert set(skrip.get_revision("d7e4a9c1f3b2").down_revision) == {"93c23db01dd4", "c3a1e5d7b9f2"}


def test_versi_rilis():
    assert __version__ == "1.1.0"


def test_konfigurasi_publik(klien, monkeypatch):
    assert klien.get("/konfigurasi").json() == {"versi": __version__, "captcha_aktif": False, "turnstile_site_key": None}
    monkeypatch.setenv("CAPTCHA_AKTIF", "true")
    monkeypatch.setenv("TURNSTILE_SITE_KEY", "  kunci-situs  ")
    assert klien.get("/konfigurasi").json() == {"versi": __version__, "captcha_aktif": True, "turnstile_site_key": "kunci-situs"}


def test_header_keamanan_dari_main(klien):
    r = klien.get("/produk")
    assert r.headers["x-frame-options"] == "DENY" and r.headers["x-content-type-options"] == "nosniff"


def test_order_kirim_mengurangi_stok_dan_membuat_wa_link(klien, varian):
    r = klien.post("/order", json=badan_order(varian["id"], 2))
    assert r.status_code == 200, r.text
    o = r.json()
    assert (o["metode"], o["status_konfirmasi"], o["total"]) == ("kirim", "menunggu", 70000)
    assert o["wa_link"].startswith("https://wa.me/6281234567890?text=") and "KONFIRMASI%20ALAMAT" in o["wa_link"]
    assert stok(varian["id"]) == 48


def test_order_kirim_tanpa_alamat_ditolak(klien, varian):
    body = badan_order(varian["id"])
    body.pop("kota")
    assert klien.post("/order", json=body).status_code == 422
    assert stok(varian["id"]) == 50


def test_order_ambil_tanpa_alamat_diterima_dan_ongkir_selalu_nol(klien, varian, admin):
    body = badan_order(varian["id"], 1, metode="ambil")
    for kunci in ALAMAT:
        body.pop(kunci)
    r = klien.post("/order", json=body)
    assert r.status_code == 200, r.text
    assert "KONFIRMASI%20PENGAMBILAN" in r.json()["wa_link"]
    r2 = klien.patch(f"/order/{r.json()['id']}/konfirmasi", json={"status_konfirmasi": "dikonfirmasi", "ongkir": 15000}, headers=admin)
    assert r2.status_code == 200 and r2.json()["ongkir"] == 0


@pytest.mark.parametrize(
    "ubah",
    [{"kode_pos": "6832"}, {"kode_pos": "6832a"}, {"kode_pos": "123 45"}, {"no_telepon": "abcde"}, {"nama_pembeli": "A" * 61},
     {"nama_pembeli": "   "}, {"metode": "kurir"}],
)
def test_validasi_field_order(klien, varian, ubah):
    assert klien.post("/order", json=badan_order(varian["id"], 1, **ubah)).status_code == 422


def test_batas_jumlah_dan_item_dari_main(klien, varian):
    assert klien.post("/order", json=badan_order(varian["id"], 1001)).status_code == 422
    banyak = [{"produk_varian_id": varian["id"], "jumlah": 1}] * 51
    assert klien.post("/order", json=badan_order(varian["id"], items=banyak)).status_code == 422
    assert klien.post("/order", json=badan_order(varian["id"], 9999)).status_code == 422
    assert klien.post("/order", json=badan_order(varian["id"], 60)).status_code == 400
    assert stok(varian["id"]) == 50


def test_tolak_mengembalikan_stok_dan_tidak_bisa_diulang(klien, varian, admin):
    oid = klien.post("/order", json=badan_order(varian["id"], 3)).json()["id"]
    assert stok(varian["id"]) == 47
    assert klien.patch(f"/order/{oid}/konfirmasi", json={"status_konfirmasi": "dikonfirmasi", "ongkir": 0}).status_code == 401
    assert klien.patch(f"/order/{oid}/konfirmasi", json={"status_konfirmasi": "ditolak"}, headers=admin).status_code == 200
    assert stok(varian["id"]) == 50
    assert klien.patch(f"/order/{oid}/konfirmasi", json={"status_konfirmasi": "ditolak"}, headers=admin).status_code == 400
    assert stok(varian["id"]) == 50


def test_lacak_butuh_nomor_cocok_dan_wa_link_bertahap(klien, varian, admin):
    o = klien.post("/order", json=badan_order(varian["id"], 1)).json()
    url = f"/order/lacak/{o['id']}"
    ok = klien.get(url, params={"no_telepon": "+62 812-3456-7890"})
    assert ok.status_code == 200 and ok.json()["wa_link"]
    assert klien.get(url, params={"no_telepon": "081200000000"}).status_code == 404
    assert klien.get("/order/lacak/9999", params={"no_telepon": TELP}).status_code == 404
    klien.patch(f"/order/{o['id']}/konfirmasi", json={"status_konfirmasi": "dikonfirmasi", "ongkir": 12000}, headers=admin)
    akhir = klien.get(url, params={"no_telepon": TELP}).json()
    assert (akhir["status_konfirmasi"], akhir["ongkir"]) == ("dikonfirmasi", 12000) and "KONFIRMASI%20AKHIR" in akhir["wa_link"]


def test_lacak_pesanan_ditolak_tanpa_wa_link(klien, varian, admin):
    o = klien.post("/order", json=badan_order(varian["id"], 1)).json()
    klien.patch(f"/order/{o['id']}/konfirmasi", json={"status_konfirmasi": "ditolak"}, headers=admin)
    j = klien.get(f"/order/lacak/{o['id']}", params={"no_telepon": TELP}).json()
    assert j["status_konfirmasi"] == "ditolak" and j["wa_link"] is None


def test_wa_link_null_bila_nomor_admin_kosong(klien, varian, monkeypatch):
    monkeypatch.setenv("ADMIN_WA_NUMBER", "")
    r = klien.post("/order", json=badan_order(varian["id"], 1))
    assert r.status_code == 200 and r.json()["wa_link"] is None


def test_order_kedaluwarsa_mengembalikan_stok_dan_ditangani_pelacakan(klien, varian, admin):
    from app.kedaluwarsa import batalkan_order_kedaluwarsa

    o = klien.post("/order", json=badan_order(varian["id"], 4)).json()
    assert stok(varian["id"]) == 46
    assert batalkan_order_kedaluwarsa(jam=-0.01) == 1
    assert stok(varian["id"]) == 50
    j = klien.get(f"/order/lacak/{o['id']}", params={"no_telepon": TELP}).json()
    assert j["status_konfirmasi"] == "kedaluwarsa" and j["wa_link"] is None
    assert klien.patch(f"/order/{o['id']}/konfirmasi", json={"status_konfirmasi": "dikonfirmasi", "ongkir": 0}, headers=admin).status_code == 400
    assert batalkan_order_kedaluwarsa(jam=-0.01) == 0
    assert stok(varian["id"]) == 50
    assert klien.get("/laporan/penjualan", headers=admin).json() == []


def test_pembatas_laju_order_dan_login_terpisah(klien, varian, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_AKTIF", "true")
    kode = [klien.post("/order", json=badan_order(varian["id"], 1)).status_code for _ in range(11)]
    assert kode[:10] == [200] * 10 and kode[10] == 429
    r = klien.post("/order", json=badan_order(varian["id"], 1))
    assert r.status_code == 429 and "retry-after" in r.headers
    assert stok(varian["id"]) == 40
    kode_login = [klien.post("/login", data={"username": "x", "password": "y"}).status_code for _ in range(11)]
    assert kode_login[:10] == [401] * 10 and kode_login[10] == 429


def test_pembatas_lacak_punya_jatah_sendiri(klien, monkeypatch):
    assert (rate_limit.batasi_lacak.maks, rate_limit.batasi_order.maks) == (60, 10)
    monkeypatch.setenv("RATE_LIMIT_AKTIF", "true")
    monkeypatch.setattr(rate_limit.batasi_lacak, "maks", 3)
    kode = [klien.get("/order/lacak/1", params={"no_telepon": TELP}).status_code for _ in range(4)]
    assert kode == [404, 404, 404, 429]


def test_captcha_wajib_bila_aktif(klien, varian, monkeypatch):
    from app import captcha

    monkeypatch.setenv("CAPTCHA_AKTIF", "true")
    monkeypatch.setenv("TURNSTILE_SECRET_KEY", "rahasia")
    monkeypatch.setattr(captcha, "_tanya_cloudflare", lambda token, ip: {"success": token == "TOKEN-BENAR"})
    body = badan_order(varian["id"], 1)
    r = klien.post("/order", json=body)
    assert r.status_code == 400 and "CAPTCHA diperlukan" in r.json()["detail"]
    r = klien.post("/order", json=body, headers={"X-Captcha-Token": "asal"})
    assert r.status_code == 400 and "gagal" in r.json()["detail"]
    assert stok(varian["id"]) == 50
    assert klien.post("/order", json=body, headers={"X-Captcha-Token": "TOKEN-BENAR"}).status_code == 200

    def putus(token, ip):
        raise OSError("jaringan putus")

    monkeypatch.setattr(captcha, "_tanya_cloudflare", putus)
    assert klien.post("/order", json=body, headers={"X-Captcha-Token": "TOKEN-BENAR"}).status_code == 503


def test_media_unggah_sajikan_dan_hapus(klien, situs, admin):
    assert klien.post("/media", files={"file": ("a.png", PNG, "image/png")}).status_code == 401
    r = klien.post("/media", files={"file": ("foto.png", PNG, "image/png")}, data={"alt_text": "Foto beras"}, headers=admin)
    assert r.status_code == 200, r.text
    m = r.json()
    assert m["url"].startswith("/api/uploads/") and m["url"].endswith(".png") and m["alt_text"] == "Foto beras"
    assert situs.get(m["url"]).content == PNG
    assert [x["id"] for x in klien.get("/media", headers=admin).json()] == [m["id"]]
    palsu = klien.post("/media", files={"file": ("x.png", b"%PDF-1.4 bukan gambar", "image/png")}, headers=admin)
    assert palsu.status_code == 400
    assert klien.delete(f"/media/{m['id']}", headers=admin).status_code == 200
    assert situs.get(m["url"]).status_code == 404


def test_media_terlalu_besar_ditolak(klien, admin, monkeypatch):
    monkeypatch.setenv("UPLOAD_MAKS_MB", "0.0001")
    r = klien.post("/media", files={"file": ("b.png", PNG + b"\x00" * 500, "image/png")}, headers=admin)
    assert r.status_code == 413


def test_produk_dengan_deskripsi_dan_gambar(klien, admin):
    m = klien.post("/media", files={"file": ("p.png", PNG, "image/png")}, data={"alt_text": "Beras Merah"}, headers=admin).json()
    r = klien.post("/produk", json={"nama": "Merah", "deskripsi": "  Kaya serat  ", "gambar_id": m["id"]}, headers=admin)
    assert r.status_code == 200, r.text
    p = r.json()
    assert (p["deskripsi"], p["gambar_url"], p["gambar_alt"]) == ("Kaya serat", m["url"], "Beras Merah")
    r = klien.put(f"/produk/{p['id']}", json={"nama": "Merah Super", "kategori_id": None}, headers=admin)
    assert r.status_code == 200 and r.json()["gambar_id"] == m["id"] and r.json()["deskripsi"] == "Kaya serat"
    d = klien.delete(f"/media/{m['id']}", headers=admin)
    assert d.status_code == 400 and "produk" in d.json()["detail"]
    assert klien.post("/produk", json={"nama": "Merah Super"}, headers=admin).status_code == 400
    assert klien.post("/produk", json={"nama": "Lain", "gambar_id": 9999}, headers=admin).status_code == 404
    r = klien.put(f"/produk/{p['id']}", json={"nama": "Merah Super", "gambar_id": None}, headers=admin)
    assert r.json()["gambar_id"] is None and r.json()["gambar_url"] is None


def test_put_varian_tidak_menimpa_stok(klien, varian, admin):
    r = klien.put(f"/produk-varian/{varian['id']}", json={"produk_id": varian["produk_id"], "berat": 1.0, "harga": 36000, "stok": 999}, headers=admin)
    assert r.status_code == 200 and (r.json()["harga"], r.json()["stok"]) == (36000, 50)


def test_konten_situs_crud_dan_publik(klien, admin):
    badan = {"halaman": "faq", "bagian": "pemesanan", "urutan": 1, "judul": "Apakah bisa COD?", "deskripsi": "Belum bisa."}
    assert klien.post("/konten", json=badan).status_code == 401
    k = klien.post("/konten", json=badan, headers=admin).json()
    klien.post("/konten", json={**badan, "judul": "Draf", "aktif": False}, headers=admin)
    assert [x["judul"] for x in klien.get("/konten", params={"halaman": "faq"}).json()] == ["Apakah bisa COD?"]
    assert len(klien.get("/konten/semua", headers=admin).json()) == 2
    assert klien.get("/konten/semua").status_code == 401
    assert klien.post("/konten", json={**badan, "bagian": "Salah Format"}, headers=admin).status_code == 422
    assert klien.post("/konten", json={"halaman": "faq", "bagian": "pemesanan"}, headers=admin).status_code == 422
    assert klien.post("/konten", json={**badan, "halaman": "tidak-ada"}, headers=admin).status_code == 422
    assert klien.post("/konten", json={**badan, "bagian": "bagian_asing"}, headers=admin).status_code == 422
    assert klien.put(f"/konten/{k['id']}", json={**badan, "judul": "Apakah bisa bayar di tempat?"}, headers=admin).json()["judul"] == "Apakah bisa bayar di tempat?"
    assert klien.delete(f"/konten/{k['id']}", headers=admin).status_code == 200
