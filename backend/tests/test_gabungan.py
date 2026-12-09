"""Tes perilaku hasil penggabungan: order kirim/ambil, pelacakan, kedaluwarsa, keamanan, media, konten."""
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


def lacak(order):
    """Header pelacakan: token rahasia yang diterima pembeli saat memesan (bukan lagi nomor HP)."""
    return {"X-Token-Lacak": order["token_lacak"]}


def stok(varian_id):
    with SessionLocal() as db:
        return db.get(ProdukVarian, varian_id).stok


# ---------- migrasi & konfigurasi ----------
def test_alembic_hanya_satu_head():
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    akar = Path(__file__).resolve().parents[1]
    cfg = Config(str(akar / "alembic.ini"))
    cfg.set_main_option("script_location", str(akar / "alembic"))
    skrip = ScriptDirectory.from_config(cfg)
    # Tepat satu head (nomor revisinya tidak dipaku: setiap migrasi baru memindahkannya; lihat juga
    # test_alembic_tepat_satu_head di test_buku_penjualan.py). Migrasi buku penjualan a9d3f5b7c1e8 tetap berada tepat
    # di atas revisi penggabung c2f7a9e4b681.
    assert skrip.get_heads() == ["f2a4c8d1e906"]
    assert set(skrip.get_revision("f7c2a9d4e6b1").down_revision) == {
        "b7c4e9a2d513", "ee9cbb01878e", "d4f1b8a6c902", "b6d1f3a8c7e2"
    }
    assert skrip.get_revision("a9d3f5b7c1e8").down_revision == "c2f7a9e4b681"
    assert set(skrip.get_revision("c2f7a9e4b681").down_revision) == {"7a3c9e1b5d28", "b4a7c2d9e610"}
    assert skrip.get_revision("7a3c9e1b5d28").down_revision == "e5b1c7a92d40"
    assert set(skrip.get_revision("d7e4a9c1f3b2").down_revision) == {"93c23db01dd4", "c3a1e5d7b9f2"}


def test_versi_rilis():
    assert __version__ == "1.2.9"


def test_konfigurasi_publik_hanya_mengirim_status_captcha_lokal(klien, monkeypatch):
    assert klien.get("/konfigurasi").json() == {"versi": __version__, "captcha_aktif": False}
    monkeypatch.setenv("CAPTCHA_AKTIF", "true")
    assert klien.get("/konfigurasi").json() == {"versi": __version__, "captcha_aktif": True}


def test_header_keamanan_dari_main(klien):
    r = klien.get("/produk")
    assert r.headers["x-frame-options"] == "DENY" and r.headers["x-content-type-options"] == "nosniff"


# ---------- order kirim / ambil ----------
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
    assert klien.post("/order", json=badan_order(varian["id"], 60)).status_code == 400  # melebihi stok 50
    assert stok(varian["id"]) == 50


def test_tolak_mengembalikan_stok_dan_tidak_bisa_diulang(klien, varian, admin):
    oid = klien.post("/order", json=badan_order(varian["id"], 3)).json()["id"]
    assert stok(varian["id"]) == 47
    assert klien.patch(f"/order/{oid}/konfirmasi", json={"status_konfirmasi": "dikonfirmasi", "ongkir": 0}).status_code == 401
    assert klien.patch(f"/order/{oid}/konfirmasi", json={"status_konfirmasi": "ditolak"}, headers=admin).status_code == 200
    assert stok(varian["id"]) == 50
    assert klien.patch(f"/order/{oid}/konfirmasi", json={"status_konfirmasi": "ditolak"}, headers=admin).status_code == 400
    assert stok(varian["id"]) == 50


@pytest.mark.parametrize("status_pembayaran", ["dikonfirmasi", "ditolak"])
def test_admin_verifikasi_pembayaran_konfirmasi_dan_penolakan(klien, varian, admin, status_pembayaran):
    awal = stok(varian["id"])
    pesanan = klien.post("/order", json=badan_order(varian["id"], 2)).json()
    assert stok(varian["id"]) == awal - 2

    alamat = klien.patch(
        f"/order/{pesanan['id']}/konfirmasi",
        json={"status_konfirmasi": "dikonfirmasi", "ongkir": 0},
        headers=admin,
    )
    assert alamat.status_code == 200, alamat.text

    # Aksi tanpa sesi admin tidak boleh mengubah status pembayaran.
    tanpa_login = klien.patch(
        f"/order/{pesanan['id']}/pembayaran",
        json={"status_pembayaran": status_pembayaran},
    )
    assert tanpa_login.status_code == 401

    hasil = klien.patch(
        f"/order/{pesanan['id']}/pembayaran",
        json={"status_pembayaran": status_pembayaran},
        headers=admin,
    )
    assert hasil.status_code == 200, hasil.text
    assert hasil.json()["status_pembayaran"] == status_pembayaran
    assert hasil.json()["status_konfirmasi"] == "dikonfirmasi"

    if status_pembayaran == "dikonfirmasi":
        # Pembayaran sah menjadi penjualan; stok yang telah ditahan tidak dikembalikan.
        assert stok(varian["id"]) == awal - 2
    else:
        # Pembayaran ditolak; semua stok pesanan dikembalikan satu kali.
        assert stok(varian["id"]) == awal

    # Status final tidak boleh bisa diproses dua kali (mencegah stok dikembalikan berulang).
    ulang = klien.patch(
        f"/order/{pesanan['id']}/pembayaran",
        json={"status_pembayaran": "dikonfirmasi" if status_pembayaran == "ditolak" else "ditolak"},
        headers=admin,
    )
    assert ulang.status_code == 400
    assert stok(varian["id"]) == (awal - 2 if status_pembayaran == "dikonfirmasi" else awal)


def test_lacak_butuh_token_cocok_dan_wa_link_bertahap(klien, varian, admin):
    o = klien.post("/order", json=badan_order(varian["id"], 1)).json()
    url = f"/order/lacak/{o['id']}"
    ok = klien.get(url, headers=lacak(o))
    assert ok.status_code == 200 and ok.json()["wa_link"]
    assert klien.get(url, headers={"X-Token-Lacak": "0" * 32}).status_code == 404
    assert klien.get("/order/lacak/9999", headers=lacak(o)).status_code == 404
    klien.patch(f"/order/{o['id']}/konfirmasi", json={"status_konfirmasi": "dikonfirmasi", "ongkir": 12000}, headers=admin)
    akhir = klien.get(url, headers=lacak(o)).json()
    assert (akhir["status_konfirmasi"], akhir["ongkir"]) == ("dikonfirmasi", 12000) and "KONFIRMASI%20AKHIR" in akhir["wa_link"]


def test_lacak_pesanan_ditolak_tanpa_wa_link(klien, varian, admin):
    o = klien.post("/order", json=badan_order(varian["id"], 1)).json()
    klien.patch(f"/order/{o['id']}/konfirmasi", json={"status_konfirmasi": "ditolak"}, headers=admin)
    j = klien.get(f"/order/lacak/{o['id']}", headers=lacak(o)).json()
    assert j["status_konfirmasi"] == "ditolak" and j["wa_link"] is None


def test_wa_link_null_bila_nomor_admin_kosong(klien, varian, monkeypatch):
    monkeypatch.setenv("ADMIN_WA_NUMBER", "")
    r = klien.post("/order", json=badan_order(varian["id"], 1))
    assert r.status_code == 200 and r.json()["wa_link"] is None


# ---------- kedaluwarsa ----------
def test_order_kedaluwarsa_mengembalikan_stok_dan_ditangani_pelacakan(klien, varian, admin):
    from app.kedaluwarsa import batalkan_order_kedaluwarsa

    o = klien.post("/order", json=badan_order(varian["id"], 4)).json()
    assert stok(varian["id"]) == 46
    # jam negatif kecil = batas sedikit di masa depan. jam=0 gagal acak di MySQL: DATETIME dibulatkan ke detik,
    # sehingga order yang baru dibuat bisa tercatat "sesudah" batas.
    assert batalkan_order_kedaluwarsa(jam=-0.01) == 1
    assert stok(varian["id"]) == 50
    j = klien.get(f"/order/lacak/{o['id']}", headers=lacak(o)).json()
    assert j["status_konfirmasi"] == "kedaluwarsa" and j["wa_link"] is None
    assert klien.patch(f"/order/{o['id']}/konfirmasi", json={"status_konfirmasi": "dikonfirmasi", "ongkir": 0}, headers=admin).status_code == 400
    assert batalkan_order_kedaluwarsa(jam=-0.01) == 0  # idempoten: stok tidak dikembalikan dua kali
    assert stok(varian["id"]) == 50
    assert klien.get("/laporan/penjualan", headers=admin).json() == []


# ---------- pembatas laju ----------
def test_pembatas_laju_order_dan_login_terpisah(klien, varian, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_AKTIF", "true")
    kode = [klien.post("/order", json=badan_order(varian["id"], 1)).status_code for _ in range(11)]
    assert kode[:10] == [200] * 10 and kode[10] == 429
    r = klien.post("/order", json=badan_order(varian["id"], 1))
    assert r.status_code == 429 and "retry-after" in r.headers
    assert stok(varian["id"]) == 40  # order yang diblokir tidak mengurangi stok
    kode_login = [klien.post("/login", data={"username": "x", "password": "y"}).status_code for _ in range(11)]
    assert kode_login[:10] == [401] * 10 and kode_login[10] == 429


def test_pembatas_lacak_punya_jatah_sendiri(klien, monkeypatch):
    assert (rate_limit.batasi_lacak.maks, rate_limit.batasi_order.maks) == (60, 10)
    monkeypatch.setenv("RATE_LIMIT_AKTIF", "true")
    monkeypatch.setattr(rate_limit.batasi_lacak, "maks", 3)
    kode = [klien.get("/order/lacak/1", headers={"X-Token-Lacak": "x"}).status_code for _ in range(4)]
    assert kode == [404, 404, 404, 429]


# ---------- CAPTCHA lokal ----------
def test_captcha_tidak_mengirim_header_ditolak_di_semua_formulir_publik(klien, varian, monkeypatch):
    monkeypatch.setenv("CAPTCHA_AKTIF", "true")
    body = badan_order(varian["id"], 1)
    assert klien.post("/order", json=body).status_code == 400
    assert klien.post("/order/cek", json={"no_telepon": "081234567890"}).status_code == 400
    assert klien.post("/pesan-kontak", json=PESAN).status_code == 400
    assert stok(varian["id"]) == 50


def test_endpoint_captcha_mengirim_svg_dan_tidak_menyimpan_cache(klien, monkeypatch):
    monkeypatch.setenv("CAPTCHA_AKTIF", "true")
    r = klien.get("/captcha")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"
    data = r.json()
    assert set(data) == {"id", "gambar", "berlaku_detik"}
    assert data["gambar"].startswith("data:image/svg+xml;base64,")
    assert data["berlaku_detik"] == 180


def test_endpoint_captcha_404_bila_nonaktif(klien, monkeypatch):
    monkeypatch.setenv("CAPTCHA_AKTIF", "false")
    assert klien.get("/captcha").status_code == 404


def test_pembatas_laju_endpoint_captcha(klien, monkeypatch):
    monkeypatch.setenv("CAPTCHA_AKTIF", "true")
    monkeypatch.setenv("RATE_LIMIT_AKTIF", "true")
    from app import rate_limit
    monkeypatch.setattr(rate_limit.batasi_captcha, "maks", 1)
    rate_limit.batasi_captcha._catatan.clear()
    assert klien.get("/captcha").status_code == 200
    assert klien.get("/captcha").status_code == 429


# ---------- media, produk, konten ----------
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


def test_media_svg_disanitasi_dan_batch_melaporkan_setiap_file(klien, situs, admin):
    svg_berbahaya = b'''<?xml version="1.0" encoding="UTF-8"?>
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" onload="alert(1)">
      <script>alert("xss")</script>
      <rect x="1" y="1" width="18" height="18" fill="url(https://contoh.invalid/paint)" onclick="alert(2)" />
      <image href="https://contoh.invalid/gambar.png" />
    </svg>'''
    file_tidak_valid = b"%PDF-1.4 bukan gambar"
    svg_doctype = b'<!DOCTYPE svg [<!ENTITY x "teks">]><svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>'
    daftar_file = [
        ("files", ("ikon.svg", svg_berbahaya, "image/svg+xml")),
        ("files", ("dokumen.pdf", file_tidak_valid, "application/pdf")),
        ("files", ("doctype.svg", svg_doctype, "image/svg+xml")),
    ]
    assert klien.post("/media/batch", files=daftar_file).status_code == 401

    r = klien.post(
        "/media/batch",
        files=daftar_file,
        data={"alt_text": "Ikon Rejonik"},
        headers=admin,
    )
    assert r.status_code == 200, r.text
    hasil = r.json()
    assert (hasil["total"], hasil["berhasil"], hasil["gagal"]) == (3, 1, 2)
    assert [item["status"] for item in hasil["hasil"]] == ["berhasil", "gagal", "gagal"]

    media = hasil["hasil"][0]["media"]
    assert media["mime"] == "image/svg+xml" and media["url"].endswith(".svg")
    assert media["alt_text"] == "Ikon Rejonik"
    gambar = situs.get(media["url"])
    assert gambar.status_code == 200
    assert gambar.headers["content-type"].startswith("image/svg+xml")
    assert gambar.headers["content-security-policy"]
    isi = gambar.content.lower()
    assert b"<script" not in isi and b"onload" not in isi and b"onclick" not in isi
    assert b"contoh.invalid" not in isi and b"url(" not in isi
    assert b"<rect" in isi


def test_media_batch_membatasi_jumlah_file(klien, admin):
    files = [("files", (f"gambar-{i}.png", PNG, "image/png")) for i in range(21)]
    r = klien.post("/media/batch", files=files, headers=admin)
    assert r.status_code == 422 and "Maksimal 20 file" in r.json()["detail"]


def test_media_batch_membatasi_total_ukuran(klien, admin, monkeypatch):
    monkeypatch.setenv("UPLOAD_MAKS_BATCH_MB", "0.0001")
    files = [("files", ("satu.png", PNG, "image/png")), ("files", ("dua.png", PNG, "image/png"))]
    r = klien.post("/media/batch", files=files, headers=admin)
    assert r.status_code == 200, r.text
    hasil = r.json()
    assert hasil["berhasil"] == 1 and hasil["gagal"] == 1
    assert len(klien.get("/media", headers=admin).json()) == 1


def test_produk_dengan_deskripsi_dan_gambar(klien, admin):
    m = klien.post("/media", files={"file": ("p.png", PNG, "image/png")}, data={"alt_text": "Beras Merah"}, headers=admin).json()
    r = klien.post("/produk", json={"nama": "Merah", "deskripsi": "  Kaya serat  ", "gambar_id": m["id"]}, headers=admin)
    assert r.status_code == 200, r.text
    p = r.json()
    assert (p["deskripsi"], p["gambar_url"], p["gambar_alt"]) == ("Kaya serat", m["url"], "Beras Merah")
    # pembaruan nama/kategori saja (seperti panel admin) tidak boleh menghapus gambar & deskripsi
    r = klien.put(f"/produk/{p['id']}", json={"nama": "Merah Super", "kategori_id": None}, headers=admin)
    assert r.status_code == 200 and r.json()["gambar_id"] == m["id"] and r.json()["deskripsi"] == "Kaya serat"
    d = klien.delete(f"/media/{m['id']}", headers=admin)
    assert d.status_code == 400 and "produk" in d.json()["detail"]
    assert klien.post("/produk", json={"nama": "Merah Super"}, headers=admin).status_code == 400  # nama kembar
    assert klien.post("/produk", json={"nama": "Lain", "gambar_id": 9999}, headers=admin).status_code == 404
    r = klien.put(f"/produk/{p['id']}", json={"nama": "Merah Super", "gambar_id": None}, headers=admin)
    assert r.json()["gambar_id"] is None and r.json()["gambar_url"] is None


def test_put_varian_tidak_menimpa_stok(klien, varian, admin):
    r = klien.put(f"/produk-varian/{varian['id']}", json={"produk_id": varian["produk_id"], "berat": 1.0, "harga": 36000, "stok": 999}, headers=admin)
    assert r.status_code == 200 and (r.json()["harga"], r.json()["stok"]) == (36000, 50)


def test_konten_situs_crud_dan_publik(klien, admin):
    """Bagian berbentuk daftar (FAQ) bisa ditambah/diubah/dihapus; hanya yang aktif tampil di situs publik."""
    badan = {"halaman": "faq", "bagian": "pemesanan", "urutan": 1, "judul": "Apakah bisa COD?", "deskripsi": "Belum bisa."}
    assert klien.post("/konten", json=badan).status_code == 401
    k = klien.post("/konten", json=badan, headers=admin).json()
    klien.post("/konten", json={**badan, "judul": "Draf", "aktif": False}, headers=admin)
    assert [x["judul"] for x in klien.get("/konten", params={"halaman": "faq"}).json()] == ["Apakah bisa COD?"]
    assert len(klien.get("/konten/semua", headers=admin).json()) == 2
    assert klien.get("/konten/semua").status_code == 401
    assert klien.post("/konten", json={**badan, "bagian": "Salah Format"}, headers=admin).status_code == 422
    assert klien.post("/konten", json={"halaman": "faq", "bagian": "pemesanan"}, headers=admin).status_code == 422  # isi kosong
    assert klien.post("/konten", json={**badan, "halaman": "tidak-ada"}, headers=admin).status_code == 422
    assert klien.post("/konten", json={**badan, "bagian": "bagian_asing"}, headers=admin).status_code == 422  # tidak terdaftar
    assert klien.put(f"/konten/{k['id']}", json={**badan, "judul": "Apakah bisa bayar di tempat?"}, headers=admin).json()["judul"] == "Apakah bisa bayar di tempat?"
    assert klien.delete(f"/konten/{k['id']}", headers=admin).status_code == 200
