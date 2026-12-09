"""Tahap pesanan: Menunggu Alamat -> Menunggu Pembayaran -> Dikonfirmasi (plus Ditolak / Dibatalkan / Kedaluwarsa).

Pesanan yang alamatnya sudah disetujui tetapi belum dibayar TIDAK BOLEH tampil atau dihitung sebagai Dikonfirmasi."""
import pytest

from app.database import SessionLocal
from app.kedaluwarsa import batalkan_order_kedaluwarsa
from app.models import Order, ProdukVarian
from app.status_order import tahap_order

TELP = "081234567890"
ALAMAT = dict(provinsi="Jawa Timur", kota="Kabupaten Situbondo", kecamatan="Panji", kode_pos="68323", nama_jalan="Jl. Raya Sumberejo No. 10")


def badan(varian_id, jumlah=1, **ubah):
    data = dict(nama_pembeli="Budi Santoso", no_telepon=TELP, metode="kirim", items=[{"produk_varian_id": varian_id, "jumlah": jumlah}], **ALAMAT)
    data.update(ubah)
    return data


def stok(varian_id):
    with SessionLocal() as db:
        return db.get(ProdukVarian, varian_id).stok


def setujui(klien, admin, oid, ongkir=0):
    return klien.patch(f"/order/{oid}/konfirmasi", json={"status_konfirmasi": "dikonfirmasi", "ongkir": ongkir}, headers=admin)


def pembayaran(klien, admin, oid, status):
    return klien.patch(f"/order/{oid}/pembayaran", json={"status_pembayaran": status}, headers=admin)


def tahap_di_admin(klien, admin, oid):
    return next(o["tahap"] for o in klien.get("/order", headers=admin).json() if o["id"] == oid)


def total_terjual(klien, admin):
    return sum(x["total_terjual"] for x in klien.get("/laporan/penjualan", headers=admin).json())


@pytest.mark.parametrize(
    "konfirmasi,bayar,hasil",
    [
        ("menunggu", "menunggu", "menunggu_alamat"),
        ("dikonfirmasi", "menunggu", "menunggu_pembayaran"),
        ("dikonfirmasi", "dikonfirmasi", "dikonfirmasi"),
        ("dikonfirmasi", "ditolak", "ditolak"),
        ("ditolak", "ditolak", "ditolak"),
        ("dibatalkan", "menunggu", "dibatalkan"),
        ("kedaluwarsa", "menunggu", "kedaluwarsa"),
        (None, None, "menunggu_alamat"),
    ],
)
def test_tahap_order_dari_dua_status(konfirmasi, bayar, hasil):
    assert tahap_order(konfirmasi, bayar) == hasil


@pytest.mark.parametrize("metode,ongkir", [("kirim", 12000), ("ambil", 0)])
def test_alur_tiga_tahap_sampai_dikonfirmasi(klien, varian, admin, metode, ongkir):
    awal = stok(varian["id"])
    o = klien.post("/order", json=badan(varian["id"], 2, metode=metode)).json()
    assert o["tahap"] == "menunggu_alamat"
    assert stok(varian["id"]) == awal - 2

    # Admin menyetujui alamat / pengambilan: pindah ke Menunggu Pembayaran, BELUM terjual.
    r = setujui(klien, admin, o["id"], ongkir)
    assert r.status_code == 200 and r.json()["tahap"] == "menunggu_pembayaran"
    assert tahap_di_admin(klien, admin, o["id"]) == "menunggu_pembayaran"
    assert total_terjual(klien, admin) == 0
    assert stok(varian["id"]) == awal - 2  # stok tetap ditahan selama menunggu pembayaran
    lacak = klien.get(f"/order/lacak/{o['id']}", headers={"X-Token-Lacak": o["token_lacak"]}).json()
    assert lacak["tahap"] == "menunggu_pembayaran"

    # Admin memverifikasi bukti pembayaran: baru Dikonfirmasi dan masuk laporan.
    r = pembayaran(klien, admin, o["id"], "dikonfirmasi")
    assert r.status_code == 200 and r.json()["tahap"] == "dikonfirmasi"
    assert total_terjual(klien, admin) == 2
    assert stok(varian["id"]) == awal - 2


def test_pembayaran_tidak_bisa_diverifikasi_sebelum_alamat_disetujui(klien, varian, admin):
    o = klien.post("/order", json=badan(varian["id"])).json()
    assert pembayaran(klien, admin, o["id"], "dikonfirmasi").status_code == 409
    assert tahap_di_admin(klien, admin, o["id"]) == "menunggu_alamat"


def test_alamat_ditolak_menjadi_ditolak_dan_stok_kembali(klien, varian, admin):
    awal = stok(varian["id"])
    o = klien.post("/order", json=badan(varian["id"], 3)).json()
    r = klien.patch(f"/order/{o['id']}/konfirmasi", json={"status_konfirmasi": "ditolak", "ongkir": 0}, headers=admin)
    assert r.status_code == 200 and r.json()["tahap"] == "ditolak"
    assert stok(varian["id"]) == awal


def test_pembayaran_ditolak_menjadi_ditolak_dan_stok_kembali(klien, varian, admin):
    awal = stok(varian["id"])
    o = klien.post("/order", json=badan(varian["id"], 3)).json()
    assert setujui(klien, admin, o["id"], 5000).json()["tahap"] == "menunggu_pembayaran"
    r = pembayaran(klien, admin, o["id"], "ditolak")
    assert r.status_code == 200 and r.json()["tahap"] == "ditolak"
    assert stok(varian["id"]) == awal
    assert total_terjual(klien, admin) == 0


def test_dibatalkan_pembeli_dan_kedaluwarsa(klien, varian, admin):
    awal = stok(varian["id"])
    batal = klien.post("/order", json=badan(varian["id"], 1)).json()
    r = klien.post(f"/order/lacak/{batal['id']}/batal", headers={"X-Token-Lacak": batal["token_lacak"]})
    assert r.status_code == 200 and r.json()["tahap"] == "dibatalkan"

    lewat = klien.post("/order", json=badan(varian["id"], 2)).json()
    assert batalkan_order_kedaluwarsa(jam=-0.01) == 1
    assert tahap_di_admin(klien, admin, lewat["id"]) == "kedaluwarsa"
    assert stok(varian["id"]) == awal


def test_hapus_pesanan_menunggu_pembayaran_mengembalikan_stok(klien, varian, admin):
    awal = stok(varian["id"])
    o = klien.post("/order", json=badan(varian["id"], 4, metode="ambil")).json()
    assert setujui(klien, admin, o["id"]).status_code == 200
    assert stok(varian["id"]) == awal - 4
    r = klien.delete(f"/order/{o['id']}", headers=admin)
    assert r.status_code == 200 and r.json()["stok_dikembalikan"] is True
    assert stok(varian["id"]) == awal
    with SessionLocal() as db:
        assert db.query(Order).count() == 0
