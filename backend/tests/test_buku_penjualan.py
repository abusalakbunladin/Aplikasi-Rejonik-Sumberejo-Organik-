"""Tahap 1 (pengaman riwayat): buku penjualan yang hanya bertambah, Batalkan penjualan, perlindungan penghapusan
pesanan/varian terverifikasi, tanggal WIB, dan isi ulang data lama oleh migrasi a9d3f5b7c1e8.

P1 (tahap 2a): kolom baru buku (provinsi, kota, dipesan_pada, kategori item, alasan_kode, stok_dikembalikan) beserta
pengayaan baris lama oleh migrasi e8b2d4f6a1c3 (bagian terakhir berkas ini).

Semua tes berjalan di MySQL uji (lihat conftest.py dan README-TES.md). Waktu dibekukan lewat
`monkeypatch.setattr(waktu, "sekarang_utc", ...)`; hanya kode baru yang memakai `waktu.sekarang_utc()`.
"""
import importlib.util
import os
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app import bootstrap, buku_penjualan, waktu
from app.database import SessionLocal
from app.kedaluwarsa import batalkan_order_kedaluwarsa
from app.models import Kategori, Order, Penjualan, PenjualanItem, Produk, ProdukVarian

BACKEND = Path(__file__).resolve().parents[1]
# Revisi sejarah (tidak akan bergeser): REVISI_BUKU membuat buku penjualan, REVISI_P1 menambah kolom wilayah/kategori/alasan.
# Head skrip migrasi TIDAK dipaku di sini (ambil lewat _kepala_skrip()), supaya migrasi berikutnya tidak mematahkan tes.
REVISI_SEBELUMNYA = "c2f7a9e4b681"
REVISI_BUKU = "a9d3f5b7c1e8"
REVISI_P1 = "e8b2d4f6a1c3"
TELP = "081234567890"
ALAMAT = dict(provinsi="Jawa Timur", kota="Kabupaten Situbondo", kecamatan="Panji", kode_pos="68323", nama_jalan="Jl. Raya Sumberejo No. 10")


# ---------------------------------------------------------------- bantu
def badan(varian_id, jumlah=1, **ubah):
    data = dict(nama_pembeli="Budi Santoso", no_telepon=TELP, metode="kirim", items=[{"produk_varian_id": varian_id, "jumlah": jumlah}], **ALAMAT)
    data.update(ubah)
    return data


def pesan(klien, varian_id, jumlah=1, **ubah):
    r = klien.post("/order", json=badan(varian_id, jumlah, **ubah))
    assert r.status_code == 200, r.text
    return r.json()


def setujui_alamat(klien, admin, order_id, ongkir=0):
    r = klien.patch(f"/order/{order_id}/konfirmasi", json={"status_konfirmasi": "dikonfirmasi", "ongkir": ongkir}, headers=admin)
    assert r.status_code == 200, r.text
    return r


def bayar(klien, admin, order_id, status="dikonfirmasi"):
    return klien.patch(f"/order/{order_id}/pembayaran", json={"status_pembayaran": status}, headers=admin)


def pesanan_terverifikasi(klien, admin, varian_id, jumlah=3, ongkir=15000):
    """Pesanan kirim yang alamat dan pembayarannya sudah disetujui admin (tahap `dikonfirmasi`)."""
    o = pesan(klien, varian_id, jumlah)
    setujui_alamat(klien, admin, o["id"], ongkir)
    r = bayar(klien, admin, o["id"])
    assert r.status_code == 200, r.text
    return o


def batalkan(klien, admin, order_id, alasan="Barang rusak saat dikirim", **tambahan):
    return klien.post(f"/order/{order_id}/batalkan-penjualan", json={"alasan": alasan, **tambahan}, headers=admin)


def stok(varian_id):
    with SessionLocal() as db:
        return db.get(ProdukVarian, varian_id).stok


def buku():
    """Seluruh isi buku penjualan sebagai daftar kamus (urut id), lengkap dengan itemnya."""
    with SessionLocal() as db:
        return [
            dict(
                id=p.id, jenis=p.jenis, nomor_order=p.nomor_order, waktu=p.waktu, tanggal_wib=p.tanggal_wib, metode=p.metode,
                subtotal=p.subtotal, ongkir=p.ongkir, alasan=p.alasan, catatan=p.catatan, dibuat_oleh=p.dibuat_oleh,
                items=[
                    dict(produk_varian_id=i.produk_varian_id, nama_produk=i.nama_produk, berat_kg=i.berat_kg, harga_satuan=i.harga_satuan, jumlah=i.jumlah)
                    for i in p.items
                ],
            )
            for p in db.query(Penjualan).order_by(Penjualan.id).all()
        ]


def pendapatan_produk(dari: date, sampai: date) -> int:
    """Σ jumlah × harga_satuan item buku pada rentang tanggal WIB (inklusif); pembatalan negatif ikut mengurangi."""
    with SessionLocal() as db:
        return int(
            db.execute(
                text(
                    "SELECT COALESCE(SUM(i.jumlah * i.harga_satuan), 0) FROM penjualan_item i "
                    "JOIN penjualan p ON p.id = i.penjualan_id WHERE p.tanggal_wib BETWEEN :a AND :b"
                ),
                {"a": dari, "b": sampai},
            ).scalar_one()
        )


def bekukan(monkeypatch, tahun, bulan, hari, jam=0, menit=0, detik=0):
    """Bekukan `waktu.sekarang_utc()` pada waktu UTC naif tertentu."""
    monkeypatch.setattr(waktu, "sekarang_utc", lambda: datetime(tahun, bulan, hari, jam, menit, detik))


# ---------------------------------------------------------------- modul waktu
def test_sekarang_utc_naif_tanpa_mikrodetik():
    sekarang = waktu.sekarang_utc()
    assert sekarang.tzinfo is None and sekarang.microsecond == 0


def test_batas_hari_wib_inklusif_dan_dihitung_ke_utc_naif():
    # 1 Nov 2026 WIB = 31 Okt 17.00 UTC sampai 1 Nov 17.00 UTC (>= awal dan < akhir)
    assert waktu.batas_hari_wib_ke_utc(date(2026, 11, 1), date(2026, 11, 1)) == (datetime(2026, 10, 31, 17), datetime(2026, 11, 1, 17))
    assert waktu.batas_hari_wib_ke_utc(date(2026, 11, 1), date(2026, 11, 19)) == (datetime(2026, 10, 31, 17), datetime(2026, 11, 19, 17))


@pytest.mark.parametrize(
    "utc, tanggal",
    [
        (datetime(2026, 10, 31, 16, 59, 59), date(2026, 10, 31)),  # 23.59.59 WIB masih 31 Okt
        (datetime(2026, 10, 31, 17, 0, 0), date(2026, 11, 1)),  # 00.00.00 WIB sudah 1 Nov
        (datetime(2026, 10, 31, 17, 30, 0), date(2026, 11, 1)),  # 00.30 WIB tanggal 1 TIDAK jatuh ke 31 bulan lalu
        (datetime(2026, 11, 1, 6, 59, 59), date(2026, 11, 1)),  # 13.59.59 WIB
        (datetime(2026, 12, 31, 17, 0, 0), date(2027, 1, 1)),  # pergantian tahun
    ],
)
def test_tanggal_wib_dari_utc_naif(utc, tanggal):
    assert waktu.tanggal_wib(utc) == tanggal


# ---------------------------------------------------------------- 1. verifikasi menulis buku
def test_verifikasi_pembayaran_menulis_tepat_satu_baris_penjualan_beserta_item(klien, varian, admin, monkeypatch):
    o = pesan(klien, varian["id"], 3)
    setujui_alamat(klien, admin, o["id"], ongkir=15000)
    assert buku() == []  # menyetujui alamat belum menjadi penjualan
    with SessionLocal() as db:
        assert db.get(Order, o["id"]).dibayar_pada is None

    bekukan(monkeypatch, 2026, 11, 19, 2, 24, 0)  # 09.24 WIB
    r = bayar(klien, admin, o["id"])
    assert r.status_code == 200, r.text
    assert r.json()["tahap"] == "dikonfirmasi"

    (baris,) = buku()
    assert baris["jenis"] == "penjualan" and baris["nomor_order"] == o["id"] and baris["metode"] == "kirim"
    assert (baris["subtotal"], baris["ongkir"]) == (3 * 35000, 15000)
    assert baris["waktu"] == datetime(2026, 11, 19, 2, 24, 0) and baris["tanggal_wib"] == date(2026, 11, 19)
    assert baris["dibuat_oleh"] == "admin" and baris["alasan"] is None and baris["catatan"] is None
    assert baris["items"] == [dict(produk_varian_id=varian["id"], nama_produk="Original", berat_kg=1.0, harga_satuan=35000, jumlah=3)]
    with SessionLocal() as db:
        assert db.get(Order, o["id"]).dibayar_pada == baris["waktu"]  # dibayar_pada dan buku memakai waktu yang sama


def test_ongkir_pada_pesanan_ambil_sendiri_nol(klien, varian, admin):
    o = pesan(klien, varian["id"], 1, metode="ambil")
    setujui_alamat(klien, admin, o["id"])
    assert bayar(klien, admin, o["id"]).status_code == 200
    (baris,) = buku()
    assert baris["metode"] == "ambil" and baris["ongkir"] == 0 and baris["subtotal"] == 35000


def test_penolakan_pembayaran_dan_penolakan_alamat_tidak_menulis_apa_pun(klien, varian, admin):
    o1 = pesan(klien, varian["id"], 2)
    setujui_alamat(klien, admin, o1["id"], 10000)
    assert bayar(klien, admin, o1["id"], "ditolak").status_code == 200
    o2 = pesan(klien, varian["id"], 1)
    assert klien.patch(f"/order/{o2['id']}/konfirmasi", json={"status_konfirmasi": "ditolak", "ongkir": 0}, headers=admin).status_code == 200
    assert buku() == []
    with SessionLocal() as db:
        assert db.query(PenjualanItem).count() == 0
        assert db.get(Order, o1["id"]).dibayar_pada is None and db.get(Order, o2["id"]).dibayar_pada is None


def test_verifikasi_ulang_tidak_menggandakan_baris(klien, varian, admin):
    o = pesanan_terverifikasi(klien, admin, varian["id"], 2)
    assert bayar(klien, admin, o["id"]).status_code == 400  # sudah berstatus dikonfirmasi
    assert bayar(klien, admin, o["id"], "ditolak").status_code == 400
    assert len(buku()) == 1
    with SessionLocal() as db:
        assert db.query(PenjualanItem).count() == 1


def test_batasan_unik_nomor_order_dan_jenis_berlaku_di_level_database():
    def baris(jenis, nomor=7):
        return Penjualan(jenis=jenis, nomor_order=nomor, waktu=datetime(2026, 11, 1), tanggal_wib=date(2026, 11, 1), metode="kirim", subtotal=1000, ongkir=0)

    with SessionLocal() as db:
        db.add(baris("penjualan"))
        db.commit()
    with SessionLocal() as db:
        db.add(baris("penjualan"))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        db.add(baris("pembatalan"))  # jenis lain untuk nomor yang sama: boleh (satu penjualan, satu pembatalan)
        db.add(baris("penjualan", nomor=8))
        db.commit()
    assert len(buku()) == 3


def test_gagal_menulis_buku_membatalkan_seluruh_verifikasi(klien, varian, admin):
    o = pesan(klien, varian["id"], 2)
    setujui_alamat(klien, admin, o["id"], 5000)
    with SessionLocal() as db:  # simulasi bentrok: buku sudah memuat nomor pesanan ini
        db.add(Penjualan(jenis="penjualan", nomor_order=o["id"], waktu=datetime(2026, 11, 1), tanggal_wib=date(2026, 11, 1), metode="kirim", subtotal=1, ongkir=0))
        db.commit()
    r = bayar(klien, admin, o["id"])
    assert r.status_code == 409, r.text
    with SessionLocal() as db:
        order = db.get(Order, o["id"])
        assert order.status_pembayaran == "menunggu" and order.dibayar_pada is None  # tidak ada yang berubah
        assert db.query(Penjualan).count() == 1 and db.query(PenjualanItem).count() == 0


def test_buku_tidak_bisa_diubah_atau_dihapus_lewat_orm(klien, varian, admin):
    pesanan_terverifikasi(klien, admin, varian["id"], 1)
    with SessionLocal() as db:
        p = db.query(Penjualan).one()
        p.subtotal = 1
        with pytest.raises(RuntimeError, match="hanya bertambah"):
            db.commit()
        db.rollback()
        db.delete(db.query(PenjualanItem).one())
        with pytest.raises(RuntimeError, match="hanya bertambah"):
            db.commit()
        db.rollback()
    assert buku()[0]["subtotal"] == 35000 and len(buku()[0]["items"]) == 1


# ---------------------------------------------------------------- 2. riwayat tidak berubah
def test_hapus_pesanan_hapus_varian_dan_ganti_nama_tidak_mengubah_buku(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 10, 15, 3)
    o = pesanan_terverifikasi(klien, admin, varian["id"], 3)
    sebelum = buku()
    assert pendapatan_produk(date(2026, 10, 1), date(2026, 10, 31)) == 105000

    with SessionLocal() as db:  # ganti nama produk
        db.get(Produk, varian["produk_id"]).nama = "Nama Sudah Diganti"
        db.commit()
    bekukan(monkeypatch, 2026, 11, 2, 3)
    assert batalkan(klien, admin, o["id"]).status_code == 200
    assert klien.delete(f"/order/{o['id']}", headers=admin).status_code == 200  # pesanan yang penjualannya dibatalkan boleh dihapus
    assert klien.delete(f"/produk-varian/{varian['id']}", headers=admin).status_code == 200  # varian hilang

    sesudah = buku()
    assert sesudah[0] == sebelum[0]  # baris penjualan Oktober utuh: nama lama "Original", harga, tanggal WIB
    assert sesudah[0]["items"][0]["nama_produk"] == "Original"
    assert pendapatan_produk(date(2026, 10, 1), date(2026, 10, 31)) == 105000  # bulan lama tidak berubah
    assert pendapatan_produk(date(2026, 11, 1), date(2026, 11, 30)) == -105000  # koreksi jatuh di bulan pembatalan
    with SessionLocal() as db:
        assert db.get(Order, o["id"]) is None and db.get(ProdukVarian, varian["id"]) is None


# ---------------------------------------------------------------- 3. perlindungan hapus
def test_hapus_pesanan_terverifikasi_ditolak_409(klien, varian, admin):
    o = pesanan_terverifikasi(klien, admin, varian["id"], 3)
    awal = stok(varian["id"])
    r = klien.delete(f"/order/{o['id']}", headers=admin)
    assert r.status_code == 409, r.text
    assert "Batalkan penjualan" in r.json()["detail"]
    assert stok(varian["id"]) == awal
    with SessionLocal() as db:
        assert db.get(Order, o["id"]) is not None
    assert len(buku()) == 1


def test_hapus_massal_melewati_terverifikasi_dan_menolak_opsi_lama(klien, varian, admin):
    terjual = pesanan_terverifikasi(klien, admin, varian["id"], 1)
    menunggu = pesan(klien, varian["id"], 2)
    r = klien.post("/order/hapus-massal", json={"ids": [terjual["id"], menunggu["id"]]}, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json() == {"terhapus": 1, "dilewati_dikonfirmasi": 1, "tidak_ditemukan": 0, "stok_dikembalikan": 1, "per_status": {"menunggu": 1}}

    menunggu2 = pesan(klien, varian["id"], 2)
    r = klien.post("/order/hapus-massal", json={"ids": [terjual["id"], menunggu2["id"]], "termasuk_dikonfirmasi": True}, headers=admin)
    assert r.status_code == 409, r.text
    assert "Batalkan penjualan" in r.json()["detail"]
    with SessionLocal() as db:  # ditolak di depan: tidak ada pesanan yang ikut terhapus
        assert db.get(Order, terjual["id"]) is not None and db.get(Order, menunggu2["id"]) is not None


PILIHAN_SEMUA = dict(hapus_pengemasan=True, hapus_pesanan=True, hapus_penyesuaian_stok=True, termasuk_dikonfirmasi=True, paksa_selisih_stok=True, hapus_produk_kosong=True)


@pytest.mark.parametrize("opsi", [PILIHAN_SEMUA, dict(hapus_pesanan=False), dict(hapus_pesanan=True, termasuk_dikonfirmasi=False)])
def test_hapus_varian_massal_ditolak_bila_ada_baris_penjualan_terverifikasi_apa_pun_opsinya(klien, varian, admin, opsi):
    o = pesanan_terverifikasi(klien, admin, varian["id"], 3)
    r = klien.post("/produk-varian/hapus-massal", json={"ids": [varian["id"]], **opsi}, headers=admin)
    assert r.status_code == 409, r.text
    assert "Batalkan penjualan" in r.json()["detail"] and f"#{o['id']}" in r.json()["detail"]
    with SessionLocal() as db:
        assert db.get(ProdukVarian, varian["id"]) is not None and db.get(Order, o["id"]) is not None
        assert db.get(Order, o["id"]).items  # barisnya pun utuh
    assert len(buku()) == 1


def test_hapus_varian_massal_opsi_dikonfirmasi_hanya_untuk_alamat_dikonfirmasi_belum_dibayar(klien, varian, admin):
    o = pesan(klien, varian["id"], 2)
    setujui_alamat(klien, admin, o["id"], 5000)  # belum dibayar: belum menjadi penjualan
    dasar = {"ids": [varian["id"]], "hapus_pesanan": True}
    r = klien.post("/produk-varian/hapus-massal", json={**dasar, "termasuk_dikonfirmasi": False}, headers=admin)
    assert r.status_code == 409 and "belum dibayar" in r.json()["detail"]
    r = klien.post("/produk-varian/hapus-massal", json={**dasar, "termasuk_dikonfirmasi": True}, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["baris_pesanan_terhapus"] == 1 and r.json()["pesanan_kosong_terhapus"] == 1
    assert buku() == []


def test_pesanan_yang_penjualannya_dibatalkan_tidak_lagi_dilindungi(klien, varian, admin):
    o = pesanan_terverifikasi(klien, admin, varian["id"], 2)
    assert batalkan(klien, admin, o["id"]).status_code == 200
    r = klien.post("/produk-varian/hapus-massal", json={"ids": [varian["id"]], "hapus_pesanan": True}, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["baris_pesanan_terhapus"] == 1
    assert [b["jenis"] for b in buku()] == ["penjualan", "pembatalan"]  # jejaknya tetap ada di buku


# ---------------------------------------------------------------- 4. Batalkan penjualan
def test_batalkan_penjualan_wajib_login(klien, varian, admin):
    o = pesanan_terverifikasi(klien, admin, varian["id"])
    assert klien.post(f"/order/{o['id']}/batalkan-penjualan", json={"alasan": "uji coba"}).status_code == 401


@pytest.mark.parametrize("badan_salah", [{}, {"alasan": ""}, {"alasan": "ab"}, {"alasan": "   "}, {"alasan": " a "}, {"alasan": "x" * 256}, {"alasan": "cukup", "kembalikan_stok": "bukan-bool"}])
def test_batalkan_penjualan_alasan_wajib_422(klien, varian, admin, badan_salah):
    o = pesanan_terverifikasi(klien, admin, varian["id"])
    r = klien.post(f"/order/{o['id']}/batalkan-penjualan", json=badan_salah, headers=admin)
    assert r.status_code == 422, r.text
    assert len(buku()) == 1  # tidak ada yang ditulis
    with SessionLocal() as db:
        assert db.get(Order, o["id"]).status_konfirmasi == "dikonfirmasi"


def test_batalkan_penjualan_alasan_tepat_batas_diterima_dan_spasi_tepi_dibuang(klien, varian, admin):
    o1, o2 = pesanan_terverifikasi(klien, admin, varian["id"], 1), pesanan_terverifikasi(klien, admin, varian["id"], 1)
    assert batalkan(klien, admin, o1["id"], alasan="abc").status_code == 200
    assert batalkan(klien, admin, o2["id"], alasan="  " + "y" * 255 + "  ").status_code == 200
    alasan = {b["nomor_order"]: b["alasan"] for b in buku() if b["jenis"] == "pembatalan"}
    assert alasan == {o1["id"]: "abc", o2["id"]: "y" * 255}


def buat_pada_tahap(klien, admin, varian_id, tahap):
    o = pesan(klien, varian_id, 1)
    if tahap == "menunggu_alamat":
        pass
    elif tahap == "menunggu_pembayaran":
        setujui_alamat(klien, admin, o["id"], 1000)
    elif tahap == "ditolak_alamat":
        assert klien.patch(f"/order/{o['id']}/konfirmasi", json={"status_konfirmasi": "ditolak", "ongkir": 0}, headers=admin).status_code == 200
    elif tahap == "ditolak_pembayaran":
        setujui_alamat(klien, admin, o["id"], 1000)
        assert bayar(klien, admin, o["id"], "ditolak").status_code == 200
    elif tahap == "dibatalkan_pembeli":
        assert klien.post(f"/order/lacak/{o['id']}/batal", headers={"X-Token-Lacak": o["token_lacak"]}).status_code == 200
    elif tahap == "kedaluwarsa":
        assert batalkan_order_kedaluwarsa(jam=-0.01) == 1
    return o


@pytest.mark.parametrize("tahap", ["menunggu_alamat", "menunggu_pembayaran", "ditolak_alamat", "ditolak_pembayaran", "dibatalkan_pembeli", "kedaluwarsa"])
def test_batalkan_penjualan_hanya_untuk_tahap_dikonfirmasi(klien, varian, admin, tahap):
    o = buat_pada_tahap(klien, admin, varian["id"], tahap)
    awal = stok(varian["id"])
    r = batalkan(klien, admin, o["id"], kembalikan_stok=True)
    assert r.status_code == 409, r.text
    assert stok(varian["id"]) == awal  # 409 tidak menyentuh stok
    assert buku() == []


def test_batalkan_penjualan_pesanan_tidak_ada_404(klien, admin):
    assert batalkan(klien, admin, 999_999).status_code == 404


def test_batalkan_penjualan_dua_kali_409_dan_buku_tidak_menggandakan(klien, varian, admin):
    o = pesanan_terverifikasi(klien, admin, varian["id"], 2)
    assert batalkan(klien, admin, o["id"]).status_code == 200
    r = batalkan(klien, admin, o["id"], kembalikan_stok=True)
    assert r.status_code == 409, r.text
    assert [b["jenis"] for b in buku()] == ["penjualan", "pembatalan"]
    assert stok(varian["id"]) == 50 - 2  # percobaan kedua tidak mengembalikan stok


def test_pembayaran_pesanan_yang_dibatalkan_tidak_bisa_diverifikasi_ulang(klien, varian, admin):
    o = pesanan_terverifikasi(klien, admin, varian["id"], 1)
    assert batalkan(klien, admin, o["id"]).status_code == 200
    assert bayar(klien, admin, o["id"]).status_code == 409  # alamat bukan lagi "dikonfirmasi"
    assert len(buku()) == 2


def test_batalkan_penjualan_menulis_angka_negatif_pada_tanggal_pembatalan(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 10, 15, 3, 0, 0)  # 10.00 WIB, 15 Okt
    o = pesanan_terverifikasi(klien, admin, varian["id"], 3, ongkir=15000)
    r = klien.get("/laporan/penjualan", headers=admin)  # laporan lama masih memuatnya
    assert r.json()[0]["total_terjual"] == 3 and r.json()[0]["total_pendapatan"] == 105000

    bekukan(monkeypatch, 2026, 11, 2, 18, 30, 0)  # 01.30 WIB, 3 Nov
    r = batalkan(klien, admin, o["id"], alasan="  Barang rusak saat dikirim  ")
    assert r.status_code == 200, r.text
    assert (r.json()["tahap"], r.json()["status_konfirmasi"], r.json()["status_pembayaran"]) == ("dibatalkan", "dibatalkan", "dikonfirmasi")

    penjualan, pembatalan = buku()
    assert penjualan["tanggal_wib"] == date(2026, 10, 15) and penjualan["subtotal"] == 105000  # bulan lama utuh
    assert pembatalan["jenis"] == "pembatalan" and pembatalan["nomor_order"] == o["id"]
    assert (pembatalan["subtotal"], pembatalan["ongkir"]) == (-105000, -15000)
    assert pembatalan["waktu"] == datetime(2026, 11, 2, 18, 30, 0) and pembatalan["tanggal_wib"] == date(2026, 11, 3)
    assert pembatalan["alasan"] == "Barang rusak saat dikirim" and pembatalan["dibuat_oleh"] == "admin"
    assert pembatalan["catatan"] == "stok tidak dikembalikan"
    assert pembatalan["items"] == [dict(produk_varian_id=varian["id"], nama_produk="Original", berat_kg=1.0, harga_satuan=35000, jumlah=-3)]
    assert pendapatan_produk(date(2026, 10, 1), date(2026, 10, 31)) == 105000
    assert pendapatan_produk(date(2026, 11, 1), date(2026, 11, 30)) == -105000
    # P5: laporan kini dibaca dari buku, bukan dari tabel orders. Dulu hasilnya [] (pesanan yang dibatalkan "dilupakan");
    # kini bulan berjalan (November, waktu masih dibekukan di 3 Nov WIB) memuat koreksi -3 pcs / -Rp105.000, dan Oktober tetap utuh.
    (nov,) = klien.get("/laporan/penjualan", headers=admin).json()
    assert (nov["terjual_pcs"], nov["pembatalan_pcs"], nov["total_terjual"], nov["total_pendapatan"]) == (0, -3, -3, -105000)
    (okt,) = klien.get("/laporan/penjualan?dari=2026-10-01&sampai=2026-10-31", headers=admin).json()
    assert (okt["terjual_pcs"], okt["pembatalan_pcs"], okt["total_terjual"], okt["total_pendapatan"]) == (3, 0, 3, 105000)


def test_batalkan_penjualan_pilihan_stok(klien, varian, admin):
    awal = stok(varian["id"])
    a, b = pesanan_terverifikasi(klien, admin, varian["id"], 3), pesanan_terverifikasi(klien, admin, varian["id"], 2)
    assert stok(varian["id"]) == awal - 5

    assert batalkan(klien, admin, a["id"], kembalikan_stok=False).status_code == 200
    assert stok(varian["id"]) == awal - 5  # bawaan: stok tidak dikembalikan
    assert batalkan(klien, admin, b["id"], kembalikan_stok=True).status_code == 200
    assert stok(varian["id"]) == awal - 3  # hanya pesanan b yang kembali
    catatan = {x["nomor_order"]: x["catatan"] for x in buku() if x["jenis"] == "pembatalan"}
    assert catatan == {a["id"]: "stok tidak dikembalikan", b["id"]: "stok dikembalikan"}


def test_batalkan_penjualan_dihentikan_bila_buku_tidak_memuat_penjualannya(klien, varian, admin):
    o = pesan(klien, varian["id"], 2)
    setujui_alamat(klien, admin, o["id"], 0)
    with SessionLocal() as db:  # data tidak konsisten: pembayaran "terverifikasi" tanpa baris di buku
        order = db.get(Order, o["id"])
        order.status_pembayaran = "dikonfirmasi"
        db.commit()
    awal = stok(varian["id"])
    r = batalkan(klien, admin, o["id"], kembalikan_stok=True)
    assert r.status_code == 409 and "buku penjualan" in r.json()["detail"], r.text
    assert stok(varian["id"]) == awal  # seluruh transaksi dibatalkan, termasuk stok
    assert buku() == []
    with SessionLocal() as db:
        assert db.get(Order, o["id"]).status_konfirmasi == "dikonfirmasi"


def test_pesanan_dibatalkan_boleh_dihapus_dan_hapus_massal_menghitungnya(klien, varian, admin):
    o = pesanan_terverifikasi(klien, admin, varian["id"], 2)
    assert batalkan(klien, admin, o["id"]).status_code == 200
    awal = stok(varian["id"])
    r = klien.post("/order/hapus-massal", json={"ids": [o["id"]]}, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json() == {"terhapus": 1, "dilewati_dikonfirmasi": 0, "tidak_ditemukan": 0, "stok_dikembalikan": 0, "per_status": {"dibatalkan": 1}}
    assert stok(varian["id"]) == awal  # menghapus tidak mengubah stok
    assert len(buku()) == 2


# ---------------------------------------------------------------- 5. tanggal WIB pada buku
@pytest.mark.parametrize(
    "utc, tanggal",
    [
        ((2026, 10, 31, 16, 59, 59), date(2026, 10, 31)),  # 23.59.59 WIB
        ((2026, 10, 31, 17, 0, 0), date(2026, 11, 1)),  # 00.00.00 WIB: tanggal berbeda
        ((2026, 10, 31, 17, 30, 0), date(2026, 11, 1)),  # 00.30 WIB tanggal 1 -> tanggal 1, bukan 31 bulan lalu
        ((2026, 11, 2, 5, 0, 0), date(2026, 11, 2)),  # dibuat 31 Okt, dibayar 2 Nov -> tercatat di November
    ],
)
def test_tanggal_wib_di_buku_mengikuti_waktu_verifikasi(klien, varian, admin, monkeypatch, utc, tanggal):
    o = pesan(klien, varian["id"], 1)  # dibuat sekarang; yang menentukan adalah waktu verifikasi
    setujui_alamat(klien, admin, o["id"], 0)
    bekukan(monkeypatch, *utc)
    assert bayar(klien, admin, o["id"]).status_code == 200
    (baris,) = buku()
    assert baris["tanggal_wib"] == tanggal and baris["waktu"] == datetime(*utc)


# ---------------------------------------------------------------- migrasi
def _env(url: str) -> dict:
    e = {k: v for k, v in os.environ.items() if k not in ("DATABASE_URL", "TEST_DATABASE_URL")}
    e.update(DATABASE_URL=url, REJONIK_TANPA_DOTENV="1")
    return e


def _alembic(db, *argumen) -> str:
    r = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", *argumen],
        cwd=BACKEND, env=_env(db.url), capture_output=True, text=True, timeout=240,
    )
    assert r.returncode == 0, f"alembic {' '.join(argumen)} gagal:\n{r.stdout}\n{r.stderr}"
    return r.stdout + r.stderr


def _versi(db) -> str:
    with db.engine.connect() as k:
        return k.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


def _kolom_dan_tabel(db) -> tuple[set, set]:
    with db.engine.connect() as k:
        kolom = {(t, c) for t, c in k.execute(text("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = DATABASE()")).all()}
        tabel = {r[0] for r in k.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema = DATABASE()")).all()}
    return kolom, tabel


def _nama_indeks(db) -> set:
    with db.engine.connect() as k:
        return {r[0] for r in k.execute(text("SELECT DISTINCT index_name FROM information_schema.statistics WHERE table_schema = DATABASE()")).all()}


def _kepala_skrip() -> str:
    """Satu-satunya head skrip migrasi saat ini."""
    from alembic.script import ScriptDirectory

    return ScriptDirectory.from_config(bootstrap._konfigurasi_alembic()).get_current_head()


def test_alembic_tepat_satu_head():
    """Riwayat migrasi tidak boleh bercabang. Nomor revisinya sengaja tidak dipaku: setiap migrasi baru memindahkan head."""
    from alembic.script import ScriptDirectory

    skrip = ScriptDirectory.from_config(bootstrap._konfigurasi_alembic())
    assert len(skrip.get_heads()) == 1, f"Riwayat migrasi bercabang, head: {skrip.get_heads()}"


def test_migrasi_buku_naik_turun_naik_tanpa_selisih_dengan_model(db_sementara):
    _alembic(db_sementara, "upgrade", REVISI_BUKU)  # berhenti di revisi buku; migrasi P1 diuji terpisah di bagian P1
    assert _versi(db_sementara) == REVISI_BUKU
    kolom, tabel = _kolom_dan_tabel(db_sementara)
    assert {"penjualan", "penjualan_item"} <= tabel and ("orders", "dibayar_pada") in kolom
    assert {"ix_orders_status_pembayaran_dibayar_pada", "ix_orders_tanggal", "ix_penjualan_tanggal_wib", "ix_penjualan_item_penjualan_id", "uq_penjualan_nomor_order_jenis"} <= _nama_indeks(db_sementara)

    _alembic(db_sementara, "downgrade", REVISI_SEBELUMNYA)  # downgrade() berfungsi
    assert _versi(db_sementara) == REVISI_SEBELUMNYA
    kolom, tabel = _kolom_dan_tabel(db_sementara)
    assert not ({"penjualan", "penjualan_item"} & tabel) and ("orders", "dibayar_pada") not in kolom
    assert not ({"ix_orders_tanggal", "ix_orders_status_pembayaran_dibayar_pada"} & _nama_indeks(db_sementara))

    _alembic(db_sementara, "upgrade", "head")
    assert _versi(db_sementara) == _kepala_skrip()
    assert "No new upgrade operations detected" in _alembic(db_sementara, "check")  # head = model, tanpa selisih


def _muat_migrasi():
    berkas = BACKEND / "alembic" / "versions" / f"{REVISI_BUKU}_buku_penjualan_dan_dibayar_pada.py"
    spesifikasi = importlib.util.spec_from_file_location("migrasi_buku_penjualan", berkas)
    modul = importlib.util.module_from_spec(spesifikasi)
    spesifikasi.loader.exec_module(modul)
    return modul


def _isi_data_lama(db):
    """Data seperti sebelum buku penjualan ada (skema c2f7a9e4b681). Pesanan 1 dan 2 terverifikasi; 3-6 tidak."""
    with db.engine.begin() as k:
        for sql in (
            "INSERT INTO kategori(nama) VALUES ('Beras')",
            "INSERT INTO produk(nama, kategori_id) VALUES ('Beras Sehat', 1), ('Beras Sekarat', 1)",
            "INSERT INTO produk_varian(produk_id, berat, harga, stok) VALUES (1, 1, 10000, 20), (2, 5, 75000, 20)",
            # pesanan 1: dibuat 1 Nov 01.00 WIB (31 Okt 18.00 UTC); 2: ambil sendiri; 3-6: belum menjadi penjualan
            "INSERT INTO orders(id, nama_pembeli, tanggal, total, status_konfirmasi, status_pembayaran, ongkir, metode) VALUES "
            "(1, 'Budi', '2026-10-31 18:00:00', 105000, 'dikonfirmasi', 'dikonfirmasi', 12000, 'kirim'),"
            "(2, 'Sari', '2026-11-05 03:00:00', 150000, 'dikonfirmasi', 'dikonfirmasi', 0, 'ambil'),"
            "(3, 'Andi', '2026-11-06 03:00:00', 10000, 'dikonfirmasi', 'menunggu', 5000, 'kirim'),"
            "(4, 'Dewi', '2026-11-07 03:00:00', 10000, 'menunggu', 'menunggu', 0, 'kirim'),"
            "(5, 'Eko', '2026-11-08 03:00:00', 10000, 'ditolak', 'ditolak', 0, 'kirim'),"
            "(6, 'Fani', '2026-11-09 03:00:00', 10000, 'dibatalkan', 'menunggu', 0, 'kirim')",
            "INSERT INTO order_items(order_id, produk_varian_id, jumlah, harga_saat_itu) VALUES "
            "(1, 1, 3, 10000), (1, 2, 1, 75000), (2, 2, 2, 75000), (3, 1, 1, 10000), (4, 1, 1, 10000), (5, 1, 1, 10000), (6, 1, 1, 10000)",
        ):
            k.execute(text(sql))


def _lepas_trigger_buku_sementara(db):
    """Simulasi pengayaan/kerusakan data lama sebagai DBA hanya di database sementara tes."""
    with db.engine.begin() as k:
        for nama in (
            "penjualan_tolak_ubah", "penjualan_tolak_hapus",
            "penjualan_item_tolak_ubah", "penjualan_item_tolak_hapus",
        ):
            k.execute(text(f"DROP TRIGGER IF EXISTS `{nama}`"))


def _angka_buku(db) -> dict:
    with db.engine.connect() as k:
        return dict(
            baris=k.execute(text("SELECT COUNT(*) FROM penjualan")).scalar_one(),
            item=k.execute(text("SELECT COUNT(*) FROM penjualan_item")).scalar_one(),
            pendapatan=int(k.execute(text("SELECT COALESCE(SUM(jumlah * harga_satuan), 0) FROM penjualan_item")).scalar_one()),
            pcs=int(k.execute(text("SELECT COALESCE(SUM(jumlah), 0) FROM penjualan_item")).scalar_one()),
            subtotal=int(k.execute(text("SELECT COALESCE(SUM(subtotal), 0) FROM penjualan")).scalar_one()),
            ongkir=int(k.execute(text("SELECT COALESCE(SUM(ongkir), 0) FROM penjualan")).scalar_one()),
        )


def test_isi_ulang_data_lama_total_sama_dan_belum_dibayar_tidak_ikut(db_sementara):
    _alembic(db_sementara, "upgrade", REVISI_SEBELUMNYA)
    _isi_data_lama(db_sementara)
    with db_sementara.engine.connect() as k:  # hitungan laporan lama atas data yang sama
        lama = k.execute(text(
            "SELECT SUM(i.jumlah), SUM(i.jumlah * i.harga_saat_itu) FROM order_items i JOIN orders o ON o.id = i.order_id "
            "WHERE o.status_konfirmasi = 'dikonfirmasi' AND o.status_pembayaran = 'dikonfirmasi'"
        )).one()
    assert (int(lama[0]), int(lama[1])) == (6, 255000)

    _alembic(db_sementara, "upgrade", "head")
    assert _angka_buku(db_sementara) == dict(baris=2, item=3, pendapatan=255000, pcs=6, subtotal=255000, ongkir=12000)
    with db_sementara.engine.connect() as k:
        baris = [tuple(r) for r in k.execute(text(
            "SELECT nomor_order, jenis, waktu, tanggal_wib, metode, catatan, alasan, dibuat_oleh FROM penjualan ORDER BY nomor_order"
        )).all()]
        assert baris == [
            (1, "penjualan", datetime(2026, 10, 31, 18, 0, 0), date(2026, 11, 1), "kirim", "isi ulang", None, None),  # 01.00 WIB masuk tanggal 1
            (2, "penjualan", datetime(2026, 11, 5, 3, 0, 0), date(2026, 11, 5), "ambil", "isi ulang", None, None),
        ]
        # dibayar_pada = tanggal untuk yang terverifikasi, kosong untuk sisanya
        assert [(r[0], r[1]) for r in k.execute(text("SELECT id, dibayar_pada FROM orders ORDER BY id")).all()] == [
            (1, datetime(2026, 10, 31, 18, 0, 0)), (2, datetime(2026, 11, 5, 3, 0, 0)), (3, None), (4, None), (5, None), (6, None),
        ]
        # nama dan berat disalin dari produk saat ini; harga dari harga_saat_itu
        item = [tuple(r) for r in k.execute(text(
            "SELECT p.nomor_order, i.nama_produk, i.berat_kg, i.harga_satuan, i.jumlah FROM penjualan_item i "
            "JOIN penjualan p ON p.id = i.penjualan_id ORDER BY p.nomor_order, i.id"
        )).all()]
        assert item == [(1, "Beras Sehat", 1.0, 10000, 3), (1, "Beras Sekarat", 5.0, 75000, 1), (2, "Beras Sekarat", 5.0, 75000, 2)]


def test_isi_ulang_dijalankan_dua_kali_tidak_menggandakan_dan_melengkapi_yang_kurang(db_sementara):
    _alembic(db_sementara, "upgrade", REVISI_SEBELUMNYA)
    _isi_data_lama(db_sementara)
    _alembic(db_sementara, "upgrade", "head")
    acuan = dict(baris=2, item=3, pendapatan=255000, pcs=6, subtotal=255000, ongkir=12000)
    assert _angka_buku(db_sementara) == acuan

    migrasi = _muat_migrasi()
    for _ in range(2):  # dijalankan lagi, dua kali: tidak ada baris ganda
        with db_sementara.engine.begin() as k:
            migrasi.isi_ulang_buku_penjualan(k)
        assert _angka_buku(db_sementara) == acuan

    _lepas_trigger_buku_sementara(db_sementara)  # simulasi migrasi terhenti sebelum pengaman SQL P14 dipasang
    with db_sementara.engine.begin() as k:  # simulasi migrasi terhenti sebelum item tersalin
        k.execute(text("DELETE FROM penjualan_item"))
    with db_sementara.engine.begin() as k:
        migrasi.isi_ulang_buku_penjualan(k)
    assert _angka_buku(db_sementara) == acuan


def test_isi_ulang_tidak_menyentuh_baris_buku_yang_ditulis_aplikasi(db_sementara):
    _alembic(db_sementara, "upgrade", "head")
    with db_sementara.engine.begin() as k:
        k.execute(text("INSERT INTO penjualan(jenis, nomor_order, waktu, tanggal_wib, metode, subtotal, ongkir, catatan) VALUES ('penjualan', 9, '2026-11-10 03:00:00', '2026-11-10', 'ambil', 5000, 0, NULL)"))
    migrasi = _muat_migrasi()
    with db_sementara.engine.begin() as k:
        migrasi.isi_ulang_buku_penjualan(k)
    with db_sementara.engine.connect() as k:
        assert k.execute(text("SELECT COUNT(*) FROM penjualan")).scalar_one() == 1
        assert k.execute(text("SELECT COUNT(*) FROM penjualan_item")).scalar_one() == 0


# ================================================================ P1: kolom baru buku, alasan pembatalan, pengayaan
KOLOM_P1 = {("penjualan", c) for c in ("provinsi", "kota", "dipesan_pada", "alasan_kode", "stok_dikembalikan")} | {("penjualan_item", "kategori")}


def buku_p1():
    """Kolom baru P1 dari seluruh baris buku (urut id); `kategori` = daftar kategori item menurut urutan item."""
    with SessionLocal() as db:
        return [
            dict(
                nomor_order=p.nomor_order, jenis=p.jenis, provinsi=p.provinsi, kota=p.kota, dipesan_pada=p.dipesan_pada,
                alasan=p.alasan, alasan_kode=p.alasan_kode, stok_dikembalikan=p.stok_dikembalikan,
                kategori=[i.kategori for i in p.items],
            )
            for p in db.query(Penjualan).order_by(Penjualan.id).all()
        ]


def produk_tambahan(nama, kategori, harga=20000):
    """Produk baru dengan satu varian 1 kg (stok 50). `kategori` None = produk tanpa kategori. Mengembalikan id varian."""
    with SessionLocal() as db:
        kategori_id = None
        if kategori:
            k = db.query(Kategori).filter(Kategori.nama == kategori).first()
            if k is None:
                k = Kategori(nama=kategori)
                db.add(k)
                db.flush()
            kategori_id = k.id
        produk = Produk(nama=nama, kategori_id=kategori_id)
        db.add(produk)
        db.flush()
        v = ProdukVarian(produk_id=produk.id, berat=1.0, harga=harga, stok=50)
        db.add(v)
        db.commit()
        return v.id


def pesan_banyak(klien, daftar, **ubah):
    """Pesanan kirim berisi beberapa varian: `daftar` = [(varian_id, jumlah), ...]."""
    r = klien.post("/order", json=badan(daftar[0][0], daftar[0][1], items=[{"produk_varian_id": v, "jumlah": j} for v, j in daftar], **ubah))
    assert r.status_code == 200, r.text
    return r.json()


def bersih_per_kategori() -> dict:
    with SessionLocal() as db:
        return {
            (k or "(tanpa kategori)"): int(total)
            for k, total in db.execute(text("SELECT kategori, SUM(jumlah * harga_satuan) FROM penjualan_item GROUP BY kategori")).all()
        }


def pembatalan_post(klien, admin, order_id, isi):
    return klien.post(f"/order/{order_id}/batalkan-penjualan", json=isi, headers=admin)


# ---------------------------------------------------------------- P1 langkah 2: waktu lewat waktu.sekarang_utc()
def test_kedaluwarsa_dan_tanggal_pesanan_mengikuti_waktu_beku(klien, varian, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 10, 1, 0, 0)
    o = pesan(klien, varian["id"], 2)
    with SessionLocal() as db:  # default kolom `tanggal` ikut waktu beku dan bulat sampai detik (tanpa mikrodetik)
        assert db.get(Order, o["id"]).tanggal == datetime(2026, 11, 10, 1, 0, 0)
    awal = stok(varian["id"])

    bekukan(monkeypatch, 2026, 11, 11, 0, 59, 59)  # 23 jam 59 menit 59 detik kemudian: belum kedaluwarsa
    assert batalkan_order_kedaluwarsa(jam=24) == 0
    assert stok(varian["id"]) == awal
    bekukan(monkeypatch, 2026, 11, 11, 1, 0, 1)  # lewat 24 jam
    assert batalkan_order_kedaluwarsa(jam=24) == 1
    assert stok(varian["id"]) == awal + 2  # stok kembali


# ---------------------------------------------------------------- P1 langkah 4: pengisian saat kejadian
def test_catat_penjualan_mengisi_provinsi_kota_kategori_dan_dipesan_pada(klien, varian, admin, monkeypatch):
    v_merah = produk_tambahan("Merah", "Beras Merah")
    v_polos = produk_tambahan("Polos", None)
    bekukan(monkeypatch, 2026, 11, 10, 1, 30, 0)  # 08.30 WIB: pesanan dibuat
    o = pesan_banyak(klien, [(varian["id"], 2), (v_merah, 1), (v_polos, 3)])
    setujui_alamat(klien, admin, o["id"], 10000)
    bekukan(monkeypatch, 2026, 11, 12, 4, 0, 0)  # dibayar dua hari kemudian
    assert bayar(klien, admin, o["id"]).status_code == 200

    (baris,) = buku_p1()
    assert (baris["provinsi"], baris["kota"]) == ("Jawa Timur", "Kabupaten Situbondo")
    assert baris["dipesan_pada"] == datetime(2026, 11, 10, 1, 30, 0)  # salinan orders.tanggal, BUKAN waktu verifikasi
    assert baris["kategori"] == ["Beras", "Beras Merah", None]  # kategori milik item: satu pesanan, tiga kategori berbeda
    assert baris["alasan_kode"] is None and baris["stok_dikembalikan"] is None  # hanya bermakna pada pembatalan
    with SessionLocal() as db:
        assert db.query(Penjualan).one().waktu == datetime(2026, 11, 12, 4, 0, 0)


def test_catat_penjualan_pesanan_ambil_tanpa_alamat_menyimpan_wilayah_kosong(klien, varian, admin):
    o = pesan(klien, varian["id"], 1, metode="ambil", provinsi=None, kota=None, kecamatan=None, kode_pos=None, nama_jalan=None)
    setujui_alamat(klien, admin, o["id"])
    assert bayar(klien, admin, o["id"]).status_code == 200
    (baris,) = buku_p1()
    assert baris["provinsi"] is None and baris["kota"] is None and baris["dipesan_pada"] is not None
    assert baris["kategori"] == ["Beras"]


def test_buku_tetap_tanpa_data_pribadi_pembeli():
    kolom = {c.name for c in Penjualan.__table__.columns} | {c.name for c in PenjualanItem.__table__.columns}
    assert not kolom & {"nama_pembeli", "no_telepon", "kecamatan", "kode_pos", "nama_jalan", "detail_lainnya", "alamat"}


# ---------------------------------------------------------------- P1 langkah 5: alasan pembatalan
def test_daftar_alasan_pembatalan_sesuai_keputusan_pemilik():
    assert list(buku_penjualan.ALASAN_PEMBATALAN) == ["barang_rusak", "salah_kirim", "pembeli_membatalkan", "pembayaran_bermasalah", "lainnya"]


@pytest.mark.parametrize("kembalikan", [True, False])
def test_pembatalan_menyimpan_alasan_kode_dan_stok_dikembalikan(klien, varian, admin, monkeypatch, kembalikan):
    v_merah = produk_tambahan("Merah", "Beras Merah")
    bekukan(monkeypatch, 2026, 10, 15, 3)
    o = pesan_banyak(klien, [(varian["id"], 2), (v_merah, 1)])
    setujui_alamat(klien, admin, o["id"], 10000)
    assert bayar(klien, admin, o["id"]).status_code == 200
    bekukan(monkeypatch, 2026, 11, 2, 18, 30, 0)
    r = pembatalan_post(klien, admin, o["id"], {"alasan_kode": "barang_rusak", "alasan": "Retak di perjalanan", "kembalikan_stok": kembalikan})
    assert r.status_code == 200, r.text

    penjualan, pembatalan = buku_p1()
    assert penjualan["alasan_kode"] is None and penjualan["stok_dikembalikan"] is None
    assert pembatalan["alasan_kode"] == "barang_rusak" and pembatalan["alasan"] == "Retak di perjalanan"
    assert pembatalan["stok_dikembalikan"] is kembalikan  # boolean eksplisit di kolom, bukan hanya teks di catatan
    assert buku()[1]["catatan"] == ("stok dikembalikan" if kembalikan else "stok tidak dikembalikan")  # teks lama tetap ditulis
    for kolom in ("provinsi", "kota", "dipesan_pada", "kategori"):  # pembatalan meniadakan persis apa yang dulu dicatat
        assert pembatalan[kolom] == penjualan[kolom], kolom
    assert bersih_per_kategori() == {"Beras": 0, "Beras Merah": 0}  # angka bersih per kategori kembali nol


def test_pembatalan_klien_lama_tanpa_alasan_kode_disimpan_null(klien, varian, admin):
    o = pesanan_terverifikasi(klien, admin, varian["id"], 2)
    assert batalkan(klien, admin, o["id"], alasan="Pembeli minta batal").status_code == 200  # tanpa alasan_kode dan kembalikan_stok
    _, pembatalan = buku_p1()
    assert pembatalan["alasan_kode"] is None and pembatalan["alasan"] == "Pembeli minta batal"
    assert pembatalan["stok_dikembalikan"] is False  # bawaan lama: stok tidak dikembalikan


@pytest.mark.parametrize(
    "kode, teks",
    [("barang_rusak", "Barang rusak"), ("salah_kirim", "Salah kirim"), ("pembeli_membatalkan", "Pembeli membatalkan"), ("pembayaran_bermasalah", "Pembayaran bermasalah")],
)
def test_pembatalan_kode_tanpa_keterangan_memakai_teks_baku(klien, varian, admin, kode, teks):
    o = pesanan_terverifikasi(klien, admin, varian["id"], 1)
    assert pembatalan_post(klien, admin, o["id"], {"alasan_kode": kode}).status_code == 200
    _, pembatalan = buku_p1()
    assert (pembatalan["alasan_kode"], pembatalan["alasan"]) == (kode, teks)


def test_pembatalan_lainnya_wajib_keterangan_dan_kode_asing_ditolak(klien, varian, admin):
    o = pesanan_terverifikasi(klien, admin, varian["id"], 1)
    for isi in (
        {"alasan_kode": "lainnya"},
        {"alasan_kode": "lainnya", "alasan": "   "},
        {"alasan_kode": "ngawur", "alasan": "keterangan cukup panjang"},
        {"alasan_kode": "barang_rusak", "alasan": "ab"},  # keterangan yang diisi tetap minimal 3 karakter
    ):
        r = pembatalan_post(klien, admin, o["id"], isi)
        assert r.status_code == 422, (isi, r.text)
    assert len(buku()) == 1  # tidak ada yang ditulis
    with SessionLocal() as db:
        assert db.get(Order, o["id"]).status_konfirmasi == "dikonfirmasi"

    r = pembatalan_post(klien, admin, o["id"], {"alasan_kode": "lainnya", "alasan": "Pembeli pindah alamat", "kembalikan_stok": True})
    assert r.status_code == 200, r.text
    _, pembatalan = buku_p1()
    assert (pembatalan["alasan_kode"], pembatalan["alasan"], pembatalan["stok_dikembalikan"]) == ("lainnya", "Pembeli pindah alamat", True)


# ---------------------------------------------------------------- P1 langkah 3 dan 6: migrasi dan pengayaan baris lama
def _muat_migrasi_p1():
    berkas = BACKEND / "alembic" / "versions" / f"{REVISI_P1}_buku_penjualan_wilayah_kategori_alasan.py"
    spesifikasi = importlib.util.spec_from_file_location("migrasi_buku_p1", berkas)
    modul = importlib.util.module_from_spec(spesifikasi)
    spesifikasi.loader.exec_module(modul)
    return modul


def _semua_isi_buku(db):
    """Seluruh kolom, seluruh baris, dua tabel buku (urut id): untuk membuktikan dua keadaan identik."""
    with db.engine.connect() as k:
        return (
            [tuple(r) for r in k.execute(text("SELECT * FROM penjualan ORDER BY id")).all()],
            [tuple(r) for r in k.execute(text("SELECT * FROM penjualan_item ORDER BY id")).all()],
        )


def _kolom_lama_buku(db):
    """Hanya kolom yang sudah ada sebelum P1 (nilai-nilai ini tidak boleh berubah oleh pengayaan)."""
    with db.engine.connect() as k:
        return (
            [tuple(r) for r in k.execute(text("SELECT id, jenis, nomor_order, waktu, tanggal_wib, metode, subtotal, ongkir, alasan, catatan, dibuat_oleh FROM penjualan ORDER BY id")).all()],
            [tuple(r) for r in k.execute(text("SELECT id, penjualan_id, produk_varian_id, nama_produk, berat_kg, harga_satuan, jumlah FROM penjualan_item ORDER BY id")).all()],
        )


def _kolom_baru_buku(db):
    with db.engine.connect() as k:
        baris = {
            (r[0], r[1]): tuple(r[2:])
            for r in k.execute(text("SELECT nomor_order, jenis, provinsi, kota, dipesan_pada, alasan_kode, stok_dikembalikan FROM penjualan")).all()
        }
        item = {
            (r[0], r[1], r[2]): r[3]
            for r in k.execute(text("SELECT p.nomor_order, p.jenis, i.nama_produk, i.kategori FROM penjualan_item i JOIN penjualan p ON p.id = i.penjualan_id")).all()
        }
    return baris, item


def _siapkan_buku_sebelum_p1(db):
    """Buku seperti dibuat tahap 1 (skema a9d3f5b7c1e8), sebelum kolom P1 ada.

    Penjualan (hasil isi ulang): pesanan 1 (Jawa Timur; produk berkategori Beras dan Beras Merah), 2 (Jawa Tengah; Beras Merah),
    7 (ambil sendiri tanpa wilayah; produk tanpa kategori). Pembatalan ditulis "aplikasi tahap 1" untuk 1 (catatan: stok
    dikembalikan), 2 (stok tidak dikembalikan), dan 7 (catatan lain: tidak bisa dibaca). Nomor 99: pesanan DAN varian sudah hilang.
    """
    _alembic(db, "upgrade", REVISI_SEBELUMNYA)
    _isi_data_lama(db)
    with db.engine.begin() as k:
        for sql in (
            "INSERT INTO kategori(nama) VALUES ('Beras Merah')",  # id 2
            "UPDATE produk SET kategori_id = 2 WHERE id = 2",
            "INSERT INTO produk(id, nama, kategori_id) VALUES (3, 'Beras Polos', NULL)",
            "INSERT INTO produk_varian(id, produk_id, berat, harga, stok) VALUES (3, 3, 2, 20000, 5)",
            "UPDATE orders SET provinsi = 'Jawa Timur', kota = 'Kabupaten Situbondo' WHERE id = 1",
            "UPDATE orders SET provinsi = 'Jawa Tengah', kota = 'Kota Semarang' WHERE id = 2",
            "INSERT INTO orders(id, nama_pembeli, tanggal, total, status_konfirmasi, status_pembayaran, ongkir, metode) "
            "VALUES (7, 'Gita', '2026-11-12 04:00:00', 40000, 'dikonfirmasi', 'dikonfirmasi', 0, 'ambil')",
            "INSERT INTO order_items(order_id, produk_varian_id, jumlah, harga_saat_itu) VALUES (7, 3, 2, 20000)",
        ):
            k.execute(text(sql))
    _alembic(db, "upgrade", REVISI_BUKU)  # isi ulang a9d3f5b7c1e8: baris penjualan untuk pesanan 1, 2, 7
    with db.engine.begin() as k:
        for sql in (
            "INSERT INTO penjualan(jenis, nomor_order, waktu, tanggal_wib, metode, subtotal, ongkir, alasan, catatan, dibuat_oleh) VALUES "
            "('pembatalan', 1, '2026-11-10 03:00:00', '2026-11-10', 'kirim', -105000, -12000, 'Barang rusak', 'stok dikembalikan', 'admin'),"
            "('pembatalan', 2, '2026-11-11 03:00:00', '2026-11-11', 'ambil', -150000, 0, 'Pembeli batal', 'stok tidak dikembalikan', 'admin'),"
            "('pembatalan', 7, '2026-11-13 03:00:00', '2026-11-13', 'ambil', -40000, 0, 'Salah catat', 'dibatalkan manual', 'admin')",
            "INSERT INTO penjualan_item(penjualan_id, produk_varian_id, nama_produk, berat_kg, harga_satuan, jumlah) "
            "SELECT pb.id, i.produk_varian_id, i.nama_produk, i.berat_kg, i.harga_satuan, -i.jumlah FROM penjualan pb "
            "JOIN penjualan pj ON pj.nomor_order = pb.nomor_order AND pj.jenis = 'penjualan' "
            "JOIN penjualan_item i ON i.penjualan_id = pj.id WHERE pb.jenis = 'pembatalan'",
            "INSERT INTO penjualan(jenis, nomor_order, waktu, tanggal_wib, metode, subtotal, ongkir, alasan, catatan, dibuat_oleh) VALUES "
            "('penjualan', 99, '2026-09-01 03:00:00', '2026-09-01', 'kirim', 10000, 0, NULL, 'isi ulang', NULL),"
            "('pembatalan', 99, '2026-09-02 03:00:00', '2026-09-02', 'kirim', -10000, 0, 'Hilang', 'stok dikembalikan', 'admin')",
            "INSERT INTO penjualan_item(penjualan_id, produk_varian_id, nama_produk, berat_kg, harga_satuan, jumlah) "
            "SELECT id, 999, 'Produk Lama', 1, 10000, IF(jenis = 'penjualan', 1, -1) FROM penjualan WHERE nomor_order = 99",
        ):
            k.execute(text(sql))


def test_pengayaan_buku_lama_mengisi_kolom_baru_idempoten_dan_tidak_mengubah_angka_lama(db_sementara):
    _siapkan_buku_sebelum_p1(db_sementara)
    lama = _kolom_lama_buku(db_sementara)
    angka_lama = _angka_buku(db_sementara)
    assert angka_lama["baris"] == 8 and angka_lama["item"] == 10  # 3 penjualan + 3 pembatalan + 2 baris nomor 99
    assert angka_lama["pendapatan"] == 0 and angka_lama["pcs"] == 0  # setiap penjualan dibatalkan: angka bersih nol

    _alembic(db_sementara, "upgrade", "head")  # migrasi P1 + pengayaan
    assert _kolom_lama_buku(db_sementara) == lama  # angka, tanggal, dan teks buku lama utuh
    assert _angka_buku(db_sementara) == angka_lama

    surabaya = ("Jawa Timur", "Kabupaten Situbondo", datetime(2026, 10, 31, 18, 0, 0))
    semarang = ("Jawa Tengah", "Kota Semarang", datetime(2026, 11, 5, 3, 0, 0))
    ambil = (None, None, datetime(2026, 11, 12, 4, 0, 0))  # ambil sendiri: tanpa wilayah, tanggal pesan tetap terisi
    baris, item = _kolom_baru_buku(db_sementara)
    assert baris == {
        (1, "penjualan"): (*surabaya, None, None),
        (1, "pembatalan"): (*surabaya, None, 1),  # catatan "stok dikembalikan" -> True
        (2, "penjualan"): (*semarang, None, None),
        (2, "pembatalan"): (*semarang, None, 0),  # catatan "stok tidak dikembalikan" -> False
        (7, "penjualan"): (*ambil, None, None),
        (7, "pembatalan"): (*ambil, None, None),  # catatan lain: dibiarkan NULL, bukan ditebak
        (99, "penjualan"): (None, None, None, None, None),  # pesanan sudah hilang: tidak ada yang bisa disalin
        (99, "pembatalan"): (None, None, None, None, 1),  # tetapi catatan stok tetap terbaca
    }  # alasan_kode baris lama sengaja NULL semua
    assert item == {
        (1, "penjualan", "Beras Sehat"): "Beras", (1, "penjualan", "Beras Sekarat"): "Beras Merah",
        (1, "pembatalan", "Beras Sehat"): "Beras", (1, "pembatalan", "Beras Sekarat"): "Beras Merah",
        (2, "penjualan", "Beras Sekarat"): "Beras Merah", (2, "pembatalan", "Beras Sekarat"): "Beras Merah",
        (7, "penjualan", "Beras Polos"): None, (7, "pembatalan", "Beras Polos"): None,  # produk tanpa kategori
        (99, "penjualan", "Produk Lama"): None, (99, "pembatalan", "Produk Lama"): None,  # varian sudah hilang
    }

    # Dijalankan lagi (dua kali): hasilnya sama persis, tidak ada baris ganda.
    migrasi = _muat_migrasi_p1()
    setelah = _semua_isi_buku(db_sementara)
    for _ in range(2):
        with db_sementara.engine.begin() as k:
            migrasi.perkaya_buku_penjualan(k)
        assert _semua_isi_buku(db_sementara) == setelah

    # Simulasi pengayaan data lama oleh DBA: trigger sementara dilepas hanya pada database uji yang akan dibuang.
    _lepas_trigger_buku_sementara(db_sementara)
    # Tidak menimpa yang sudah terisi; pembatalan yang pesanannya hilang meminjam dari penjualan yang dibatalkannya.
    with db_sementara.engine.begin() as k:
        k.execute(text("UPDATE penjualan SET provinsi = 'Bali', kota = 'Kota Denpasar' WHERE nomor_order = 1 AND jenis = 'penjualan'"))
        k.execute(text("UPDATE penjualan SET provinsi = 'Bali', kota = 'Kota Denpasar', dipesan_pada = '2026-08-30 05:00:00' WHERE nomor_order = 99 AND jenis = 'penjualan'"))
        k.execute(text("UPDATE penjualan_item i JOIN penjualan p ON p.id = i.penjualan_id SET i.kategori = 'Beras' WHERE p.nomor_order = 99 AND p.jenis = 'penjualan'"))
    with db_sementara.engine.begin() as k:
        migrasi.perkaya_buku_penjualan(k)
    baris, item = _kolom_baru_buku(db_sementara)
    assert baris[(1, "penjualan")][:2] == ("Bali", "Kota Denpasar")  # tidak ditimpa dengan isi orders
    assert baris[(1, "pembatalan")][:2] == ("Jawa Timur", "Kabupaten Situbondo")
    assert baris[(99, "pembatalan")][:3] == ("Bali", "Kota Denpasar", datetime(2026, 8, 30, 5, 0, 0))
    assert item[(99, "pembatalan", "Produk Lama")] == "Beras"
    assert _kolom_lama_buku(db_sementara) == lama  # kolom lama tetap utuh sampai akhir


def test_migrasi_p1_naik_turun_naik_dan_aman_diulang(db_sementara):
    from alembic.script import ScriptDirectory

    skrip = ScriptDirectory.from_config(bootstrap._konfigurasi_alembic())
    assert skrip.get_revision(REVISI_P1).down_revision == REVISI_BUKU  # satu berkas, tepat di atas migrasi buku

    _alembic(db_sementara, "upgrade", "head")
    assert _versi(db_sementara) == _kepala_skrip()
    assert KOLOM_P1 <= _kolom_dan_tabel(db_sementara)[0]
    assert "No new upgrade operations detected" in _alembic(db_sementara, "check")

    with db_sementara.engine.begin() as k:
        k.execute(text(
            "INSERT INTO penjualan(jenis, nomor_order, waktu, tanggal_wib, metode, subtotal, ongkir, provinsi, alasan_kode) "
            "VALUES ('penjualan', 5, '2026-11-01 03:00:00', '2026-11-01', 'kirim', 1000, 0, 'Bali', 'barang_rusak')"
        ))
    _alembic(db_sementara, "downgrade", REVISI_BUKU)  # downgrade() berfungsi: hanya kolom P1 yang hilang
    assert _versi(db_sementara) == REVISI_BUKU
    kolom, tabel = _kolom_dan_tabel(db_sementara)
    assert not (KOLOM_P1 & kolom) and {"penjualan", "penjualan_item"} <= tabel
    with db_sementara.engine.connect() as k:
        assert k.execute(text("SELECT COUNT(*) FROM penjualan")).scalar_one() == 1  # barisnya tetap, hanya kolomnya yang lepas

    with db_sementara.engine.begin() as k:  # simulasi migrasi yang pernah terhenti di tengah: satu kolom sudah ada (DDL MySQL tidak di-rollback)
        k.execute(text("ALTER TABLE penjualan ADD COLUMN provinsi VARCHAR(100) NULL"))
    _alembic(db_sementara, "upgrade", "head")  # naik lagi tanpa galat "duplicate column"
    assert _versi(db_sementara) == _kepala_skrip()
    assert KOLOM_P1 <= _kolom_dan_tabel(db_sementara)[0]
    assert "No new upgrade operations detected" in _alembic(db_sementara, "check")
