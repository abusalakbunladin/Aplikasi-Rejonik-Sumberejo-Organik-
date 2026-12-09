"""Pencarian riwayat pesanan publik hanya dengan nomor telepon/WhatsApp dan data respons minimum."""
from types import SimpleNamespace

import pytest

from app.database import SessionLocal
from app.models import Order
from app.rate_limit import batasi_cek, batasi_cek_telepon
from app.routers.order import _item_cek_response, _telepon_kanonik

TELP = "081234567890"
PESANAN_TIDAK_DITEMUKAN = "Pesanan tidak ditemukan. Periksa kembali nomor telepon / WhatsApp Anda."


def buat_pesanan(klien, varian_id, telepon=TELP, jumlah=1):
    return klien.post(
        "/order",
        json={
            "nama_pembeli": "Pembeli Rahasia",
            "no_telepon": telepon,
            "metode": "ambil",
            "items": [{"produk_varian_id": varian_id, "jumlah": jumlah}],
        },
    )


def cek(klien, telepon=TELP):
    return klien.post("/order/cek", json={"no_telepon": telepon})


def test_normalisasi_tiga_awalan_telepon_setara():
    assert _telepon_kanonik("081234567890") == "81234567890"
    assert _telepon_kanonik("6281234567890") == "81234567890"
    assert _telepon_kanonik("+6281234567890") == "81234567890"


def test_cek_pesanan_cocok_mengembalikan_daftar_putih_dan_no_store(klien, varian):
    pesanan = buat_pesanan(klien, varian["id"], jumlah=2).json()
    respons = cek(klien, "+62 812-3456-7890")

    assert respons.status_code == 200, respons.text
    assert respons.headers.get("cache-control") == "no-store"
    hasil = respons.json()
    assert len(hasil) == 1
    assert set(hasil[0]) == {"id", "tanggal", "tahap", "metode", "total", "ongkir", "items"}
    assert set(hasil[0]["items"][0]) == {"nama_produk", "berat", "jumlah", "harga_saat_itu"}
    assert hasil[0]["id"] == pesanan["id"]
    assert hasil[0]["tahap"] == "menunggu_alamat"
    assert hasil[0]["total"] == pesanan["total"] + pesanan["ongkir"]
    assert hasil[0]["items"][0] == {
        "nama_produk": "Original", "berat": 1.0, "jumlah": 2, "harga_saat_itu": 35000,
    }
    gabungan = str(hasil)
    for terlarang in ("nama_pembeli", "no_telepon", "alamat", "wa_link", "token_lacak", "Pembeli Rahasia", TELP):
        assert terlarang not in gabungan


def test_riwayat_menggabungkan_tiga_format_nomor_yang_disimpan(klien, varian):
    pertama = buat_pesanan(klien, varian["id"], "081234567890").json()
    kedua = buat_pesanan(klien, varian["id"], "6281234567890").json()
    ketiga = buat_pesanan(klien, varian["id"], "+6281234567890").json()

    respons = cek(klien, "081234567890")
    assert respons.status_code == 200, respons.text
    assert {x["id"] for x in respons.json()} == {pertama["id"], kedua["id"], ketiga["id"]}


def test_nomor_tanpa_pesanan_dan_nomor_dianonimkan_menjawab_404_yang_sama(klien, varian):
    pesanan = buat_pesanan(klien, varian["id"]).json()
    with SessionLocal() as db:
        dianonimkan = db.get(Order, pesanan["id"])
        dianonimkan.no_telepon = None
        db.commit()

    hasil = [
        cek(klien, "081211111111"),  # nomor yang belum pernah memesan
        cek(klien, TELP),  # telepon pesanan sudah dianonimkan
    ]
    assert [(r.status_code, r.json()) for r in hasil] == [
        (404, {"detail": PESANAN_TIDAK_DITEMUKAN}),
        (404, {"detail": PESANAN_TIDAK_DITEMUKAN}),
    ]


def test_nomor_pesanan_tidak_lagi_diperlukan_dan_kiriman_lama_diabaikan(klien, varian):
    pesanan = buat_pesanan(klien, varian["id"]).json()

    # Hanya nomor telepon.
    saja = klien.post("/order/cek", json={"no_telepon": TELP})
    assert saja.status_code == 200, saja.text
    assert [x["id"] for x in saja.json()] == [pesanan["id"]]

    # Frontend lama (cache peramban) masih mengirim nomor_pesanan: diabaikan, bahkan bila isinya salah/cacat.
    for nomor in (pesanan["id"], 2_000_000_000, "abc", None):
        lama = klien.post("/order/cek", json={"no_telepon": TELP, "nomor_pesanan": nomor})
        assert lama.status_code == 200, (nomor, lama.text)
        assert [x["id"] for x in lama.json()] == [pesanan["id"]]


def test_telepon_cacat_atau_kosong_menghasilkan_422_tanpa_melihat_data(klien):
    for telepon in ("nomor-aneh", "12345", "0712345678", "+6381234567890", "081234567890123456789012345"):
        respons = cek(klien, telepon)
        assert respons.status_code == 422, (telepon, respons.text)
    assert klien.post("/order/cek", json={}).status_code == 422
    assert klien.post("/order/cek", json={"no_telepon": ""}).status_code == 422
    assert klien.post("/order/cek", json={"nomor_pesanan": 128}).status_code == 422


@pytest.mark.parametrize(
    "konfirmasi,pembayaran,tahap",
    [
        ("menunggu", "menunggu", "menunggu_alamat"),
        ("dikonfirmasi", "menunggu", "menunggu_pembayaran"),
        ("dikonfirmasi", "dikonfirmasi", "dikonfirmasi"),
        ("ditolak", "menunggu", "ditolak"),
        ("dibatalkan", "menunggu", "dibatalkan"),
        ("kedaluwarsa", "menunggu", "kedaluwarsa"),
    ],
)
def test_enam_tahap_dikirim_dari_status_server(klien, varian, konfirmasi, pembayaran, tahap):
    pesanan = buat_pesanan(klien, varian["id"]).json()
    with SessionLocal() as db:
        order = db.get(Order, pesanan["id"])
        order.status_konfirmasi = konfirmasi
        order.status_pembayaran = pembayaran
        db.commit()

    respons = cek(klien, TELP)
    assert respons.status_code == 200, respons.text
    assert respons.json()[0]["tahap"] == tahap


def test_riwayat_hanya_milik_telepon_cocok_maksimal_20_terbaru(klien, varian):
    dibuat = [buat_pesanan(klien, varian["id"]).json()["id"] for _ in range(23)]
    # Pesanan dengan nomor lain tidak boleh ikut, walau juga ada di tabel orders.
    buat_pesanan(klien, varian["id"], "081299999999")

    respons = cek(klien, TELP)
    assert respons.status_code == 200, respons.text
    ids = [x["id"] for x in respons.json()]
    assert len(ids) == 20
    assert ids == sorted(dibuat, reverse=True)[:20]


def test_item_dengan_varian_tidak_tersedia_memakai_label_pengganti():
    item = SimpleNamespace(varian=None, jumlah=3, harga_saat_itu=42000)
    hasil = _item_cek_response(item).model_dump()
    assert hasil == {
        "nama_produk": "Produk tidak tersedia",
        "berat": None,
        "jumlah": 3,
        "harga_saat_itu": 42000,
    }


def test_percobaan_per_nomor_telepon_menggunakan_hash_bukan_nomor_mentah(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_AKTIF", "true")
    batasi_cek_telepon._catatan.clear()
    batasi_cek_telepon.catat("81234567890")
    kunci = list(batasi_cek_telepon._catatan)
    assert len(kunci) == 1
    assert "81234567890" not in kunci[0]
    assert batasi_cek_telepon.periksa("81234567890") is None


def test_setiap_pencarian_per_nomor_dihitung_dan_berhasil_tidak_mereset(klien, varian, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_AKTIF", "true")
    monkeypatch.setattr(batasi_cek, "maks", 100)
    batasi_cek_telepon._catatan.clear()
    batasi_cek._catatan.clear()
    buat_pesanan(klien, varian["id"])
    maks = batasi_cek_telepon.maks

    # Pencarian yang berhasil dihitung sama seperti yang tidak ditemukan.
    for _ in range(maks):
        assert cek(klien, TELP).status_code == 200
    dibatasi = cek(klien, TELP)
    assert dibatasi.status_code == 429
    assert dibatasi.headers.get("retry-after")
    assert dibatasi.json()["detail"].startswith("Terlalu banyak permintaan.")

    # Nomor lain tidak ikut terkunci.
    assert cek(klien, "081299999999").status_code == 404


def test_jatah_per_nomor_sama_untuk_nomor_terdaftar_dan_tidak(klien, varian, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_AKTIF", "true")
    monkeypatch.setattr(batasi_cek, "maks", 100)
    batasi_cek_telepon._catatan.clear()
    batasi_cek._catatan.clear()
    buat_pesanan(klien, varian["id"], "081234567890")  # nomor ini memiliki pesanan
    maks = batasi_cek_telepon.maks

    for telepon, status_awal in (("081234567890", 200), ("081299999999", 404)):
        for _ in range(maks):
            assert cek(klien, telepon).status_code == status_awal
        respons = cek(klien, telepon)
        assert respons.status_code == 429
        assert respons.headers.get("retry-after")


def test_tiga_awalan_telepon_berbagi_satu_jatah(klien, varian, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_AKTIF", "true")
    monkeypatch.setattr(batasi_cek, "maks", 100)
    batasi_cek_telepon._catatan.clear()
    batasi_cek._catatan.clear()
    monkeypatch.setattr(batasi_cek_telepon, "maks", 3)
    for telepon in ("081234567890", "6281234567890", "+6281234567890"):
        assert cek(klien, telepon).status_code == 404
    assert cek(klien, "081234567890").status_code == 429


def test_batas_per_ip_10_per_menit(klien, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_AKTIF", "true")
    batasi_cek_telepon._catatan.clear()
    batasi_cek._catatan.clear()
    for indeks in range(10):
        telepon = f"08{indeks + 1}12345678"
        assert cek(klien, telepon).status_code == 404
    respons = cek(klien, "089123456789")
    assert respons.status_code == 429
    assert respons.headers.get("retry-after")


def test_captcha_wajib_bila_pengaturan_server_aktif(klien, monkeypatch):
    monkeypatch.setenv("CAPTCHA_AKTIF", "true")
    respons = cek(klien, TELP)
    assert respons.status_code == 400
    assert respons.json()["detail"] == "Verifikasi CAPTCHA diperlukan"
