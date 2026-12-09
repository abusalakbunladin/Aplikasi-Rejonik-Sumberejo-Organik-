"""P5 (tahap 3a): backend laporan di atas buku penjualan.

`GET /api/laporan/penjualan` (per varian) dan `GET /api/laporan/ringkasan` membaca BUKU (`penjualan`, `penjualan_item`), bukan tabel
`orders`. Pembatalan berupa baris negatif pada tanggal pembatalan; bulan penjualan asal tidak berubah.

Semua tes berjalan di MySQL uji (lihat conftest.py dan README-TES.md). Waktu dibekukan dengan `bekukan(...)` dari
test_buku_penjualan.py; helper alur pesanan (`pesanan_terverifikasi`, `batalkan`, `buku`, ...) dipakai ulang dari sana.
"""
from datetime import date, datetime, time, timedelta

import pytest
from sqlalchemy import func, text

from app import laporan_buku, waktu
from app.database import SessionLocal
from app.models import Order, OrderItem, Penjualan, PenjualanItem, Produk, ProdukVarian
from tests.test_buku_penjualan import (
    ALAMAT, TELP, batalkan, bayar, bekukan, buku, pesan, pesan_banyak, pesanan_terverifikasi, produk_tambahan, setujui_alamat,
)


# ---------------------------------------------------------------- bantu
def ringkasan(klien, admin, **param):
    r = klien.get("/laporan/ringkasan", params=param, headers=admin)
    assert r.status_code == 200, r.text
    return r.json()


def per_varian(klien, admin, **param):
    r = klien.get("/laporan/penjualan", params=param, headers=admin)
    assert r.status_code == 200, r.text
    return r.json()


def bulan(klien, admin, tahun, bln):
    """Ringkasan dan baris per varian untuk satu bulan kalender penuh (rentang kustom, inklusif)."""
    akhir = (date(tahun + (bln == 12), bln % 12 + 1, 1) - timedelta(days=1)).isoformat()
    param = dict(dari=date(tahun, bln, 1).isoformat(), sampai=akhir)
    return ringkasan(klien, admin, **param), per_varian(klien, admin, **param)


def tanpa_waktu(hasil):
    """Ringkasan tanpa dua field yang memang bergantung pada jam server (`diperbarui_pada`, `berjalan`)."""
    return {k: v for k, v in hasil.items() if k not in ("diperbarui_pada", "berjalan")}


def sisipkan(nomor, jenis, tanggal, items, ongkir=0, catatan=None):
    """Tulis baris buku langsung ke database (INSERT boleh; hanya UPDATE/DELETE yang dijaga). `items` = [(varian_id, nama, berat, harga, jumlah)];
    `jumlah` negatif untuk pembatalan. Waktunya 10.00 WIB pada `tanggal`."""
    with SessionLocal() as db:
        db.add(
            Penjualan(
                jenis=jenis, nomor_order=nomor, waktu=datetime.combine(tanggal, time(3)), tanggal_wib=tanggal, metode="kirim",
                subtotal=sum(h * j for _, _, _, h, j in items), ongkir=ongkir, catatan=catatan,
                items=[PenjualanItem(produk_varian_id=v, nama_produk=n, berat_kg=b, harga_satuan=h, jumlah=j) for v, n, b, h, j in items],
            )
        )
        db.commit()


def varian_baru(produk_id, berat, harga):
    with SessionLocal() as db:
        v = ProdukVarian(produk_id=produk_id, berat=berat, harga=harga, stok=50)
        db.add(v)
        db.commit()
        return v.id


# ---------------------------------------------------------------- 1. ekuivalensi dengan laporan lama
def laporan_lama():
    """Salinan kueri `laporan_penjualan` SEBELUM P5 (join ke tabel orders, kumulatif)."""
    with SessionLocal() as db:
        return [
            (r.produk_varian_id, r.nama_produk, r.berat, int(r.total_terjual), int(r.total_pendapatan))
            for r in db.query(
                ProdukVarian.id.label("produk_varian_id"),
                Produk.nama.label("nama_produk"),
                ProdukVarian.berat.label("berat"),
                func.sum(OrderItem.jumlah).label("total_terjual"),
                func.sum(OrderItem.jumlah * OrderItem.harga_saat_itu).label("total_pendapatan"),
            )
            .join(OrderItem, OrderItem.produk_varian_id == ProdukVarian.id)
            .join(Produk, Produk.id == ProdukVarian.produk_id)
            .join(Order, Order.id == OrderItem.order_id)
            .filter(Order.status_konfirmasi == "dikonfirmasi", Order.status_pembayaran == "dikonfirmasi")
            .group_by(ProdukVarian.id, Produk.nama, ProdukVarian.berat)
            .order_by(Produk.nama, ProdukVarian.berat, ProdukVarian.id)
            .all()
        ]


def test_laporan_penjualan_tanpa_pembatalan_sama_dengan_laporan_lama(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 15, 3)  # 10.00 WIB, 15 Nov: semua pesanan di bulan yang sama dengan bulan-ini
    merah = produk_tambahan("Merah", "Beras Merah", harga=20000)
    original_5kg = varian_baru(varian["produk_id"], 5.0, 150000)
    pesanan_terverifikasi(klien, admin, varian["id"], 3, ongkir=15000)
    o2 = pesan_banyak(klien, [(merah, 2), (varian["id"], 1)])
    setujui_alamat(klien, admin, o2["id"], 8000)
    assert bayar(klien, admin, o2["id"]).status_code == 200
    pesanan_terverifikasi(klien, admin, original_5kg, 1, ongkir=0)
    # Pesanan yang TIDAK boleh terhitung: alamat saja, pembayaran ditolak, belum disentuh.
    belum_bayar = pesan(klien, varian["id"], 4)
    setujui_alamat(klien, admin, belum_bayar["id"], 5000)
    ditolak = pesan(klien, merah, 5)
    setujui_alamat(klien, admin, ditolak["id"], 5000)
    assert bayar(klien, admin, ditolak["id"], "ditolak").status_code == 200
    pesan(klien, merah, 1)

    lama = laporan_lama()
    assert len(lama) == 3  # sanity: tiga varian terjual
    baru = per_varian(klien, admin)  # tanpa parameter: bulan-ini
    assert [(r["produk_varian_id"], r["nama_produk"], r["berat"], r["total_terjual"], r["total_pendapatan"]) for r in baru] == lama
    assert sum(r["total_pendapatan"] for r in baru) == 4 * 35000 + 2 * 20000 + 150000


# ---------------------------------------------------------------- 2. mengikuti buku setelah pembatalan
def test_laporan_penjualan_mengikuti_buku_setelah_pembatalan(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 10, 15, 3)
    o1 = pesanan_terverifikasi(klien, admin, varian["id"], 3, ongkir=15000)
    bekukan(monkeypatch, 2026, 10, 20, 3)
    pesanan_terverifikasi(klien, admin, varian["id"], 2, ongkir=10000)
    okt_sebelum, okt_varian_sebelum = bulan(klien, admin, 2026, 10)

    bekukan(monkeypatch, 2026, 11, 2, 18, 30)  # 3 Nov 01.30 WIB
    assert batalkan(klien, admin, o1["id"]).status_code == 200

    okt, okt_varian = bulan(klien, admin, 2026, 10)
    assert (tanpa_waktu(okt), okt_varian) == (tanpa_waktu(okt_sebelum), okt_varian_sebelum)  # bulan penjualan asal tidak berubah sedikit pun
    assert okt_sebelum["berjalan"] is True and okt["berjalan"] is False  # hanya labelnya yang berganti: Oktober kini sudah selesai
    assert okt["penjualan"] == 5 * 35000 == 175000 and okt["pembatalan"] == 0 and okt["bersih"] == 175000
    assert (okt["ongkir"], okt["total_diterima"]) == (25000, 200000)
    assert (okt["pesanan_terjual"], okt["pesanan_dibatalkan"], okt["pcs_bersih"]) == (2, 0, 5)
    assert okt["rata_rata_per_pesanan"] == 87500

    nov, nov_varian = bulan(klien, admin, 2026, 11)  # koreksi jatuh di bulan pembatalan
    assert (nov["penjualan"], nov["pembatalan"], nov["bersih"]) == (0, -105000, -105000)
    assert (nov["ongkir"], nov["total_diterima"]) == (-15000, -120000)
    assert (nov["pesanan_terjual"], nov["pesanan_dibatalkan"], nov["pcs_bersih"]) == (0, 1, -3)
    assert nov["rata_rata_per_pesanan"] is None
    (baris,) = nov_varian
    assert (baris["terjual_pcs"], baris["pembatalan_pcs"], baris["terjual_bersih_pcs"]) == (0, -3, -3)
    assert (baris["penjualan"], baris["pembatalan"], baris["penjualan_bersih"]) == (0, -105000, -105000)
    assert baris["kontribusi_persen"] is None  # total penjualan bersih <= 0: tidak ada dasar persentase
    assert (baris["total_terjual"], baris["total_pendapatan"]) == (-3, -105000)  # field lama = angka bersih dari buku

    (gabungan,) = per_varian(klien, admin, dari="2026-10-01", sampai="2026-11-30")
    assert (gabungan["terjual_pcs"], gabungan["pembatalan_pcs"], gabungan["terjual_bersih_pcs"]) == (5, -3, 2)
    assert (gabungan["penjualan"], gabungan["pembatalan"], gabungan["penjualan_bersih"]) == (175000, -105000, 70000)
    assert gabungan["kontribusi_persen"] == 100.0
    r = ringkasan(klien, admin, dari="2026-10-01", sampai="2026-11-30")
    assert (r["bersih"], r["ongkir"], r["total_diterima"], r["pesanan_terjual"], r["pesanan_dibatalkan"]) == (70000, 10000, 80000, 2, 1)


def test_angka_laporan_tidak_membaca_tabel_orders(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 10, 3)
    pesanan_terverifikasi(klien, admin, varian["id"], 3, ongkir=15000)
    sebelum = (ringkasan(klien, admin), per_varian(klien, admin))
    with SessionLocal() as db:  # rusak-rusakan tabel pesanan lewat SQL mentah: buku tidak ikut berubah
        db.execute(text("UPDATE order_items SET jumlah = 99, harga_saat_itu = 1"))
        db.execute(text("UPDATE orders SET total = 7, ongkir = 999, status_pembayaran = 'menunggu', status_konfirmasi = 'ditolak'"))
        db.commit()
    assert (ringkasan(klien, admin), per_varian(klien, admin)) == sebelum
    assert sebelum[0]["penjualan"] == 105000 and sebelum[0]["ongkir"] == 15000


# ---------------------------------------------------------------- 3. batas bulan menurut WIB
def test_batas_bulan_31_okt_2359_wib_masuk_oktober_dan_1_nov_0000_wib_masuk_november(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 10, 31, 16, 59, 59)  # 23.59.59 WIB, 31 Okt
    pesanan_terverifikasi(klien, admin, varian["id"], 1, ongkir=0)
    bekukan(monkeypatch, 2026, 10, 31, 17, 0, 0)  # 00.00.00 WIB, 1 Nov
    pesanan_terverifikasi(klien, admin, varian["id"], 2, ongkir=0)
    assert [b["tanggal_wib"] for b in buku()] == [date(2026, 10, 31), date(2026, 11, 1)]

    okt, okt_varian = bulan(klien, admin, 2026, 10)
    nov, nov_varian = bulan(klien, admin, 2026, 11)
    assert (okt["penjualan"], okt["pesanan_terjual"], okt["pcs_bersih"]) == (35000, 1, 1)
    assert (nov["penjualan"], nov["pesanan_terjual"], nov["pcs_bersih"]) == (70000, 1, 2)
    assert okt_varian[0]["terjual_pcs"] == 1 and nov_varian[0]["terjual_pcs"] == 2

    bekukan(monkeypatch, 2026, 11, 20, 5)  # preset ikut batas yang sama
    assert ringkasan(klien, admin, periode="bulan-ini")["penjualan"] == 70000
    assert ringkasan(klien, admin, periode="bulan-lalu")["penjualan"] == 35000


# ---------------------------------------------------------------- 4. filter periode
@pytest.mark.parametrize(
    "dari, sampai, penjualan, pesanan",
    [
        ("2026-11-01", "2026-11-01", 35000, 1),  # satu hari, ujung awal inklusif
        ("2026-11-30", "2026-11-30", 35000, 1),  # satu hari, ujung akhir inklusif
        ("2026-11-01", "2026-11-15", 70000, 2),  # kedua ujung inklusif
        ("2026-11-15", "2026-11-30", 70000, 2),
        ("2026-11-02", "2026-11-14", 0, 0),  # di antara penjualan: kosong
        ("2026-10-01", "2026-12-31", 105000, 3),
    ],
)
def test_filter_periode_inklusif_dan_dari_setelah_sampai_422(klien, varian, admin, monkeypatch, dari, sampai, penjualan, pesanan):
    for hari in (1, 15, 30):
        bekukan(monkeypatch, 2026, 11, hari, 3)  # 10.00 WIB
        pesanan_terverifikasi(klien, admin, varian["id"], 1, ongkir=0)

    r = ringkasan(klien, admin, dari=dari, sampai=sampai)
    assert (r["periode"], r["dari"], r["sampai"]) == ("kustom", dari, sampai)
    assert (r["penjualan"], r["pesanan_terjual"]) == (penjualan, pesanan)
    resp = klien.get("/laporan/penjualan", params=dict(dari=dari, sampai=sampai), headers=admin)
    assert resp.status_code == 200
    assert (resp.headers["X-Laporan-Dari"], resp.headers["X-Laporan-Sampai"]) == (dari, sampai)
    assert sum(b["penjualan"] for b in resp.json()) == penjualan


@pytest.mark.parametrize("jalur", ["/laporan/penjualan", "/laporan/ringkasan"])
@pytest.mark.parametrize(
    "param",
    [
        dict(dari="2026-11-30", sampai="2026-11-01"),  # dari setelah sampai
        dict(dari="2026-01-01", sampai="2027-01-02"),  # 367 hari (maksimum 366)
        dict(dari="2026-11-01"),  # hanya salah satu
        dict(sampai="2026-11-01"),
        dict(periode="bulan-ini", dari="2026-11-01", sampai="2026-11-05"),  # dua cara sekaligus
        dict(periode="kemarin"),  # preset tidak dikenal
        dict(dari="bukan-tanggal", sampai="2026-11-01"),
        dict(dari="1999-12-31", sampai="2000-01-02"),  # di luar 2000-2100
        dict(dari="2100-12-30", sampai="2101-01-01"),
    ],
)
def test_rentang_tidak_sah_ditolak_422(klien, admin, jalur, param):
    r = klien.get(jalur, params=param, headers=admin)
    assert r.status_code == 422, r.text


def test_rentang_maksimum_366_hari_diterima_dan_tanpa_parameter_memakai_bulan_ini(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 21, 3)
    assert ringkasan(klien, admin, dari="2026-01-01", sampai="2027-01-01")["sampai"] == "2027-01-01"  # tepat 366 hari
    assert ringkasan(klien, admin, dari="2024-02-29", sampai="2024-02-29")["dari"] == "2024-02-29"
    r = ringkasan(klien, admin)  # tanpa parameter
    assert (r["periode"], r["dari"], r["sampai"]) == ("bulan-ini", "2026-11-01", "2026-11-21")
    resp = klien.get("/laporan/penjualan", headers=admin)
    assert (resp.headers["X-Laporan-Dari"], resp.headers["X-Laporan-Sampai"]) == ("2026-11-01", "2026-11-21")


# ---------------------------------------------------------------- 5. preset dihitung server dalam WIB
@pytest.mark.parametrize(
    "utc, hari_ini, diperbarui",
    [
        ((2026, 11, 20, 16, 59, 59), "2026-11-20", "2026-11-20T23:59:59+07:00"),  # 23.59.59 WIB masih 20 Nov
        ((2026, 11, 20, 17, 0, 0), "2026-11-21", "2026-11-21T00:00:00+07:00"),  # 00.00.00 WIB sudah 21 Nov
        ((2026, 11, 20, 23, 0, 0), "2026-11-21", "2026-11-21T06:00:00+07:00"),  # 06.00 WIB masih 21 Nov
    ],
)
def test_preset_periode_dihitung_server_dalam_wib_melewati_tengah_malam(klien, varian, admin, monkeypatch, utc, hari_ini, diperbarui):
    bekukan(monkeypatch, *utc)
    pesanan_terverifikasi(klien, admin, varian["id"], 2, ongkir=0)
    # Klien tidak mengirim tanggal apa pun: "hari ini" murni keputusan server.
    r = ringkasan(klien, admin, periode="hari-ini")
    assert (r["periode"], r["dari"], r["sampai"], r["berjalan"]) == ("hari-ini", hari_ini, hari_ini, True)
    assert r["penjualan"] == 70000 and r["pesanan_terjual"] == 1  # penjualan tadi tepat jatuh di "hari ini"
    assert r["diperbarui_pada"] == diperbarui
    assert per_varian(klien, admin, periode="hari-ini")[0]["terjual_pcs"] == 2


def test_semua_preset_pada_dini_hari_wib_lintas_bulan_dan_lintas_tahun(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 30, 17, 30)  # 1 Des 2026 00.30 WIB (di UTC masih 30 Nov)
    harapan = {
        "hari-ini": ("2026-12-01", "2026-12-01", True),
        "7-hari": ("2026-11-25", "2026-12-01", True),
        "bulan-ini": ("2026-12-01", "2026-12-01", True),
        "bulan-lalu": ("2026-11-01", "2026-11-30", False),
        "tahun-ini": ("2026-01-01", "2026-12-01", True),
    }
    for nama, (dari, sampai, berjalan) in harapan.items():
        r = ringkasan(klien, admin, periode=nama)
        assert (r["periode"], r["dari"], r["sampai"], r["berjalan"]) == (nama, dari, sampai, berjalan), nama
    assert ringkasan(klien, admin)["periode"] == "bulan-ini"  # bawaan

    bekukan(monkeypatch, 2026, 12, 31, 17, 0)  # 1 Jan 2027 00.00 WIB
    assert [ringkasan(klien, admin, periode=p)["dari"] for p in ("hari-ini", "bulan-ini", "bulan-lalu", "tahun-ini")] == [
        "2027-01-01", "2027-01-01", "2026-12-01", "2027-01-01",
    ]
    assert ringkasan(klien, admin, periode="tahun-ini")["pembanding"]["dari"] == "2026-01-01"


# ---------------------------------------------------------------- 6. ongkir dan total diterima
def test_ongkir_dan_total_diterima_terpisah_dan_ambil_sendiri_nol(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 10, 3)
    merah = produk_tambahan("Merah", "Beras Merah", harga=20000)
    kirim = pesanan_terverifikasi(klien, admin, varian["id"], 3, ongkir=15000)
    ambil = pesan(klien, varian["id"], 1, metode="ambil")
    setujui_alamat(klien, admin, ambil["id"])
    assert bayar(klien, admin, ambil["id"]).status_code == 200
    campur = pesan_banyak(klien, [(varian["id"], 1), (merah, 1)])  # DUA item: ongkir tidak boleh terhitung dua kali
    setujui_alamat(klien, admin, campur["id"], 8000)
    assert bayar(klien, admin, campur["id"]).status_code == 200

    r = ringkasan(klien, admin, periode="bulan-ini")
    assert r["penjualan"] == 105000 + 35000 + 55000 == 195000  # produk saja: ongkir TIDAK ikut
    assert (r["ongkir"], r["bersih"], r["total_diterima"]) == (23000, 195000, 218000)
    assert r["pesanan_terjual"] == 3 and r["rata_rata_per_pesanan"] == 65000
    assert {b["nomor_order"]: b["ongkir"] for b in buku()} == {kirim["id"]: 15000, ambil["id"]: 0, campur["id"]: 8000}  # ambil sendiri: 0
    assert sum(b["penjualan_bersih"] for b in per_varian(klien, admin)) == 195000  # laporan per varian juga tanpa ongkir

    bekukan(monkeypatch, 2026, 11, 11, 3)  # pembatalan membawa ongkirnya sebagai angka negatif
    assert batalkan(klien, admin, kirim["id"]).status_code == 200
    r = ringkasan(klien, admin, periode="bulan-ini")
    assert (r["penjualan"], r["pembatalan"], r["bersih"]) == (195000, -105000, 90000)
    assert (r["ongkir"], r["total_diterima"]) == (8000, 98000)  # 15.000 + 0 + 8.000 - 15.000
    assert (r["pesanan_terjual"], r["pesanan_dibatalkan"]) == (3, 1)


# ---------------------------------------------------------------- 7. varian diganti nama / dihapus
def test_varian_diganti_nama_tetap_satu_baris_dengan_nama_terbaru(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 5, 3)
    o1 = pesanan_terverifikasi(klien, admin, varian["id"], 2, ongkir=0)
    with SessionLocal() as db:
        db.get(Produk, varian["produk_id"]).nama = "Original Premium"
        db.commit()
    bekukan(monkeypatch, 2026, 11, 10, 3)
    o2 = pesanan_terverifikasi(klien, admin, varian["id"], 1, ongkir=0)
    assert {i["nama_produk"] for b in buku() for i in b["items"]} == {"Original", "Original Premium"}  # buku menyimpan dua nama
    with SessionLocal() as db:  # diganti lagi SESUDAH penjualan terakhir: nama di tabel (terbaru) berbeda dari salinan terakhir di buku
        db.get(Produk, varian["produk_id"]).nama = "Beras Original 2026"
        db.commit()

    (baris,) = per_varian(klien, admin, periode="bulan-ini")  # tetap SATU baris (dikelompokkan menurut id varian, bukan nama)
    assert baris["produk_varian_id"] == varian["id"] and baris["nama_produk"] == "Beras Original 2026"  # nama TERBARU dari tabel produk
    assert (baris["terjual_pcs"], baris["penjualan"]) == (3, 105000)

    # Varian dihapus (setelah penjualannya dibatalkan dan pesanannya dihapus): nama dari salinan TERAKHIR di buku.
    bekukan(monkeypatch, 2026, 11, 12, 3)
    for o in (o1, o2):
        assert batalkan(klien, admin, o["id"]).status_code == 200
        assert klien.delete(f"/order/{o['id']}", headers=admin).status_code == 200
    assert klien.delete(f"/produk-varian/{varian['id']}", headers=admin).status_code == 200
    (baris,) = per_varian(klien, admin, periode="bulan-ini")
    assert (baris["nama_produk"], baris["berat"]) == ("Original Premium", 1.0)  # salinan terakhir di buku, bukan "Original" (salinan pertama)
    assert (baris["terjual_pcs"], baris["pembatalan_pcs"], baris["terjual_bersih_pcs"]) == (3, -3, 0)


# ---------------------------------------------------------------- 8. data isi ulang = perkiraan
def test_data_isi_ulang_menandai_bulan_sebagai_perkiraan(klien, varian, admin, monkeypatch):
    item = lambda jumlah: [(varian["id"], "Original", 1.0, 35000, jumlah)]  # noqa: E731
    sisipkan(101, "penjualan", date(2026, 9, 10), item(2), catatan="isi ulang")  # hasil isi ulang migrasi tahap 1
    sisipkan(102, "penjualan", date(2026, 10, 5), item(3))  # ditulis aplikasi: angka pasti

    assert bulan(klien, admin, 2026, 9)[0]["perkiraan"] is True
    assert bulan(klien, admin, 2026, 10)[0]["perkiraan"] is False
    assert ringkasan(klien, admin, dari="2026-09-01", sampai="2026-10-31")["perkiraan"] is True  # satu baris isi ulang cukup
    assert ringkasan(klien, admin, dari="2026-09-11", sampai="2026-09-30")["perkiraan"] is False  # rentang di luar tanggal baris itu

    bekukan(monkeypatch, 2026, 10, 20, 3)  # bulan-ini (Okt, pasti) dibanding 1-20 Sep (memuat isi ulang)
    r = ringkasan(klien, admin, periode="bulan-ini")
    assert r["perkiraan"] is False and r["pembanding"]["perkiraan"] is True
    assert (r["pembanding"]["dari"], r["pembanding"]["sampai"]) == ("2026-09-01", "2026-09-20")


# ---------------------------------------------------------------- 9. perubahan persen
def test_perubahan_persen_dengan_pembanding_nol_menjadi_kosong(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 10, 20, 3)
    item = lambda harga, jumlah: [(varian["id"], "Original", 1.0, harga, jumlah)]  # noqa: E731
    sisipkan(1, "penjualan", date(2026, 10, 5), item(50000, 3))  # Okt 1-20: Rp150.000

    r = ringkasan(klien, admin, periode="bulan-ini")
    assert (r["bandingkan"], r["pembanding"]["nilai"], r["pembanding"]["perubahan_persen"]) == ("tanggal-sama-bulan-lalu", 0, None)  # "—", bukan 0 atau tak hingga

    sisipkan(2, "penjualan", date(2026, 9, 8), item(50000, 2))  # 1-20 Sep: Rp100.000 -> naik 50%
    r = ringkasan(klien, admin, periode="bulan-ini")
    assert (r["pembanding"]["nilai"], r["pembanding"]["perubahan_persen"]) == (100000, 50.0)
    sisipkan(3, "penjualan", date(2026, 9, 25), item(50000, 4))  # 25 Sep di luar 1-20 Sep: tidak ikut pembanding
    assert ringkasan(klien, admin, periode="bulan-ini")["pembanding"]["nilai"] == 100000

    # Pembanding NEGATIF (Agustus hanya berisi pembatalan) dibagi nilai mutlaknya: (150.000 - (-100.000)) / 100.000 = +250%.
    sisipkan(4, "pembatalan", date(2026, 8, 3), item(50000, -2))  # 1-20 Agu: -Rp100.000
    sisipkan(5, "penjualan", date(2026, 9, 15), item(50000, 1))  # 1-20 Sep menjadi Rp100.000 + Rp50.000
    bekukan(monkeypatch, 2026, 9, 20, 3)
    r = ringkasan(klien, admin, periode="bulan-ini")
    assert (r["bersih"], r["pembanding"]["nilai"], r["pembanding"]["perubahan_persen"]) == (150000, -100000, 250.0)


@pytest.mark.parametrize(
    "sekarang, pembanding, harapan",
    [
        (449, 400, 12.3),  # 12,25 persis -> naik ke 12,3 (setengah menjauhi nol; round() Python akan memberi 12,2)
        (351, 400, -12.3),  # -12,25 -> -12,3 (menjauhi nol, simetris)
        (4, 3, 33.3),
        (3, 3, 0.0),
        (0, 5, -100.0),
        (10, 0, None),
        (0, 0, None),
        (50000, -100000, 150.0),  # pembanding negatif: dibagi nilai mutlaknya
        (-50000, -100000, 50.0),
    ],
)
def test_pembulatan_perubahan_persen_satu_desimal_setengah_menjauhi_nol(sekarang, pembanding, harapan):
    assert laporan_buku.perubahan_persen(sekarang, pembanding) == harapan


def test_pembulatan_kontribusi_persen_dan_rata_rata():
    assert laporan_buku.kontribusi_persen(1, 16) == 6.3  # 6,25
    assert laporan_buku.kontribusi_persen(1, 8) == 12.5
    assert laporan_buku.kontribusi_persen(105000, 145000) == 72.4
    assert laporan_buku.kontribusi_persen(5, 0) is None and laporan_buku.kontribusi_persen(5, -10) is None  # total <= 0
    assert laporan_buku.kontribusi_persen(-10, 100) == -10.0  # kontribusi varian bersih negatif tetap dilaporkan apa adanya
    assert laporan_buku.rata_rata_bulat(45001, 2) == 22501  # 22.500,5 -> naik
    assert laporan_buku.rata_rata_bulat(100, 3) == 33
    assert laporan_buku.rata_rata_bulat(0, 0) is None


def test_kontribusi_urutan_baris_dan_rata_rata_per_pesanan(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 10, 3)
    merah = produk_tambahan("Beras Merah", "Beras Merah", harga=20000)
    pesanan_terverifikasi(klien, admin, varian["id"], 3, ongkir=0)  # Original: 105.000
    pesanan_terverifikasi(klien, admin, merah, 2, ongkir=0)  # Beras Merah: 40.000
    baris = per_varian(klien, admin)
    assert [b["nama_produk"] for b in baris] == ["Beras Merah", "Original"]  # urut nama, bukan nilai
    assert [b["kontribusi_persen"] for b in baris] == [27.6, 72.4]
    assert ringkasan(klien, admin)["rata_rata_per_pesanan"] == 72500  # 145.000 / 2

    bekukan(monkeypatch, 2026, 11, 11, 3)  # hari berikutnya: belum ada pesanan
    ringkas_kosong = ringkasan(klien, admin, periode="hari-ini")
    assert ringkas_kosong["rata_rata_per_pesanan"] is None and ringkas_kosong["pesanan_terjual"] == 0


def test_rata_rata_per_pesanan_dibulatkan_ke_rupiah_bulat(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 10, 3)
    murah = produk_tambahan("Murah", None, harga=10001)
    pesanan_terverifikasi(klien, admin, varian["id"], 1, ongkir=0)  # 35.000
    pesanan_terverifikasi(klien, admin, murah, 1, ongkir=0)  # 10.001 -> total 45.001 / 2 = 22.500,5
    assert ringkasan(klien, admin)["rata_rata_per_pesanan"] == 22501


# ---------------------------------------------------------------- helper periode (murni)
@pytest.mark.parametrize(
    "nama, hari_ini, dari, sampai",
    [
        ("hari-ini", date(2026, 11, 21), date(2026, 11, 21), date(2026, 11, 21)),
        ("7-hari", date(2026, 11, 21), date(2026, 11, 15), date(2026, 11, 21)),  # hari ini + 6 hari sebelumnya = 7 hari
        ("7-hari", date(2026, 3, 3), date(2026, 2, 25), date(2026, 3, 3)),  # lintas bulan
        ("bulan-ini", date(2026, 11, 21), date(2026, 11, 1), date(2026, 11, 21)),  # sampai HARI INI, bukan akhir bulan
        ("bulan-lalu", date(2026, 11, 21), date(2026, 10, 1), date(2026, 10, 31)),
        ("bulan-lalu", date(2027, 1, 15), date(2026, 12, 1), date(2026, 12, 31)),  # lintas tahun
        ("bulan-lalu", date(2028, 3, 10), date(2028, 2, 1), date(2028, 2, 29)),  # kabisat
        ("tahun-ini", date(2026, 11, 21), date(2026, 1, 1), date(2026, 11, 21)),
    ],
)
def test_rentang_preset(nama, hari_ini, dari, sampai):
    r = waktu.rentang_preset(nama, hari_ini)
    assert (r.nama, r.dari, r.sampai) == (nama, dari, sampai)
    assert r.sampai_berikutnya == sampai + timedelta(days=1)  # batas eksklusif untuk `<`


@pytest.mark.parametrize(
    "nama, hari_ini, cara, dari, sampai",
    [
        ("bulan-ini", date(2026, 11, 21), "tanggal-sama-bulan-lalu", date(2026, 10, 1), date(2026, 10, 21)),
        ("bulan-ini", date(2026, 3, 31), "tanggal-sama-bulan-lalu", date(2026, 2, 1), date(2026, 2, 28)),  # Februari lebih pendek: dipotong
        ("bulan-ini", date(2026, 10, 31), "tanggal-sama-bulan-lalu", date(2026, 9, 1), date(2026, 9, 30)),
        ("bulan-ini", date(2026, 1, 15), "tanggal-sama-bulan-lalu", date(2025, 12, 1), date(2025, 12, 15)),  # lintas tahun
        ("7-hari", date(2026, 11, 21), "periode-sebelumnya", date(2026, 11, 8), date(2026, 11, 14)),
        ("hari-ini", date(2026, 11, 21), "periode-sebelumnya", date(2026, 11, 20), date(2026, 11, 20)),
        ("bulan-lalu", date(2026, 11, 21), "bulan-sebelumnya", date(2026, 9, 1), date(2026, 9, 30)),
        ("tahun-ini", date(2026, 11, 21), "tanggal-sama-tahun-lalu", date(2025, 1, 1), date(2025, 11, 21)),
        ("tahun-ini", date(2028, 2, 29), "tanggal-sama-tahun-lalu", date(2027, 1, 1), date(2027, 2, 28)),  # 29 Feb -> 28 Feb
    ],
)
def test_rentang_pembanding_preset(nama, hari_ini, cara, dari, sampai):
    hasil_cara, banding = waktu.rentang_pembanding(waktu.rentang_preset(nama, hari_ini))
    assert (hasil_cara, banding.dari, banding.sampai) == (cara, dari, sampai)


def test_rentang_pembanding_kustom_sama_panjang_tepat_sebelumnya():
    r = waktu.rentang_kustom(date(2026, 11, 10), date(2026, 11, 19))  # 10 hari
    cara, banding = waktu.rentang_pembanding(r)
    assert (cara, banding.dari, banding.sampai) == ("periode-sebelumnya", date(2026, 10, 31), date(2026, 11, 9))
    assert banding.jumlah_hari == r.jumlah_hari == 10
    r = waktu.rentang_kustom(date(2026, 11, 1), date(2026, 11, 30))  # kustom yang kebetulan satu bulan penuh: tetap mengikuti aturan kustom
    assert waktu.rentang_pembanding(r)[1].dari == date(2026, 10, 2)  # 30 hari: 2 Okt - 31 Okt
    with pytest.raises(ValueError):
        waktu.rentang_kustom(date(2026, 11, 2), date(2026, 11, 1))
    with pytest.raises(ValueError):
        waktu.rentang_preset("kemarin", date(2026, 11, 21))


# ---------------------------------------------------------------- tanpa data pribadi pembeli
KUNCI_RINGKASAN = {
    "periode", "dari", "sampai", "bandingkan", "berjalan", "penjualan", "pembatalan", "bersih", "ongkir", "total_diterima",
    "pesanan_terjual", "pesanan_dibatalkan", "pcs_bersih", "rata_rata_per_pesanan", "perkiraan", "pembanding", "diperbarui_pada",
}
KUNCI_VARIAN = {
    "produk_varian_id", "nama_produk", "berat", "terjual_pcs", "pembatalan_pcs", "terjual_bersih_pcs", "penjualan", "pembatalan",
    "penjualan_bersih", "kontribusi_persen", "total_terjual", "total_pendapatan",
}


def test_laporan_tidak_memuat_data_pribadi_pembeli_dan_kuncinya_sesuai_kontrak(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 10, 3)
    pesanan_terverifikasi(klien, admin, varian["id"], 2, ongkir=9000)
    r1 = klien.get("/laporan/ringkasan", headers=admin)
    r2 = klien.get("/laporan/penjualan", headers=admin)
    for teks in (r1.text, r2.text):
        for rahasia in ("Budi Santoso", TELP, ALAMAT["nama_jalan"], ALAMAT["kode_pos"], ALAMAT["kecamatan"]):
            assert rahasia not in teks
    assert set(r1.json()) == KUNCI_RINGKASAN
    assert set(r1.json()["pembanding"]) == {"dari", "sampai", "nilai", "perubahan_persen", "perkiraan"}
    assert [set(b) for b in r2.json()] == [KUNCI_VARIAN]


# ---------------------------------------------------------------- 10. wajib login
@pytest.mark.parametrize(
    "jalur",
    [
        "/laporan/penjualan",
        "/laporan/ringkasan",
        "/laporan/stok-rendah",
        "/laporan/penjualan?periode=7-hari",
        "/laporan/ringkasan?dari=2026-11-01&sampai=2026-11-30",
        "/laporan/ringkasan?dari=2026-11-30&sampai=2026-11-01",  # parameter salah pun: login diperiksa lebih dulu (401, bukan 422)
        "/laporan/penjualan?periode=ngawur",
    ],
)
def test_semua_endpoint_laporan_wajib_login_401(klien, admin, jalur):
    assert klien.get(jalur).status_code == 401
    assert klien.get(jalur, headers={"Authorization": "Bearer token-palsu"}).status_code == 401
    assert klien.get(jalur, headers=admin).status_code in (200, 422)  # sanity: dengan login, jalurnya ada
