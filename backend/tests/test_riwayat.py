"""P2 (tahap 2b): riwayat harga varian (`riwayat_harga`) dan riwayat tahap pesanan (`riwayat_status_order`).

Yang diuji: setiap perubahan harga dan setiap perpindahan tahap pesanan meninggalkan TEPAT SATU baris; tidak ada baris bila
harga tidak berubah; kegagalan menulis riwayat membatalkan seluruh perubahannya (satu transaksi); riwayat hanya bertambah
(UPDATE/DELETE lewat ORM ditolak) dan tidak ikut hilang saat pesanan atau varian dihapus; tanpa data pembeli; serta migrasi
b7c4e9a2d513 (naik-turun-naik, aman diulang, tanpa riwayat karangan untuk data lama).

Semua tes berjalan di MySQL uji (lihat conftest.py dan README-TES.md). Helper dipakai ulang dari test_buku_penjualan.py.
"""
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import bootstrap, riwayat, status_order, waktu
from app.database import SessionLocal
from app.kedaluwarsa import batalkan_order_kedaluwarsa
from app.main import app
from app.models import Order, ProdukVarian, RiwayatHarga, RiwayatStatusOrder, User
from app.security import get_password_hash
from tests.test_buku_penjualan import (
    REVISI_P1,
    TELP,
    _alembic,
    _isi_data_lama,
    _kepala_skrip,
    _kolom_dan_tabel,
    _nama_indeks,
    _versi,
    badan,
    batalkan,
    bayar,
    bekukan,
    buku,
    pesan,
    pesanan_terverifikasi,
    setujui_alamat,
    stok,
)

REVISI_P2 = "b7c4e9a2d513"


# ---------------------------------------------------------------- bantu
def semua_status() -> list[tuple]:
    """Seluruh riwayat tahap sebagai (nomor_order, dari_tahap, ke_tahap, oleh), urut id (= urutan kejadian)."""
    with SessionLocal() as db:
        return [
            (r.nomor_order, r.dari_tahap, r.ke_tahap, r.oleh)
            for r in db.query(RiwayatStatusOrder).order_by(RiwayatStatusOrder.id)
        ]


def semua_harga() -> list[tuple]:
    """Seluruh riwayat harga sebagai (produk_varian_id, harga_lama, harga_baru, oleh), urut id."""
    with SessionLocal() as db:
        return [
            (r.produk_varian_id, r.harga_lama, r.harga_baru, r.oleh)
            for r in db.query(RiwayatHarga).order_by(RiwayatHarga.id)
        ]


def jejak(nomor: int) -> list[tuple]:
    return [(d, k, o) for n, d, k, o in semua_status() if n == nomor]


@pytest.fixture()
def klien_500():
    """Klien yang mengembalikan HTTP 500 (bukan melempar galatnya ke tes) bila server gagal di tengah permintaan."""
    return TestClient(app, base_url="http://testserver/api", raise_server_exceptions=False)


def login_sebagai(klien, username: str) -> dict:
    """Buat admin kedua dan kembalikan header Authorization-nya (supaya `oleh` terbukti username sungguhan, bukan 'admin')."""
    with SessionLocal() as db:
        db.add(User(username=username, hashed_password=get_password_hash("Rahasia#123")))
        db.commit()
    r = klien.post("/login", data={"username": username, "password": "Rahasia#123"})
    assert r.status_code == 200, r.text
    klien.cookies.clear()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def varian_kedua(produk_id: int, berat: float = 5.0, harga: int = 160000, stok_awal: int = 20) -> int:
    """Varian lain pada produk yang sama, dibuat langsung lewat ORM (seperti fixture `varian`): tanpa riwayat harga."""
    with SessionLocal() as db:
        v = ProdukVarian(produk_id=produk_id, berat=berat, harga=harga, stok=stok_awal)
        db.add(v)
        db.commit()
        return v.id


def put_varian(klien, admin, v, harga, stok_baru=50):
    return klien.put(
        f"/produk-varian/{v['id']}", json={"produk_id": v["produk_id"], "berat": 1.0, "harga": harga, "stok": stok_baru}, headers=admin
    )


def tolak_alamat(klien, admin, nomor):
    r = klien.patch(f"/order/{nomor}/konfirmasi", json={"status_konfirmasi": "ditolak", "ongkir": 0}, headers=admin)
    assert r.status_code == 200, r.text


def batal_pembeli(klien, order):
    r = klien.post(f"/order/lacak/{order['id']}/batal", headers={"X-Token-Lacak": order["token_lacak"]})
    assert r.status_code == 200, r.text


# Tiga langkah awal yang sama di banyak skenario: pesanan dibuat pembeli, alamat disetujui, pembayaran diverifikasi.
def _awal(n):
    return (n, None, "menunggu_alamat", "pembeli")


def _setuju(n):
    return (n, "menunggu_alamat", "menunggu_pembayaran", "admin")


def _lunas(n):
    return (n, "menunggu_pembayaran", "dikonfirmasi", "admin")


# ---------------------------------------------------------------- 1. setiap titik tulis meninggalkan tepat satu baris
# Tiap skenario menjalankan satu jalur di aplikasi dan mengembalikan (riwayat_harga, riwayat_status) yang diharapkan UTUH:
# membandingkan seluruh isi tabel membuktikan "tepat satu baris", tidak kurang dan tidak lebih.
def _skenario_pesanan_dibuat(k):
    o = pesan(k.klien, k.v["id"], 2)
    return [], [_awal(o["id"])]


def _skenario_alamat_disetujui(k):
    o = pesan(k.klien, k.v["id"])
    setujui_alamat(k.klien, k.admin, o["id"], 5000)
    return [], [_awal(o["id"]), _setuju(o["id"])]


def _skenario_alamat_ditolak(k):
    o = pesan(k.klien, k.v["id"])
    tolak_alamat(k.klien, k.admin, o["id"])
    return [], [_awal(o["id"]), (o["id"], "menunggu_alamat", "ditolak", "admin")]


def _skenario_pembayaran_diverifikasi(k):
    o = pesanan_terverifikasi(k.klien, k.admin, k.v["id"], 2)
    return [], [_awal(o["id"]), _setuju(o["id"]), _lunas(o["id"])]


def _skenario_pembayaran_ditolak(k):
    o = pesan(k.klien, k.v["id"])
    setujui_alamat(k.klien, k.admin, o["id"], 5000)
    assert bayar(k.klien, k.admin, o["id"], "ditolak").status_code == 200
    return [], [_awal(o["id"]), _setuju(o["id"]), (o["id"], "menunggu_pembayaran", "ditolak", "admin")]


def _skenario_penjualan_dibatalkan(k):
    o = pesanan_terverifikasi(k.klien, k.admin, k.v["id"], 2)
    assert batalkan(k.klien, k.admin, o["id"], kembalikan_stok=True).status_code == 200
    return [], [_awal(o["id"]), _setuju(o["id"]), _lunas(o["id"]), (o["id"], "dikonfirmasi", "dibatalkan", "admin")]


def _skenario_dibatalkan_pembeli(k):
    o = pesan(k.klien, k.v["id"])
    batal_pembeli(k.klien, o)
    return [], [_awal(o["id"]), (o["id"], "menunggu_alamat", "dibatalkan", "pembeli")]


def _skenario_kedaluwarsa(k):
    o = pesan(k.klien, k.v["id"])
    assert batalkan_order_kedaluwarsa(jam=-0.01) == 1
    return [], [_awal(o["id"]), (o["id"], "menunggu_alamat", "kedaluwarsa", "sistem")]


def _skenario_dihapus_satu(k):
    o = pesan(k.klien, k.v["id"])
    assert k.klien.delete(f"/order/{o['id']}", headers=k.admin).status_code == 200
    return [], [_awal(o["id"]), (o["id"], "menunggu_alamat", "dihapus", "admin")]


def _skenario_dihapus_setelah_ditolak(k):
    o = pesan(k.klien, k.v["id"])
    tolak_alamat(k.klien, k.admin, o["id"])
    assert k.klien.delete(f"/order/{o['id']}", headers=k.admin).status_code == 200
    return [], [_awal(o["id"]), (o["id"], "menunggu_alamat", "ditolak", "admin"), (o["id"], "ditolak", "dihapus", "admin")]


def _skenario_dihapus_massal(k):
    a = pesan(k.klien, k.v["id"])
    b = pesan(k.klien, k.v["id"])
    setujui_alamat(k.klien, k.admin, b["id"], 1000)
    r = k.klien.post("/order/hapus-massal", json={"ids": [b["id"], a["id"]]}, headers=k.admin)
    assert r.status_code == 200 and r.json()["terhapus"] == 2, r.text
    return [], [
        _awal(a["id"]), _awal(b["id"]), _setuju(b["id"]),
        (a["id"], "menunggu_alamat", "dihapus", "admin"),  # hapus massal memproses menurut urutan nomor
        (b["id"], "menunggu_pembayaran", "dihapus", "admin"),
    ]


def _skenario_dihapus_bersama_hapus_varian_massal(k):
    """Pesanan yang menjadi kosong karena varian dihapus ikut terhapus; pesanan yang masih punya item lain tidak.

    Endpoint ini punya masalah lama yang BUKAN bagian P2: `logger` tidak didefinisikan di produk_varian.py, sehingga ia
    menjawab 500 SETELAH commit (lihat serah-terima P1). Karena itu tes memeriksa keadaan database, bukan kode status:
    tes tetap benar sebelum maupun sesudah masalah itu diperbaiki."""
    w = varian_kedua(k.v["produk_id"])
    o1 = pesan(k.klien, k.v["id"])
    o2 = pesan(k.klien, k.v["id"], 1, items=[{"produk_varian_id": k.v["id"], "jumlah": 1}, {"produk_varian_id": w, "jumlah": 1}])
    k.klien_500.post("/produk-varian/hapus-massal", json={"ids": [k.v["id"]], "hapus_pesanan": True}, headers=k.admin)
    with SessionLocal() as db:
        assert db.get(ProdukVarian, k.v["id"]) is None  # penghapusannya benar-benar terjadi
        assert db.get(Order, o1["id"]) is None
        sisa = db.get(Order, o2["id"])
        assert sisa is not None and [i.produk_varian_id for i in sisa.items] == [w]  # masih punya item lain
    return [], [_awal(o1["id"]), _awal(o2["id"]), (o1["id"], "menunggu_alamat", "dihapus", "admin")]


def _skenario_varian_dibuat(k):
    r = k.klien.post("/produk-varian", json={"produk_id": k.v["produk_id"], "berat": 5.0, "harga": 160000, "stok": 10}, headers=k.admin)
    assert r.status_code == 200, r.text
    return [(r.json()["id"], None, 160000, "admin")], []


def _skenario_harga_diubah(k):
    assert put_varian(k.klien, k.admin, k.v, 38000).status_code == 200
    # Varian dari fixture dibuat langsung lewat ORM (data "lama"): riwayatnya dimulai dari perubahan pertama, tanpa baris karangan.
    return [(k.v["id"], 35000, 38000, "admin")], []


def _skenario_harga_diubah_berulang_dan_kembali_ke_nilai_lama(k):
    for harga in (38000, 41000, 35000):
        assert put_varian(k.klien, k.admin, k.v, harga).status_code == 200
    return [(k.v["id"], 35000, 38000, "admin"), (k.v["id"], 38000, 41000, "admin"), (k.v["id"], 41000, 35000, "admin")], []


SKENARIO = [
    _skenario_pesanan_dibuat,
    _skenario_alamat_disetujui,
    _skenario_alamat_ditolak,
    _skenario_pembayaran_diverifikasi,
    _skenario_pembayaran_ditolak,
    _skenario_penjualan_dibatalkan,
    _skenario_dibatalkan_pembeli,
    _skenario_kedaluwarsa,
    _skenario_dihapus_satu,
    _skenario_dihapus_setelah_ditolak,
    _skenario_dihapus_massal,
    _skenario_dihapus_bersama_hapus_varian_massal,
    _skenario_varian_dibuat,
    _skenario_harga_diubah,
    _skenario_harga_diubah_berulang_dan_kembali_ke_nilai_lama,
]


@pytest.mark.parametrize("skenario", SKENARIO, ids=lambda f: f.__name__.removeprefix("_skenario_"))
def test_riwayat_harga_dan_status_ditulis_pada_setiap_perubahan(klien, klien_500, varian, admin, skenario):
    k = SimpleNamespace(klien=klien, klien_500=klien_500, v=varian, admin=admin)
    harga, status = skenario(k)
    assert semua_harga() == harga
    assert semua_status() == status


def test_seluruh_alur_satu_pesanan_berurutan_dan_riwayat_bertahan_setelah_pesanan_dihapus(klien, varian, admin, monkeypatch):
    """Dari dibuat sampai dihapus: lima baris berurutan (id naik), waktu mengikuti jam beku, dan baris tetap ada walau
    pesanannya sudah tidak ada (nomor_order bukan foreign key)."""
    bekukan(monkeypatch, 2026, 11, 10, 3, 0, 0)
    o = pesan(klien, varian["id"], 2)
    bekukan(monkeypatch, 2026, 11, 10, 4, 30, 0)
    setujui_alamat(klien, admin, o["id"], 5000)
    bekukan(monkeypatch, 2026, 11, 12, 5, 0, 0)
    assert bayar(klien, admin, o["id"]).status_code == 200
    bekukan(monkeypatch, 2026, 11, 13, 6, 0, 0)
    assert batalkan(klien, admin, o["id"], kembalikan_stok=True).status_code == 200
    bekukan(monkeypatch, 2026, 11, 14, 7, 0, 0)
    assert klien.delete(f"/order/{o['id']}", headers=admin).status_code == 200

    with SessionLocal() as db:
        assert db.get(Order, o["id"]) is None  # pesanannya sudah hilang
        baris = db.query(RiwayatStatusOrder).order_by(RiwayatStatusOrder.id).all()
    assert [(b.dari_tahap, b.ke_tahap, b.waktu) for b in baris] == [
        (None, "menunggu_alamat", datetime(2026, 11, 10, 3, 0, 0)),
        ("menunggu_alamat", "menunggu_pembayaran", datetime(2026, 11, 10, 4, 30, 0)),
        ("menunggu_pembayaran", "dikonfirmasi", datetime(2026, 11, 12, 5, 0, 0)),
        ("dikonfirmasi", "dibatalkan", datetime(2026, 11, 13, 6, 0, 0)),
        ("dibatalkan", "dihapus", datetime(2026, 11, 14, 7, 0, 0)),
    ]
    assert all(b.nomor_order == o["id"] for b in baris)
    assert [b.id for b in baris] == sorted(b.id for b in baris)


def test_riwayat_harga_bertahan_setelah_varian_dihapus(klien, varian, admin):
    r = klien.post("/produk-varian", json={"produk_id": varian["produk_id"], "berat": 2.5, "harga": 90000, "stok": 0}, headers=admin)
    assert r.status_code == 200, r.text
    baru = r.json()["id"]
    r = klien.put(f"/produk-varian/{baru}", json={"produk_id": varian["produk_id"], "berat": 2.5, "harga": 95000, "stok": 0}, headers=admin)
    assert r.status_code == 200, r.text
    assert klien.delete(f"/produk-varian/{baru}", headers=admin).status_code == 200
    with SessionLocal() as db:
        assert db.get(ProdukVarian, baru) is None
    # produk_varian_id bukan foreign key: kedua baris tetap ada walau variannya sudah dihapus.
    assert semua_harga() == [(baru, None, 90000, "admin"), (baru, 90000, 95000, "admin")]


# ---------------------------------------------------------------- 2. tanpa baris bila tidak ada perubahan
def test_tidak_ada_baris_riwayat_harga_bila_harga_tidak_berubah(klien, varian, admin):
    assert put_varian(klien, admin, varian, 35000, stok_baru=7).status_code == 200  # harga sama (stok diabaikan oleh PUT)
    assert put_varian(klien, admin, varian, 35000).status_code == 200
    assert semua_harga() == []
    assert put_varian(klien, admin, varian, 36000).status_code == 200
    assert semua_harga() == [(varian["id"], 35000, 36000, "admin")]
    assert put_varian(klien, admin, varian, 36000).status_code == 200  # kirim ulang harga baru yang sama
    assert semua_harga() == [(varian["id"], 35000, 36000, "admin")]


def test_catat_harga_tidak_membuat_baris_untuk_harga_sama():
    with SessionLocal() as db:
        assert riwayat.catat_harga(db, 1, 500, 500, "admin") is None
        assert not db.new
        assert riwayat.catat_harga(db, 1, None, 500, "admin") is not None  # varian baru (lama NULL) selalu dicatat
        assert len(db.new) == 1
        db.rollback()


def test_permintaan_yang_ditolak_tidak_menulis_riwayat(klien, varian, admin):
    # Validasi gagal: stok tidak cukup, jumlah di luar batas, pesanan tidak ada.
    assert klien.post("/order", json=badan(varian["id"], 999)).status_code == 400
    assert klien.post("/order", json=badan(varian["id"], 0)).status_code == 422
    assert semua_status() == []
    assert stok(varian["id"]) == 50

    o = pesan(klien, varian["id"], 1)
    setujui_alamat(klien, admin, o["id"], 1000)
    dasar = semua_status()
    assert len(dasar) == 2
    # Mengulang langkah yang sama, memverifikasi sebelum waktunya, atau menyentuh pesanan yang tidak ada.
    assert klien.patch(f"/order/{o['id']}/konfirmasi", json={"status_konfirmasi": "dikonfirmasi", "ongkir": 1}, headers=admin).status_code == 400
    assert klien.patch("/order/999999/konfirmasi", json={"status_konfirmasi": "ditolak", "ongkir": 0}, headers=admin).status_code == 404
    assert bayar(klien, admin, 999999).status_code == 404
    assert klien.delete("/order/999999", headers=admin).status_code == 404
    assert batalkan(klien, admin, o["id"]).status_code == 409  # belum terverifikasi
    assert klien.post(f"/order/lacak/{o['id']}/batal", headers={"X-Token-Lacak": "salah"}).status_code == 404
    assert klien.post(f"/order/lacak/{o['id']}/batal", headers={"X-Token-Lacak": o["token_lacak"]}).status_code == 409  # alamat sudah disetujui
    assert semua_status() == dasar

    # Penjualan terverifikasi: verifikasi ulang, hapus (409), dan batalkan dua kali tidak menambah baris.
    assert bayar(klien, admin, o["id"]).status_code == 200
    dasar = semua_status()
    assert len(dasar) == 3
    assert bayar(klien, admin, o["id"]).status_code == 400
    assert klien.delete(f"/order/{o['id']}", headers=admin).status_code == 409
    r = klien.post("/order/hapus-massal", json={"ids": [o["id"]]}, headers=admin)
    assert r.status_code == 200 and r.json()["dilewati_dikonfirmasi"] == 1
    assert semua_status() == dasar
    assert batalkan(klien, admin, o["id"]).status_code == 200
    assert batalkan(klien, admin, o["id"]).status_code == 409
    assert len(semua_status()) == 4


def test_kedaluwarsa_dua_kali_hanya_satu_baris_riwayat(klien, varian):
    o = pesan(klien, varian["id"])
    assert batalkan_order_kedaluwarsa(jam=-0.01) == 1
    assert batalkan_order_kedaluwarsa(jam=-0.01) == 0  # idempoten: tidak ada baris ganda
    assert jejak(o["id"]) == [(None, "menunggu_alamat", "pembeli"), ("menunggu_alamat", "kedaluwarsa", "sistem")]


def test_dua_proses_kedaluwarsa_serentak_menulis_satu_baris_per_pesanan(klien, varian):
    """Dua pemeriksaan kedaluwarsa serentak: proses yang berebut pesanan sama tetap hanya meninggalkan satu baris riwayat."""
    nomor = [pesan(klien, varian["id"])["id"] for _ in range(6)]
    gerbang = threading.Barrier(2)

    def jalankan():
        gerbang.wait()
        return batalkan_order_kedaluwarsa(jam=-0.01)

    with ThreadPoolExecutor(2) as kolam:
        hasil = [f.result() for f in [kolam.submit(jalankan), kolam.submit(jalankan)]]
    assert sum(hasil) == 6
    for n in nomor:
        assert jejak(n) == [(None, "menunggu_alamat", "pembeli"), ("menunggu_alamat", "kedaluwarsa", "sistem")]
    assert stok(varian["id"]) == 50  # stok dikembalikan tepat sekali per pesanan


# ---------------------------------------------------------------- 3. oleh dan waktu
def test_oleh_adalah_username_admin_sungguhan_pembeli_atau_sistem(klien, varian, admin, buat_akun):
    # Sejak P16 "Batalkan penjualan" hanya untuk pemilik, jadi admin kedua ("budi") yang membatalkan di sini berperan pemilik juga
    # (satu akun biasa tidak boleh membatalkan; lihat test_peran_dan_log.py). Yang dibuktikan tes ini tetap sama: kolom `oleh` berisi
    # username akun yang sungguh bertindak, bukan teks tetap "admin".
    budi = buat_akun("budi", "pemilik")
    o = pesan(klien, varian["id"])  # pembeli
    setujui_alamat(klien, budi, o["id"], 1000)
    assert bayar(klien, admin, o["id"]).status_code == 200  # admin lain
    assert batalkan(klien, budi, o["id"]).status_code == 200
    assert klien.delete(f"/order/{o['id']}", headers=admin).status_code == 200
    p = pesan(klien, varian["id"])
    batal_pembeli(klien, p)
    q = pesan(klien, varian["id"])
    assert batalkan_order_kedaluwarsa(jam=-0.01) == 1
    assert put_varian(klien, budi, varian, 40000).status_code == 200

    assert [x[3] for x in semua_status() if x[0] == o["id"]] == ["pembeli", "budi", "admin", "budi", "admin"]
    assert [x[3] for x in semua_status() if x[0] == p["id"]] == ["pembeli", "pembeli"]
    assert [x[3] for x in semua_status() if x[0] == q["id"]] == ["pembeli", "sistem"]
    assert semua_harga() == [(varian["id"], 35000, 40000, "budi")]


def test_waktu_riwayat_memakai_waktu_sekarang_utc_dan_sama_dengan_baris_buku(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 10, 3, 0, 0)
    r = klien.post("/produk-varian", json={"produk_id": varian["produk_id"], "berat": 5.0, "harga": 160000, "stok": 5}, headers=admin)
    assert r.status_code == 200
    o = pesan(klien, varian["id"], 2)
    bekukan(monkeypatch, 2026, 11, 12, 5, 0, 0)
    setujui_alamat(klien, admin, o["id"], 5000)
    bekukan(monkeypatch, 2026, 11, 12, 16, 59, 59)  # 23.59.59 WIB: tidak dibulatkan ke hari berikutnya
    assert bayar(klien, admin, o["id"]).status_code == 200
    bekukan(monkeypatch, 2026, 11, 13, 6, 0, 0)
    assert batalkan(klien, admin, o["id"]).status_code == 200

    with SessionLocal() as db:
        waktu_harga = [r.waktu for r in db.query(RiwayatHarga).order_by(RiwayatHarga.id)]
        waktu_status = [r.waktu for r in db.query(RiwayatStatusOrder).order_by(RiwayatStatusOrder.id)]
    assert waktu_harga == [datetime(2026, 11, 10, 3, 0, 0)]
    assert waktu_status == [
        datetime(2026, 11, 10, 3, 0, 0), datetime(2026, 11, 12, 5, 0, 0), datetime(2026, 11, 12, 16, 59, 59), datetime(2026, 11, 13, 6, 0, 0)
    ]
    # Untuk kejadian yang juga masuk buku, waktu riwayat = waktu baris buku (satu `saat` yang sama).
    penjualan, pembatalan = buku()
    assert waktu_status[2] == penjualan["waktu"] and waktu_status[3] == pembatalan["waktu"]
    with SessionLocal() as db:
        assert db.get(Order, o["id"]).dibayar_pada == waktu_status[2]
    assert all(w.microsecond == 0 for w in waktu_harga + waktu_status)


def test_waktu_riwayat_sama_persis_dengan_buku_walau_jam_terus_berjalan(klien, varian, admin, monkeypatch):
    """Jam yang dibekukan membuat dua pemanggilan `sekarang_utc()` bernilai sama, jadi tes di atas tidak bisa membedakan
    'memakai `saat` yang sama dengan buku' dari 'memanggil jam lagi'. Di sini jam maju satu detik tiap dipanggil: waktu
    riwayat hanya akan sama dengan waktu buku bila memang `saat` yang sama dipakai untuk keduanya."""
    jam = {"t": datetime(2026, 11, 12, 5, 0, 0)}

    def tik():
        jam["t"] += timedelta(seconds=1)
        return jam["t"]

    monkeypatch.setattr(waktu, "sekarang_utc", tik)
    o = pesanan_terverifikasi(klien, admin, varian["id"], 2)
    assert batalkan(klien, admin, o["id"]).status_code == 200

    with SessionLocal() as db:
        waktu_status = [r.waktu for r in db.query(RiwayatStatusOrder).order_by(RiwayatStatusOrder.id)]
        dibayar_pada = db.get(Order, o["id"]).dibayar_pada
    penjualan, pembatalan = buku()
    assert len(waktu_status) == 4 and len(set(waktu_status)) == 4  # jamnya memang berjalan: empat waktu berbeda
    assert waktu_status[2] == penjualan["waktu"] == dibayar_pada
    assert waktu_status[3] == pembatalan["waktu"]


def test_tahap_riwayat_memakai_nama_tahap_status_order():
    """Nama tahap di riwayat = nama di status_order.py (satu sumber), ditambah `dihapus`; muat di kolomnya."""
    tahap = {
        status_order.MENUNGGU_ALAMAT: "menunggu_alamat", status_order.MENUNGGU_PEMBAYARAN: "menunggu_pembayaran",
        status_order.DIKONFIRMASI: "dikonfirmasi", status_order.DITOLAK: "ditolak",
        status_order.DIBATALKAN: "dibatalkan", status_order.KEDALUWARSA: "kedaluwarsa",
    }
    assert all(konstanta == teks for konstanta, teks in tahap.items())
    assert riwayat.TAHAP_DIHAPUS == "dihapus"
    panjang = max(len(t) for t in [*tahap, riwayat.TAHAP_DIHAPUS])
    assert panjang <= RiwayatStatusOrder.__table__.c.dari_tahap.type.length
    assert (riwayat.OLEH_PEMBELI, riwayat.OLEH_SISTEM) == ("pembeli", "sistem")


# ---------------------------------------------------------------- 4. gagal menulis riwayat = seluruh perubahan batal
def _rusak_status(db, nomor_order, dari_tahap, ke_tahap, oleh, saat=None):
    """Pengganti `riwayat.catat_status` yang menghasilkan baris ditolak database (kolom wajib NULL) saat transaksi di-commit."""
    baris = RiwayatStatusOrder(nomor_order=nomor_order, dari_tahap=dari_tahap, ke_tahap=None, waktu=datetime(2026, 11, 1), oleh=oleh)
    db.add(baris)
    return baris


def _rusak_harga(db, produk_varian_id, harga_lama, harga_baru, oleh, saat=None):
    baris = RiwayatHarga(produk_varian_id=produk_varian_id, harga_lama=harga_lama, harga_baru=None, waktu=datetime(2026, 11, 1), oleh=oleh)
    db.add(baris)
    return baris


def _keadaan() -> dict:
    """Semua yang bisa berubah oleh titik tulis: pesanan, varian (harga, stok), buku, dan kedua riwayat."""
    with SessionLocal() as db:
        return dict(
            pesanan=[(o.id, o.status_konfirmasi, o.status_pembayaran, o.ongkir, o.dibayar_pada, len(o.items)) for o in db.query(Order).order_by(Order.id)],
            varian=[(x.id, x.harga, x.stok) for x in db.query(ProdukVarian).order_by(ProdukVarian.id)],
            buku=[(b["id"], b["jenis"], b["nomor_order"]) for b in buku()],
            riwayat_status=semua_status(),
            riwayat_harga=semua_harga(),
        )


# Tiap fungsi menyiapkan keadaan (dengan penulisan riwayat yang normal) dan mengembalikan `aksi`: melakukan perubahan yang
# diuji dan mengembalikan True bila perubahannya benar-benar terjadi. Dinilai dari keadaan database, bukan kode status,
# karena hapus varian massal menjawab 500 setelah commit (masalah lama di luar P2).
def _gagal_pesanan_dibuat(k):
    return lambda: k.klien_500.post("/order", json=badan(k.v["id"], 2)).status_code == 200


def _gagal_alamat_disetujui(k):
    o = pesan(k.klien, k.v["id"])
    return lambda: k.klien_500.patch(f"/order/{o['id']}/konfirmasi", json={"status_konfirmasi": "dikonfirmasi", "ongkir": 5000}, headers=k.admin).status_code == 200


def _gagal_alamat_ditolak(k):
    o = pesan(k.klien, k.v["id"])
    return lambda: k.klien_500.patch(f"/order/{o['id']}/konfirmasi", json={"status_konfirmasi": "ditolak", "ongkir": 0}, headers=k.admin).status_code == 200


def _gagal_pembayaran_diverifikasi(k):
    o = pesan(k.klien, k.v["id"])
    setujui_alamat(k.klien, k.admin, o["id"], 5000)
    return lambda: k.klien_500.patch(f"/order/{o['id']}/pembayaran", json={"status_pembayaran": "dikonfirmasi"}, headers=k.admin).status_code == 200


def _gagal_pembayaran_ditolak(k):
    o = pesan(k.klien, k.v["id"])
    setujui_alamat(k.klien, k.admin, o["id"], 5000)
    return lambda: k.klien_500.patch(f"/order/{o['id']}/pembayaran", json={"status_pembayaran": "ditolak"}, headers=k.admin).status_code == 200


def _gagal_penjualan_dibatalkan(k):
    o = pesanan_terverifikasi(k.klien, k.admin, k.v["id"], 2)
    return lambda: k.klien_500.post(f"/order/{o['id']}/batalkan-penjualan", json={"alasan": "Barang rusak", "kembalikan_stok": True}, headers=k.admin).status_code == 200


def _gagal_dibatalkan_pembeli(k):
    o = pesan(k.klien, k.v["id"])
    return lambda: k.klien_500.post(f"/order/lacak/{o['id']}/batal", headers={"X-Token-Lacak": o["token_lacak"]}).status_code == 200


def _gagal_kedaluwarsa(k):
    pesan(k.klien, k.v["id"])

    def aksi():
        try:
            return batalkan_order_kedaluwarsa(jam=-0.01) == 1
        except Exception:
            return False

    return aksi


def _gagal_dihapus_satu(k):
    o = pesan(k.klien, k.v["id"])
    return lambda: k.klien_500.delete(f"/order/{o['id']}", headers=k.admin).status_code == 200


def _gagal_dihapus_massal(k):
    a, b = pesan(k.klien, k.v["id"]), pesan(k.klien, k.v["id"])
    return lambda: k.klien_500.post("/order/hapus-massal", json={"ids": [a["id"], b["id"]]}, headers=k.admin).status_code == 200


def _gagal_hapus_varian_massal(k):
    pesan(k.klien, k.v["id"])

    def aksi():
        k.klien_500.post("/produk-varian/hapus-massal", json={"ids": [k.v["id"]], "hapus_pesanan": True}, headers=k.admin)
        with SessionLocal() as db:
            return db.get(ProdukVarian, k.v["id"]) is None

    return aksi


def _gagal_varian_dibuat(k):
    return lambda: k.klien_500.post("/produk-varian", json={"produk_id": k.v["produk_id"], "berat": 5.0, "harga": 160000, "stok": 10}, headers=k.admin).status_code == 200


def _gagal_harga_diubah(k):
    return lambda: k.klien_500.put(f"/produk-varian/{k.v['id']}", json={"produk_id": k.v["produk_id"], "berat": 1.0, "harga": 38000, "stok": 50}, headers=k.admin).status_code == 200


# (fungsi, penulis riwayat yang dirusak)
GAGAL = [
    (_gagal_pesanan_dibuat, "catat_status"),
    (_gagal_alamat_disetujui, "catat_status"),
    (_gagal_alamat_ditolak, "catat_status"),
    (_gagal_pembayaran_diverifikasi, "catat_status"),
    (_gagal_pembayaran_ditolak, "catat_status"),
    (_gagal_penjualan_dibatalkan, "catat_status"),
    (_gagal_dibatalkan_pembeli, "catat_status"),
    (_gagal_kedaluwarsa, "catat_status"),
    (_gagal_dihapus_satu, "catat_status"),
    (_gagal_dihapus_massal, "catat_status"),
    (_gagal_hapus_varian_massal, "catat_status"),
    (_gagal_varian_dibuat, "catat_harga"),
    (_gagal_harga_diubah, "catat_harga"),
]


@pytest.mark.parametrize("siapkan,penulis", GAGAL, ids=[f.__name__.removeprefix("_gagal_") for f, _ in GAGAL])
def test_kegagalan_penulisan_riwayat_membatalkan_seluruh_perubahan(klien, klien_500, varian, admin, monkeypatch, siapkan, penulis):
    k = SimpleNamespace(klien=klien, klien_500=klien_500, v=varian, admin=admin)
    aksi = siapkan(k)
    sebelum = _keadaan()

    # Penulisan riwayat gagal di database saat commit: perubahannya (status, stok, harga, buku, penghapusan) tidak boleh bertahan.
    with monkeypatch.context() as m:
        m.setattr(riwayat, penulis, _rusak_status if penulis == "catat_status" else _rusak_harga)
        assert aksi() is False
    assert _keadaan() == sebelum

    # Kontrol: tanpa kerusakan, aksi yang sama berhasil. Tanpa ini tes bisa lulus karena aksinya memang tidak pernah bisa jalan.
    assert aksi() is True
    assert _keadaan() != sebelum


# ---------------------------------------------------------------- 5. hanya bertambah, tanpa data pembeli
def test_riwayat_tidak_bisa_diubah_atau_dihapus_lewat_orm(klien, varian, admin):
    pesan(klien, varian["id"])
    assert put_varian(klien, admin, varian, 36000).status_code == 200
    status_awal, harga_awal = semua_status(), semua_harga()
    assert status_awal and harga_awal

    for kelas, kolom, nilai in ((RiwayatStatusOrder, "ke_tahap", "dihapus"), (RiwayatHarga, "harga_baru", 1)):
        with SessionLocal() as db:
            setattr(db.query(kelas).first(), kolom, nilai)
            with pytest.raises(RuntimeError, match="hanya bertambah"):
                db.commit()
            db.rollback()
            db.delete(db.query(kelas).first())
            with pytest.raises(RuntimeError, match="hanya bertambah"):
                db.commit()
            db.rollback()
    assert semua_status() == status_awal and semua_harga() == harga_awal


def test_riwayat_tanpa_data_pembeli_dan_bukan_foreign_key(klien, varian, admin):
    assert {c.name for c in RiwayatHarga.__table__.columns} == {"id", "produk_varian_id", "harga_lama", "harga_baru", "waktu", "oleh"}
    assert {c.name for c in RiwayatStatusOrder.__table__.columns} == {"id", "nomor_order", "dari_tahap", "ke_tahap", "waktu", "oleh"}
    assert not RiwayatHarga.__table__.foreign_keys and not RiwayatStatusOrder.__table__.foreign_keys

    # Isi sungguhan: pesanan dengan nama, telepon, dan alamat dilalui seluruh alurnya; tidak satu pun muncul di riwayat.
    o = pesanan_terverifikasi(klien, admin, varian["id"], 1)
    assert batalkan(klien, admin, o["id"]).status_code == 200
    assert klien.delete(f"/order/{o['id']}", headers=admin).status_code == 200
    teks = " ".join(str(v) for baris in (*semua_status(), *semua_harga()) for v in baris)
    for rahasia in ("Budi", "Santoso", TELP, "Sumberejo", "Situbondo", "Panji", "68323"):
        assert rahasia not in teks


# ---------------------------------------------------------------- 6. migrasi b7c4e9a2d513
def test_migrasi_p2_naik_turun_naik_aman_diulang_dan_tanpa_riwayat_karangan(db_sementara):
    from alembic.script import ScriptDirectory

    skrip = ScriptDirectory.from_config(bootstrap._konfigurasi_alembic())
    assert skrip.get_revision(REVISI_P2).down_revision == REVISI_P1  # satu berkas, tepat di atas migrasi P1
    assert len(skrip.get_heads()) == 1

    # Database dengan data lama (skema P1): pesanan di berbagai tahap dan varian bertarif.
    _alembic(db_sementara, "upgrade", REVISI_P1)
    _isi_data_lama(db_sementara)

    def hitung(tabel):
        with db_sementara.engine.connect() as k:
            return k.execute(text(f"SELECT COUNT(*) FROM {tabel}")).scalar_one()

    lama = {t: hitung(t) for t in ("orders", "order_items", "produk_varian", "penjualan", "penjualan_item")}
    assert lama["orders"] == 6 and lama["produk_varian"] == 2

    _alembic(db_sementara, "upgrade", "head")
    assert _versi(db_sementara) == _kepala_skrip()
    kolom, tabel = _kolom_dan_tabel(db_sementara)
    assert {"riwayat_harga", "riwayat_status_order"} <= tabel
    assert {("riwayat_harga", c) for c in ("id", "produk_varian_id", "harga_lama", "harga_baru", "waktu", "oleh")} <= kolom
    assert {("riwayat_status_order", c) for c in ("id", "nomor_order", "dari_tahap", "ke_tahap", "waktu", "oleh")} <= kolom
    assert {"ix_riwayat_harga_varian_waktu", "ix_riwayat_status_order_nomor_order_waktu"} <= _nama_indeks(db_sementara)
    assert "No new upgrade operations detected" in _alembic(db_sementara, "check")  # head = model, tanpa selisih
    # Riwayat dimulai hari migrasi: TIDAK ada baris karangan untuk pesanan dan harga yang sudah ada, dan data lama utuh.
    assert hitung("riwayat_harga") == 0 and hitung("riwayat_status_order") == 0
    assert {t: hitung(t) for t in lama} == lama

    with db_sementara.engine.begin() as k:
        k.execute(text("INSERT INTO riwayat_harga(produk_varian_id, harga_lama, harga_baru, waktu, oleh) VALUES (1, NULL, 10000, '2026-11-21 03:00:00', 'admin')"))
    _alembic(db_sementara, "downgrade", REVISI_P1)  # downgrade() berfungsi: hanya kedua tabel riwayat yang hilang
    assert _versi(db_sementara) == REVISI_P1
    kolom, tabel = _kolom_dan_tabel(db_sementara)
    assert not ({"riwayat_harga", "riwayat_status_order"} & tabel) and {"penjualan", "penjualan_item", "orders"} <= tabel
    assert not ({"ix_riwayat_harga_varian_waktu", "ix_riwayat_status_order_nomor_order_waktu"} & _nama_indeks(db_sementara))
    assert {t: hitung(t) for t in lama} == lama

    # Simulasi migrasi yang pernah terhenti di tengah (DDL MySQL tidak di-rollback): satu tabel sudah ada, tanpa indeksnya.
    with db_sementara.engine.begin() as k:
        k.execute(text(
            "CREATE TABLE riwayat_harga (id INT NOT NULL AUTO_INCREMENT, produk_varian_id INT NOT NULL, harga_lama INT NULL, "
            "harga_baru INT NOT NULL, waktu DATETIME NOT NULL, oleh VARCHAR(50) NOT NULL, PRIMARY KEY (id))"
        ))
    _alembic(db_sementara, "upgrade", "head")  # naik lagi tanpa galat "already exists"
    assert _versi(db_sementara) == _kepala_skrip()
    assert {"riwayat_harga", "riwayat_status_order"} <= _kolom_dan_tabel(db_sementara)[1]
    assert {"ix_riwayat_harga_varian_waktu", "ix_riwayat_status_order_nomor_order_waktu"} <= _nama_indeks(db_sementara)
    assert "No new upgrade operations detected" in _alembic(db_sementara, "check")
    assert hitung("riwayat_harga") == 0 and hitung("riwayat_status_order") == 0  # naik-turun-naik tidak mengarang apa pun
