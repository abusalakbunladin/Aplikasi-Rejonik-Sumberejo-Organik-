"""P7: laporan bulanan, rincian bulan, pembatalan, dan sudut pandang penjualan asal."""
from datetime import date, datetime

from app.database import SessionLocal
from app.models import Penjualan, PenjualanItem, RiwayatStatusOrder
from tests.test_buku_penjualan import batalkan, bekukan, pesanan_terverifikasi
from tests.test_laporan_buku import sisipkan


def bulanan(klien, admin, **params):
    r = klien.get("/laporan/penjualan-bulanan", params=params, headers=admin)
    assert r.status_code == 200, r.text
    return r.json()


def test_pembatalan_lintas_bulan_bulan_lama_utuh_bulan_baru_negatif(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 10, 15, 3)  # 10.00 WIB
    order = pesanan_terverifikasi(klien, admin, varian["id"], 3, ongkir=15000)
    bekukan(monkeypatch, 2026, 11, 3, 3)
    r_batal = batalkan(
        klien, admin, order["id"], alasan_kode="barang_rusak", kembalikan_stok=True,
    )
    assert r_batal.status_code == 200, r_batal.text

    respons = bulanan(klien, admin, tahun=2026)
    assert len(respons["data"]) == 12
    oktober = next(x for x in respons["data"] if x["bulan"] == "2026-10")
    november = next(x for x in respons["data"] if x["bulan"] == "2026-11")
    assert {k: oktober[k] for k in (
        "penjualan", "pembatalan", "bersih", "ongkir", "total_diterima",
        "pesanan_terjual", "pesanan_dibatalkan", "pcs_bersih", "status",
    )} == {
        "penjualan": 105000, "pembatalan": 0, "bersih": 105000, "ongkir": 15000,
        "total_diterima": 120000, "pesanan_terjual": 1, "pesanan_dibatalkan": 0,
        "pcs_bersih": 3, "status": "selesai",
    }
    assert {k: november[k] for k in (
        "penjualan", "pembatalan", "bersih", "ongkir", "total_diterima",
        "pesanan_terjual", "pesanan_dibatalkan", "pcs_bersih", "status",
    )} == {
        "penjualan": 0, "pembatalan": -105000, "bersih": -105000, "ongkir": -15000,
        "total_diterima": -120000, "pesanan_terjual": 0, "pesanan_dibatalkan": 1,
        "pcs_bersih": -3, "status": "berjalan",
    }
    assert oktober["perkiraan"] is False and november["perkiraan"] is False
    assert respons["analisis"] == {
        "kembalikan_ke_asal": False,
        "pembukuan_diubah": False,
        "rekap_tutup_bulan_diubah": False,
    }


def test_penjualan_bulanan_selalu_12_baris_dan_bulan_kosong_bernilai_nol(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 5, 20, 3)
    sisipkan(7001, "penjualan", date(2026, 1, 5), [(varian["id"], "Original", 1.0, 35000, 2)], ongkir=5000)
    data = bulanan(klien, admin, tahun=2026)["data"]
    assert len(data) == 12
    jan = next(x for x in data if x["bulan"] == "2026-01")
    feb = next(x for x in data if x["bulan"] == "2026-02")
    mar = next(x for x in data if x["bulan"] == "2026-03")
    assert (jan["penjualan"], jan["ongkir"], jan["total_diterima"]) == (70000, 5000, 75000)
    assert feb["status"] == "selesai" and feb["penjualan"] == 0 and feb["pcs_bersih"] == 0
    assert mar["status"] == "selesai" and mar["penjualan"] == 0


def test_bulan_sebelum_buku_pertama_dan_setelah_bulan_berjalan_ditandai(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 20, 3)
    sisipkan(7002, "penjualan", date(2026, 11, 5), [(varian["id"], "Original", 1.0, 35000, 1)])
    data = bulanan(klien, admin, tahun=2026)["data"]
    oktober = next(x for x in data if x["bulan"] == "2026-10")
    november = next(x for x in data if x["bulan"] == "2026-11")
    desember = next(x for x in data if x["bulan"] == "2026-12")
    assert oktober["status"] == "belum_ada_data"
    assert oktober["penjualan"] is None and oktober["perkiraan"] is None
    assert november["status"] == "berjalan"
    assert desember["status"] == "belum_terjadi"
    assert desember["penjualan"] is None and desember["total_diterima"] is None


def test_batas_bulan_wib_235959_tanggal_31_dan_000000_tanggal_1(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 10, 31, 16, 59, 59)  # 23:59:59 WIB
    pesanan_terverifikasi(klien, admin, varian["id"], 1, ongkir=0)
    bekukan(monkeypatch, 2026, 10, 31, 17, 0, 0)  # 1 Nov 00:00:00 WIB
    pesanan_terverifikasi(klien, admin, varian["id"], 2, ongkir=0)
    bekukan(monkeypatch, 2026, 11, 15, 3)
    data = bulanan(klien, admin, tahun=2026)["data"]
    oktober = next(x for x in data if x["bulan"] == "2026-10")
    november = next(x for x in data if x["bulan"] == "2026-11")
    assert (oktober["penjualan"], oktober["pcs_bersih"], oktober["pesanan_terjual"]) == (35000, 1, 1)
    assert (november["penjualan"], november["pcs_bersih"], november["pesanan_terjual"]) == (70000, 2, 1)


def test_opsi_kembalikan_ke_asal_hanya_mengubah_pandangan_analisis(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 10, 15, 3)
    order = pesanan_terverifikasi(klien, admin, varian["id"], 3, ongkir=15000)
    bekukan(monkeypatch, 2026, 11, 3, 3)
    assert batalkan(klien, admin, order["id"], alasan_kode="salah_kirim").status_code == 200

    normal = bulanan(klien, admin, tahun=2026)
    asal = bulanan(klien, admin, tahun=2026, kembalikan_ke_asal="true")
    norm_oct = next(x for x in normal["data"] if x["bulan"] == "2026-10")
    norm_nov = next(x for x in normal["data"] if x["bulan"] == "2026-11")
    asal_oct = next(x for x in asal["data"] if x["bulan"] == "2026-10")
    asal_nov = next(x for x in asal["data"] if x["bulan"] == "2026-11")
    assert (norm_oct["bersih"], norm_nov["bersih"]) == (105000, -105000)
    assert (asal_oct["penjualan"], asal_oct["pembatalan"], asal_oct["bersih"]) == (105000, -105000, 0)
    assert (asal_nov["penjualan"], asal_nov["pembatalan"], asal_nov["bersih"]) == (0, 0, 0)
    assert asal["analisis"]["pembukuan_diubah"] is False
    assert asal["analisis"]["rekap_tutup_bulan_diubah"] is False

    rincian_okt = klien.get("/laporan/penjualan-bulanan/2026-10", params={"kembalikan_ke_asal": "true"}, headers=admin)
    rincian_nov = klien.get("/laporan/penjualan-bulanan/2026-11", params={"kembalikan_ke_asal": "true"}, headers=admin)
    assert rincian_okt.status_code == 200 and len(rincian_okt.json()["pembatalan"]) == 1
    assert rincian_nov.status_code == 200 and rincian_nov.json()["pembatalan"] == []


def test_rincian_bulan_memakai_metrik_p5_dan_mengembalikan_harian_penuh(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 5, 3)
    pesanan_terverifikasi(klien, admin, varian["id"], 2, ongkir=7000)
    r = klien.get("/laporan/penjualan-bulanan/2026-11", headers=admin)
    assert r.status_code == 200, r.text
    data = r.json()
    assert len(data["harian"]) == 30
    assert len(data["per_varian"]) == 1
    assert data["per_varian"][0]["penjualan"] == 70000
    assert data["terlaris"][0]["nama_produk"] == "Original"
    assert data["terlaris"][0]["terjual_bersih_pcs"] == 2
    assert [x["metode"] for x in data["kirim_vs_ambil"]] == ["kirim", "ambil"]
    assert data["kirim_vs_ambil"][0]["total_diterima"] == 77000
    assert data["kirim_vs_ambil"][1]["total_diterima"] == 0
    assert data["pembanding"]["bulan"] == "2026-10"


def test_daftar_pembatalan_mengambil_pelaku_dan_alasan_dari_buku(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 5, 3)
    order = pesanan_terverifikasi(klien, admin, varian["id"], 2, ongkir=9000)
    bekukan(monkeypatch, 2026, 11, 6, 3)
    assert batalkan(
        klien, admin, order["id"], alasan_kode="barang_rusak", kembalikan_stok=True,
    ).status_code == 200
    r = klien.get("/laporan/pembatalan", params={"dari": "2026-11-01", "sampai": "2026-11-30"}, headers=admin)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["ringkasan"]["jumlah"] == 1
    assert data["ringkasan"]["total_nilai"] == 79000
    assert data["ringkasan"]["persentase_terhadap_penjualan"] == 100.0
    row = data["data"][0]
    assert row["tanggal_penjualan_asal"] == "2026-11-05"
    assert row["tanggal_batal"] == "2026-11-06"
    assert row["nilai"] == {"produk": 70000, "ongkir": 9000, "total_diterima": 79000}
    assert row["alasan"] == {"kode": "barang_rusak", "keterangan": "Barang rusak saat dikirim"}
    assert row["stok_dikembalikan"] is True
    assert row["dibatalkan_oleh"] == "admin"
    assert "nama_pembeli" not in row and "no_telepon" not in row


def test_pembatalan_lama_tanpa_kode_dilabeli_tidak_dicatat_bukan_ditebak(varian, klien, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 10, 3)
    with SessionLocal() as db:
        db.add(Penjualan(
            jenis="pembatalan", nomor_order=7999, waktu=datetime(2026, 11, 10, 3),
            tanggal_wib=date(2026, 11, 10), metode="kirim", subtotal=-35000, ongkir=-5000,
            alasan="Teks bebas lama yang tidak boleh ditebak", alasan_kode=None,
            stok_dikembalikan=None, dibuat_oleh=None,
            items=[PenjualanItem(produk_varian_id=varian["id"], nama_produk="Original", berat_kg=1.0, harga_satuan=35000, jumlah=-1)],
        ))
        db.commit()
    r = klien.get("/laporan/pembatalan", params={"dari": "2026-11-01", "sampai": "2026-11-30"}, headers=admin)
    assert r.status_code == 200, r.text
    row = r.json()["data"][0]
    assert row["alasan_kode"] == "tidak_dicatat"
    assert row["alasan"]["kode"] == "tidak_dicatat"
    assert row["alasan"]["keterangan"] == "Teks bebas lama yang tidak boleh ditebak"


def test_validasi_tahun_bulan_rentang_dan_401(klien, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 20, 3)
    assert klien.get("/laporan/penjualan-bulanan?tahun=2019", headers=admin).status_code == 422
    assert klien.get("/laporan/penjualan-bulanan?tahun=9999", headers=admin).status_code == 422
    assert klien.get("/laporan/penjualan-bulanan?tahun=abc", headers=admin).status_code == 422
    tanpa_tahun = klien.get("/laporan/penjualan-bulanan", headers=admin)
    assert tanpa_tahun.status_code == 200, tanpa_tahun.text
    assert tanpa_tahun.json()["tahun"] == 2026
    assert tanpa_tahun.json()["hari_ini"] == "2026-11-20"
    assert klien.get("/laporan/penjualan-bulanan?tahun=2026&kembalikan_ke_asal=maybe", headers=admin).status_code == 422
    assert klien.get("/laporan/penjualan-bulanan/2026-13", headers=admin).status_code == 422
    assert klien.get("/laporan/penjualan-bulanan/2019-11", headers=admin).status_code == 422
    assert klien.get("/laporan/pembatalan?dari=2026-11-02&sampai=2026-11-01", headers=admin).status_code == 422
    assert klien.get("/laporan/pembatalan?dari=2025-01-01&sampai=2026-01-02", headers=admin).status_code == 422
    assert klien.get("/laporan/pembatalan?dari=2025-01-01&sampai=2026-01-01", headers=admin).status_code == 200
    assert klien.get("/laporan/pembatalan?dari=2026-11-01", headers=admin).status_code == 422

    # Autentikasi harus diperiksa sebelum validasi parameter yang keliru.
    assert klien.get("/laporan/penjualan-bulanan").status_code == 401
    assert klien.get("/laporan/penjualan-bulanan?tahun=abc").status_code == 401
    assert klien.get("/laporan/penjualan-bulanan/format-salah").status_code == 401
    assert klien.get("/laporan/pembatalan?dari=ngawur&sampai=2026-11-01").status_code == 401


def test_endpoint_tahun_lalu_opsional_menambahkan_pembanding_per_bulan(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 20, 3)
    sisipkan(8001, "penjualan", date(2025, 11, 5), [(varian["id"], "Original", 1.0, 35000, 2)])
    hasil = bulanan(klien, admin, tahun=2026, tahun_lalu="true")
    november = next(x for x in hasil["data"] if x["bulan"] == "2026-11")
    assert november["tahun_lalu"]["penjualan"] == 70000
    assert november["tahun_lalu"]["pcs_bersih"] == 2


def test_pelaku_pembatalan_fallback_ke_riwayat_status_order(varian, klien, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 12, 3)
    waktu_batal = datetime(2026, 11, 12, 3)
    with SessionLocal() as db:
        db.add(Penjualan(
            jenis="pembatalan", nomor_order=8123, waktu=waktu_batal,
            tanggal_wib=date(2026, 11, 12), metode="kirim", subtotal=-35000, ongkir=0,
            alasan="Barang rusak", alasan_kode="barang_rusak",
            stok_dikembalikan=True, dibuat_oleh=None,
            items=[PenjualanItem(
                produk_varian_id=varian["id"], nama_produk="Original", berat_kg=1.0,
                harga_satuan=35000, jumlah=-1,
            )],
        ))
        db.add(RiwayatStatusOrder(
            nomor_order=8123, dari_tahap="dikonfirmasi", ke_tahap="dibatalkan",
            waktu=waktu_batal, oleh="pemilik-uji",
        ))
        db.commit()

    r = klien.get(
        "/laporan/pembatalan",
        params={"dari": "2026-11-12", "sampai": "2026-11-12"},
        headers=admin,
    )
    assert r.status_code == 200, r.text
    assert r.json()["data"][0]["dibatalkan_oleh"] == "pemilik-uji"


def test_rekap_tahunan_mengirim_ringkasan_dan_persentase_pembanding_server(klien, varian, admin, monkeypatch):
    """Kartu P8 dan panah tabel memakai angka/persen yang dihitung backend, bukan dihitung peramban."""
    bekukan(monkeypatch, 2026, 11, 20, 3)
    item = lambda jumlah: [(varian["id"], "Original", 1.0, 35000, jumlah)]  # noqa: E731
    sisipkan(8301, "penjualan", date(2025, 10, 5), item(2))
    sisipkan(8302, "penjualan", date(2025, 11, 5), item(1))
    sisipkan(8303, "penjualan", date(2026, 10, 5), item(3))
    sisipkan(8304, "penjualan", date(2026, 11, 5), item(1))

    hasil = bulanan(klien, admin, tahun=2026, tahun_lalu="true")
    oktober = next(x for x in hasil["data"] if x["bulan"] == "2026-10")
    november = next(x for x in hasil["data"] if x["bulan"] == "2026-11")
    assert oktober["tahun_lalu"]["bersih"] == 70000
    assert oktober["perubahan_tahun_lalu_persen"] == 50.0
    assert november["tahun_lalu"]["bersih"] == 35000
    assert november["perubahan_tahun_lalu_persen"] == 0.0
    assert november["perubahan_bulan_lalu_persen"] == -66.7
    assert hasil["ringkasan_tahun"] == {
        "bersih": 140000,
        "bulan_terhitung": 11,
        "rata_rata_per_bulan": 12727,
        "bulan_terbaik": {"bulan": "2026-10", "bersih": 105000},
        "tahun_lalu_bersih": 105000,
        "bulan_dibandingkan": 11,
        "perubahan_tahun_lalu_persen": 33.3,
    }


def test_rekap_bulanan_mengirim_jumlah_pesanan_isi_ulang_untuk_tooltip(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 20, 3)
    sisipkan(
        8305, "penjualan", date(2026, 11, 7),
        [(varian["id"], "Original", 1.0, 35000, 2)], catatan="isi ulang",
    )
    november = next(x for x in bulanan(klien, admin, tahun=2026)["data"] if x["bulan"] == "2026-11")
    assert november["perkiraan"] is True
    assert november["jumlah_pesanan_perkiraan"] == 1
