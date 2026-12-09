"""Kartu Produk Unggulan menampilkan ukuran dan harga varian paling laku bersih."""

from app.database import SessionLocal
from app.models import ProdukVarian

ALAMAT = dict(
    provinsi="Jawa Timur",
    kota="Kabupaten Situbondo",
    kecamatan="Panji",
    kode_pos="68323",
    nama_jalan="Jl. Raya Sumberejo No. 10",
)


def buat_pesanan(klien, varian_id, jumlah):
    respons = klien.post(
        "/order",
        json={
            "nama_pembeli": "Budi Santoso",
            "no_telepon": "081234567890",
            "metode": "kirim",
            "items": [{"produk_varian_id": varian_id, "jumlah": jumlah}],
            **ALAMAT,
        },
    )
    assert respons.status_code == 200, respons.text
    return respons.json()


def verifikasi_pembayaran(klien, admin, order_id):
    respons = klien.patch(
        f"/order/{order_id}/konfirmasi",
        json={"status_konfirmasi": "dikonfirmasi", "ongkir": 0},
        headers=admin,
    )
    assert respons.status_code == 200, respons.text
    respons = klien.patch(
        f"/order/{order_id}/pembayaran",
        json={"status_pembayaran": "dikonfirmasi"},
        headers=admin,
    )
    assert respons.status_code == 200, respons.text


def test_beranda_memakai_varian_terlaris_bersih_dan_mengabaikan_pesanan_belum_dibayar(klien, varian, admin):
    # Produk contoh dari fixture memiliki varian 1 kg. Tambahkan varian 2 kg dengan harga berbeda.
    respons = klien.post(
        "/produk-varian",
        json={"produk_id": varian["produk_id"], "berat": 2.0, "harga": 64000, "stok": 50},
        headers=admin,
    )
    assert respons.status_code == 200, respons.text
    varian_2kg = respons.json()["id"]

    # Riwayat terverifikasi: 1 kg terjual 4 pcs; 2 kg terjual 8 pcs.
    order_1kg = buat_pesanan(klien, varian["id"], 4)
    verifikasi_pembayaran(klien, admin, order_1kg["id"])
    order_2kg = buat_pesanan(klien, varian_2kg, 8)
    verifikasi_pembayaran(klien, admin, order_2kg["id"])
    order_2kg_dibatalkan = buat_pesanan(klien, varian_2kg, 2)
    verifikasi_pembayaran(klien, admin, order_2kg_dibatalkan["id"])

    # Satu pesanan 2 pcs dibatalkan; penjualan bersih 2 kg tetap 8 pcs, di atas 1 kg (4 pcs).
    batal = klien.post(
        f"/order/{order_2kg_dibatalkan['id']}/batalkan-penjualan",
        json={"alasan_kode": "pembeli_membatalkan", "kembalikan_stok": True},
        headers=admin,
    )
    assert batal.status_code == 200, batal.text
    # Pesanan belum dibayar tidak masuk hitungan popularitas.
    buat_pesanan(klien, varian["id"], 10)

    unggulan = klien.get("/produk/unggulan")
    assert unggulan.status_code == 200, unggulan.text
    produk = next(p for p in unggulan.json() if p["id"] == varian["produk_id"])
    assert produk["varian_terlaris"] == {
        "id": varian_2kg,
        "berat": 2.0,
        "harga": 64000,
        "jumlah_terjual": 8,
        "berdasarkan_pesanan": True,
    }


def test_varian_yang_belum_pernah_terjual_tidak_menggeser_varian_yang_sudah_terjual(klien, varian, admin):
    # Tambahkan ukuran 2 kg yang belum pernah terjual; produk unggulan tetap menonjolkan ukuran 1 kg yang memiliki riwayat.
    with SessionLocal() as db:
        v_lebih_besar = ProdukVarian(produk_id=varian["produk_id"], berat=2.0, harga=64000, stok=50)
        db.add(v_lebih_besar)
        db.commit()
    order = buat_pesanan(klien, varian["id"], 1)
    verifikasi_pembayaran(klien, admin, order["id"])

    unggulan = klien.get("/produk/unggulan")
    assert unggulan.status_code == 200, unggulan.text
    produk = next(p for p in unggulan.json() if p["id"] == varian["produk_id"])
    assert produk["varian_terlaris"]["berat"] == 1.0
    assert produk["varian_terlaris"]["harga"] == 35000
    assert produk["varian_terlaris"]["berdasarkan_pesanan"] is True
