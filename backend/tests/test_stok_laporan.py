"""P10 (tahap 5a): tab Stok. Batas stok tersimpan per varian, stok tertahan, laju jual 30 hari dari BUKU, perkiraan habis,
beras curah siap kemas, saran batas, kompatibilitas respons lama `GET /api/laporan/stok-rendah`, dan migrasi d4f1b8a6c902.

Semua tes berjalan di MySQL uji (lihat conftest.py dan README-TES.md). Waktu dibekukan dengan `bekukan(...)`; penjualan
dibuat lewat alur pesanan sungguhan bila yang diuji alurnya, dan lewat `jual(...)` (INSERT ke buku) bila yang diuji hanya
hitungan tanggal.
"""
import importlib.util
import itertools
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from alembic.script import ScriptDirectory
from sqlalchemy import text

from app import bootstrap, stok_laporan
from app.buku_penjualan import JENIS_PEMBATALAN, JENIS_PENJUALAN
from app.database import SessionLocal
from app.models import Order, Pengaturan, PenerimaanBahanBaku, Pemasok, Penggilingan, Produk, ProdukVarian
from tests.test_buku_penjualan import ALAMAT, TELP, batalkan, bayar, bekukan, pesan, pesanan_terverifikasi, produk_tambahan, setujui_alamat
from tests.test_laporan_buku import sisipkan
from tests.test_migrasi_mysql import alembic, tipe_kolom, versi_tercatat

BACKEND = Path(__file__).resolve().parents[1]
REVISI_SEBELUM_P10 = "e8b2d4f6a1c3"
REVISI_P10 = "d4f1b8a6c902"
HARI_INI = date(2026, 11, 23)  # tanggal WIB saat waktu dibeku: 23 Nov 2026 10.00 WIB
KUNCI_RESPONS = {
    "id", "nama", "berat", "stok", "status", "produk_id", "batas", "batas_sumber", "batas_stok", "tertahan", "fisik_gudang",
    "terjual_30_hari", "transaksi_30_hari", "perkiraan_habis_hari", "perkiraan_habis_status", "curah_sisa_kg",
    "curah_siap_kemas_pcs", "terjual_7_hari", "saran_batas",
}
KUNCI_LAMA = {"id", "nama", "berat", "stok", "status"}
_nomor = itertools.count(9000)


# ---------------------------------------------------------------- bantu
def beku(monkeypatch):
    bekukan(monkeypatch, 2026, 11, 23, 3, 0, 0)  # 10.00 WIB


def stok_rendah(klien, admin, **param):
    r = klien.get("/laporan/stok-rendah", params=param, headers=admin)
    assert r.status_code == 200, r.text
    return r.json()


def baris(hasil, varian_id):
    ketemu = [b for b in hasil if b["id"] == varian_id]
    assert len(ketemu) == 1, f"varian {varian_id} tidak ada di {[b['id'] for b in hasil]}"
    return ketemu[0]


def atur_stok(varian_id, jumlah):
    with SessionLocal() as db:
        db.get(ProdukVarian, varian_id).stok = jumlah
        db.commit()


def buat_varian(produk_id, berat, stok=50, harga=20000):
    with SessionLocal() as db:
        v = ProdukVarian(produk_id=produk_id, berat=berat, harga=harga, stok=stok)
        db.add(v)
        db.commit()
        return v.id


def jual(varian_id, jumlah, hari_lalu=0, jenis=JENIS_PENJUALAN):
    """Satu baris buku untuk satu varian pada `hari_lalu` hari sebelum HARI_INI (tanggal WIB). Pembatalan: jumlah NEGATIF."""
    sisipkan(next(_nomor), jenis, HARI_INI - timedelta(days=hari_lalu), [(varian_id, "Original", 1.0, 35000, jumlah)])


def bawaan_diubah(nilai):
    """Ubah baris pengaturan batas_stok_bawaan; None menghapus barisnya."""
    with SessionLocal() as db:
        baris_ = db.get(Pengaturan, stok_laporan.KUNCI_BATAS_BAWAAN)
        if nilai is None:
            if baris_ is not None:
                db.delete(baris_)
        elif baris_ is None:
            db.add(Pengaturan(kunci=stok_laporan.KUNCI_BATAS_BAWAAN, nilai=str(nilai)))
        else:
            baris_.nilai = str(nilai)
        db.commit()


def batas_tersimpan(varian_id):
    with SessionLocal() as db:
        return db.get(ProdukVarian, varian_id).batas_stok


def beri_curah(produk_id, masuk_kg, hasil_kg):
    """Catatan penerimaan (lolos mutu) dan satu penggilingan: menambah `hasil_kg` ke hasil giling produk."""
    with SessionLocal() as db:
        pemasok = db.query(Pemasok).first()
        if pemasok is None:
            pemasok = Pemasok(nama="Tani Makmur", kontak="08123")
            db.add(pemasok)
            db.flush()
        penerimaan = PenerimaanBahanBaku(pemasok_id=pemasok.id, produk_id=produk_id, berat_kg=masuk_kg, status_mutu="lolos")
        db.add(penerimaan)
        db.flush()
        db.add(Penggilingan(penerimaan_id=penerimaan.id, berat_masuk_kg=masuk_kg, berat_hasil_kg=hasil_kg))
        db.commit()


# ---------------------------------------------------------------- 1. batas tersimpan per varian
def test_batas_stok_per_varian_menimpa_bawaan_dan_tersimpan(klien, varian, admin):
    v1 = varian["id"]
    v2 = buat_varian(varian["produk_id"], 5.0)
    atur_stok(v1, 8)
    atur_stok(v2, 8)

    semua = stok_rendah(klien, admin, semua="true")
    for vid in (v1, v2):
        b = baris(semua, vid)
        assert (b["batas"], b["batas_sumber"], b["batas_stok"], b["status"]) == (5, "bawaan", None, "aman")

    # Batas varian 1 dinaikkan menjadi 10: stok 8 kini menipis. Varian 2 tidak ikut berubah.
    r = klien.patch(f"/produk-varian/{v1}/batas-stok", json={"batas_stok": 10}, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json() == dict(id=v1, produk_id=varian["produk_id"], batas_stok=10, batas=10, batas_sumber="varian", stok=8, status="rendah")
    assert batas_tersimpan(v1) == 10 and batas_tersimpan(v2) is None  # benar-benar tertulis di database

    # Tersimpan: permintaan baru (bukan sisa state halaman) tetap membaca 10; tanpa `semua` hanya yang menipis.
    hanya = stok_rendah(klien, admin)
    assert [b["id"] for b in hanya] == [v1]
    assert (hanya[0]["batas"], hanya[0]["batas_sumber"], hanya[0]["status"]) == (10, "varian", "rendah")
    assert baris(stok_rendah(klien, admin, semua="true"), v2)["batas_sumber"] == "bawaan"

    # Batas bawaan di pengaturan diubah menjadi 8: varian 2 (tanpa batas sendiri) ikut; varian 1 dengan batas 3 tetap aman.
    klien.patch(f"/produk-varian/{v1}/batas-stok", json={"batas_stok": 3}, headers=admin)
    bawaan_diubah(8)
    semua = stok_rendah(klien, admin, semua="true")
    assert (baris(semua, v2)["batas"], baris(semua, v2)["batas_sumber"], baris(semua, v2)["status"]) == (8, "bawaan", "rendah")
    assert (baris(semua, v1)["batas"], baris(semua, v1)["batas_sumber"], baris(semua, v1)["status"]) == (3, "varian", "aman")

    # null mengembalikan ke batas bawaan.
    r = klien.patch(f"/produk-varian/{v1}/batas-stok", json={"batas_stok": None}, headers=admin)
    assert r.status_code == 200 and r.json()["batas_stok"] is None and r.json()["batas_sumber"] == "bawaan" and r.json()["batas"] == 8
    assert batas_tersimpan(v1) is None


def test_parameter_batas_lama_menimpa_batas_varian_dan_bawaan(klien, varian, admin):
    v1 = varian["id"]
    atur_stok(v1, 8)
    klien.patch(f"/produk-varian/{v1}/batas-stok", json={"batas_stok": 2}, headers=admin)
    assert stok_rendah(klien, admin) == []  # batas varian 2 < stok 8
    hasil = stok_rendah(klien, admin, batas=20)  # perilaku lama: satu batas untuk semua varian
    assert [(b["id"], b["batas"], b["batas_sumber"], b["status"]) for b in hasil] == [(v1, 20, "permintaan", "rendah")]
    assert batas_tersimpan(v1) == 2  # parameter ?batas= tidak menulis apa pun


def test_batas_bawaan_hilang_atau_tidak_sah_jatuh_ke_lima(klien, varian, admin):
    atur_stok(varian["id"], 5)
    for isi in (None, "abc", "-3", "2000000", ""):
        bawaan_diubah(isi)
        b = baris(stok_rendah(klien, admin, semua="true"), varian["id"])
        assert (b["batas"], b["batas_sumber"], b["status"]) == (5, "bawaan", "rendah"), isi
    assert stok_laporan.BATAS_BAWAAN_AWAL == 5


@pytest.mark.parametrize("badan", [{"batas_stok": 0}, {"batas_stok": 1_000_000}, {"batas_stok": None}])
def test_patch_batas_stok_nilai_sah_diterima(klien, varian, admin, badan):
    r = klien.patch(f"/produk-varian/{varian['id']}/batas-stok", json=badan, headers=admin)
    assert r.status_code == 200, r.text
    assert batas_tersimpan(varian["id"]) == badan["batas_stok"]


@pytest.mark.parametrize(
    "badan",
    [{"batas_stok": -1}, {"batas_stok": 1_000_001}, {"batas_stok": "5"}, {"batas_stok": 5.5}, {"batas_stok": 5.0}, {"batas_stok": True}, {"batas_stok": []}, {}, {"batas": 5}],
)
def test_patch_batas_stok_nilai_tidak_sah_ditolak_422_dan_tidak_menulis(klien, varian, admin, badan):
    klien.patch(f"/produk-varian/{varian['id']}/batas-stok", json={"batas_stok": 7}, headers=admin)
    r = klien.patch(f"/produk-varian/{varian['id']}/batas-stok", json=badan, headers=admin)
    assert r.status_code == 422, r.text
    assert batas_tersimpan(varian["id"]) == 7  # {} tidak boleh diam-diam menjadi "kembali ke bawaan"


def test_patch_batas_stok_wajib_login_dan_varian_harus_ada(klien, varian, admin):
    assert klien.patch(f"/produk-varian/{varian['id']}/batas-stok", json={"batas_stok": 3}).status_code == 401
    assert klien.patch("/produk-varian/999999/batas-stok", json={"batas_stok": 3}, headers=admin).status_code == 404
    assert klien.get("/laporan/stok-rendah").status_code == 401
    assert batas_tersimpan(varian["id"]) is None


def test_batas_stok_tidak_bocor_ke_daftar_varian_publik_dan_tidak_hilang_saat_varian_diubah(klien, varian, admin):
    v = varian["id"]
    klien.patch(f"/produk-varian/{v}/batas-stok", json={"batas_stok": 12}, headers=admin)
    publik = klien.get("/produk-varian").json()  # tanpa login: daftar varian dibaca halaman publik
    assert publik and all("batas_stok" not in x and "batas" not in x for x in publik)
    r = klien.put(f"/produk-varian/{v}", json=dict(produk_id=varian["produk_id"], berat=1.0, harga=36000, stok=50), headers=admin)
    assert r.status_code == 200, r.text
    assert "batas_stok" not in r.json()
    assert batas_tersimpan(v) == 12  # PUT lama tidak menyentuh batas


def test_mengubah_batas_tidak_menimpa_stok_yang_baru_berubah_oleh_pesanan(klien, varian, admin):
    v = varian["id"]
    with SessionLocal() as db:  # sesi basi yang memegang varian dengan stok 50
        basi = db.get(ProdukVarian, v)
        assert basi.stok == 50
        pesan(klien, v, 4)  # pesanan lain mengurangi stok menjadi 46
        assert klien.patch(f"/produk-varian/{v}/batas-stok", json={"batas_stok": 9}, headers=admin).status_code == 200
    with SessionLocal() as db:
        v_db = db.get(ProdukVarian, v)
        assert (v_db.stok, v_db.batas_stok) == (46, 9)


# ---------------------------------------------------------------- 2. stok tertahan
def test_stok_tertahan_dihitung_dari_tahap_menunggu_alamat_dan_menunggu_pembayaran(klien, varian, admin, monkeypatch):
    beku(monkeypatch)
    v = varian["id"]

    def tertahan():
        b = baris(stok_rendah(klien, admin, semua="true"), v)
        return b["tertahan"], b["stok"], b["fisik_gudang"]

    assert tertahan() == (0, 50, 50)

    o1 = pesan(klien, v, 3)  # menunggu_alamat
    assert tertahan() == (3, 47, 50)

    o2 = pesan(klien, v, 4)
    setujui_alamat(klien, admin, o2["id"], ongkir=10000)  # menunggu_pembayaran
    assert tertahan() == (7, 43, 50)

    # Tahap yang TIDAK menahan stok: dikonfirmasi (sudah dibayar = terjual), ditolak (alamat dan pembayaran), dibatalkan
    # (pembeli dan admin), kedaluwarsa.
    o3 = pesanan_terverifikasi(klien, admin, v, jumlah=5)
    assert tertahan() == (7, 38, 45)  # 5 pcs terjual, bukan tertahan
    o4 = pesan(klien, v, 6)
    klien.patch(f"/order/{o4['id']}/konfirmasi", json={"status_konfirmasi": "ditolak", "ongkir": 0}, headers=admin)
    o5 = pesan(klien, v, 2)
    setujui_alamat(klien, admin, o5["id"])
    assert bayar(klien, admin, o5["id"], "ditolak").status_code == 200
    o6 = pesan(klien, v, 1)
    assert klien.post(f"/order/lacak/{o6['id']}/batal", headers={"X-Token-Lacak": o6["token_lacak"]}).status_code == 200
    o7 = pesan(klien, v, 8)
    with SessionLocal() as db:
        db.get(Order, o7["id"]).tanggal = datetime(2026, 11, 19, 3, 0, 0)  # 4 hari lalu
        db.commit()
    from app.kedaluwarsa import batalkan_order_kedaluwarsa

    assert batalkan_order_kedaluwarsa() == 1  # hanya o7 (o1 dan o2 masih baru; o2 sudah bukan "menunggu")
    assert batalkan(klien, admin, o3["id"], kembalikan_stok=False).status_code == 200  # penjualan o3 dibatalkan, stok tidak kembali
    assert tertahan() == (7, 38, 45)  # tetap hanya o1 (3) + o2 (4)

    # Pesanan yang ditolak membuat stok dan tertahan kembali; yang dibayar membuat tertahan berpindah menjadi terjual.
    klien.patch(f"/order/{o1['id']}/konfirmasi", json={"status_konfirmasi": "ditolak", "ongkir": 0}, headers=admin)
    assert tertahan() == (4, 41, 45)
    assert bayar(klien, admin, o2["id"]).status_code == 200
    assert tertahan() == (0, 41, 41)


def test_tertahan_menjumlahkan_banyak_pesanan_dan_banyak_varian_dan_menghormati_batas(klien, varian, admin, monkeypatch):
    beku(monkeypatch)
    v1 = varian["id"]
    v2 = produk_tambahan("Beras Merah", "Beras")
    for jumlah in (2, 3):
        pesan(klien, v1, jumlah)  # dua pesanan menunggu_alamat untuk varian 1
    campur = klien.post("/order", json=dict(nama_pembeli="Sari", no_telepon=TELP, metode="kirim", **ALAMAT, items=[
        {"produk_varian_id": v1, "jumlah": 5}, {"produk_varian_id": v2, "jumlah": 7}]))
    assert campur.status_code == 200, campur.text
    setujui_alamat(klien, admin, campur.json()["id"])
    hasil = stok_rendah(klien, admin, semua="true")
    assert (baris(hasil, v1)["tertahan"], baris(hasil, v2)["tertahan"]) == (10, 7)


# ---------------------------------------------------------------- 3. beras curah siap kemas
@pytest.mark.parametrize(
    "sisa, berat, harapan",
    [
        (6.5, 1.0, 6), (6.5, 5.0, 1), (6.5, 0.1, 65), (4.5, 5.0, 0), (0.3, 0.1, 3),  # 0,3/0,1 = 2,9999999999999996 di float
        (2.9999995, 1.0, 3), (2.99999, 1.0, 2), (0.0, 1.0, 0), (-1.0, 1.0, 0), (5.0, 5.0, 1), (4.99999, 5.0, 0), (4.999999, 5.0, 1),  # 1e-6 kg: toleransi yang sama dengan pengemasan
    ],
)
def test_kemasan_dari_curah_dibulatkan_ke_bawah_dengan_toleransi_pengemasan(sisa, berat, harapan):
    assert stok_laporan.kemasan_dari_curah(sisa, berat) == harapan


def test_curah_siap_kemas_dari_sisa_giling_dibagi_berat_varian(klien, varian, admin):
    p = varian["produk_id"]
    v1 = varian["id"]  # 1 kg
    v5 = buat_varian(p, 5.0)
    v01 = buat_varian(p, 0.1)
    lain = produk_tambahan("Beras Hitam", "Beras")  # produk lain: curahnya tidak boleh tercampur
    beri_curah(p, masuk_kg=10, hasil_kg=6.5)

    hasil = stok_rendah(klien, admin, semua="true")
    assert [(baris(hasil, vid)["curah_sisa_kg"], baris(hasil, vid)["curah_siap_kemas_pcs"]) for vid in (v1, v5, v01)] == [(6.5, 6), (6.5, 1), (6.5, 65)]
    assert (baris(hasil, lain)["curah_sisa_kg"], baris(hasil, lain)["curah_siap_kemas_pcs"]) == (0.0, 0)  # tanpa penggilingan

    # Mengemas 2 kg (2 pcs x 1 kg) mengurangi curah untuk SEMUA varian produk itu; angkanya sama dengan /hasil-giling.
    assert klien.post("/pengemasan", json={"produk_varian_id": v1, "jumlah_pcs": 2}, headers=admin).status_code == 200
    hasil = stok_rendah(klien, admin, semua="true")
    assert [(baris(hasil, vid)["curah_sisa_kg"], baris(hasil, vid)["curah_siap_kemas_pcs"]) for vid in (v1, v5, v01)] == [(4.5, 4), (4.5, 0), (4.5, 45)]
    giling = {g["produk_id"]: g for g in klien.get("/hasil-giling", headers=admin).json()}
    assert giling[p]["sisa_kg"] == baris(hasil, v1)["curah_sisa_kg"] == 4.5


def test_angka_curah_siap_kemas_memang_bisa_dikemas_dan_satu_lebihnya_ditolak(klien, varian, admin):
    p = varian["produk_id"]
    v01 = buat_varian(p, 0.1)
    beri_curah(p, masuk_kg=0.5, hasil_kg=0.3)  # 0,3 kg / 0,1 kg: kasus float 2,9999999999999996
    n = baris(stok_rendah(klien, admin, semua="true"), v01)["curah_siap_kemas_pcs"]
    assert n == 3
    assert klien.post("/pengemasan", json={"produk_varian_id": v01, "jumlah_pcs": n + 1}, headers=admin).status_code == 400
    assert klien.post("/pengemasan", json={"produk_varian_id": v01, "jumlah_pcs": n}, headers=admin).status_code == 200
    b = baris(stok_rendah(klien, admin, semua="true"), v01)
    assert (b["curah_siap_kemas_pcs"], b["curah_sisa_kg"]) == (0, 0.0)


def test_curah_sama_dengan_hasil_giling_untuk_banyak_produk(klien, varian, admin):
    p1, p2 = varian["produk_id"], None
    v2 = produk_tambahan("Beras Merah", "Beras")
    with SessionLocal() as db:
        p2 = db.get(ProdukVarian, v2).produk_id
    beri_curah(p1, masuk_kg=20, hasil_kg=13.25)
    beri_curah(p1, masuk_kg=10, hasil_kg=5)
    beri_curah(p2, masuk_kg=8, hasil_kg=4.4)
    assert klien.post("/pengemasan", json={"produk_varian_id": varian["id"], "jumlah_pcs": 3}, headers=admin).status_code == 200
    hasil = stok_rendah(klien, admin, semua="true")
    for g in klien.get("/hasil-giling", headers=admin).json():
        vid = varian["id"] if g["produk_id"] == p1 else v2
        assert baris(hasil, vid)["curah_sisa_kg"] == g["sisa_kg"], g


# ---------------------------------------------------------------- 4. laju jual, perkiraan habis, "data kurang"
def test_perkiraan_habis_kosong_bila_tak_ada_penjualan(klien, varian, admin, monkeypatch):
    beku(monkeypatch)
    v = varian["id"]
    atur_stok(v, 10)
    b = baris(stok_rendah(klien, admin, semua="true"), v)
    assert (b["terjual_30_hari"], b["transaksi_30_hari"], b["perkiraan_habis_hari"], b["perkiraan_habis_status"]) == (0, 0, None, "tidak_ada_penjualan")

    # Penjualan yang seluruhnya dibatalkan (bersih 0) dan penjualan di luar 30 hari juga bukan "ada penjualan".
    jual(v, 5, hari_lalu=3)
    jual(v, -5, hari_lalu=0, jenis=JENIS_PEMBATALAN)
    jual(v, 40, hari_lalu=30)  # hari ke-31 (lewat jendela)
    b = baris(stok_rendah(klien, admin, semua="true"), v)
    assert (b["terjual_30_hari"], b["perkiraan_habis_hari"], b["perkiraan_habis_status"]) == (0, None, "tidak_ada_penjualan")


def test_perkiraan_habis_data_kurang_bila_kurang_dari_tiga_transaksi(klien, varian, admin, monkeypatch):
    beku(monkeypatch)
    v = varian["id"]
    atur_stok(v, 10)
    jual(v, 30, hari_lalu=5)  # satu pesanan besar
    jual(v, 6, hari_lalu=2)
    b = baris(stok_rendah(klien, admin, semua="true"), v)
    assert (b["terjual_30_hari"], b["transaksi_30_hari"]) == (36, 2)
    assert (b["perkiraan_habis_hari"], b["perkiraan_habis_status"]) == (None, "data_kurang")  # tidak ditampilkan sebagai angka

    jual(v, 6, hari_lalu=1)  # transaksi ketiga: cukup data
    b = baris(stok_rendah(klien, admin, semua="true"), v)
    assert (b["transaksi_30_hari"], b["perkiraan_habis_status"]) == (3, "ada")
    assert b["perkiraan_habis_hari"] == 10 * 30 // 42  # 7 hari: stok 10 / (42 pcs / 30 hari)


@pytest.mark.parametrize(
    "stok, terjual, harapan",
    [(20, 30, 20), (7, 20, 10), (10, 90, 3), (1, 90, 0), (100, 3, 1000), (0, 30, 0)],
)
def test_perkiraan_habis_stok_dibagi_rata_rata_harian_dibulatkan_ke_bawah(klien, varian, admin, monkeypatch, stok, terjual, harapan):
    beku(monkeypatch)
    v = varian["id"]
    atur_stok(v, stok)
    sisa = terjual
    for hari_lalu, bagian in ((9, terjual - 2 * (terjual // 3)), (5, terjual // 3), (1, terjual // 3)):
        jual(v, bagian, hari_lalu=hari_lalu)
        sisa -= bagian
    assert sisa == 0
    b = baris(stok_rendah(klien, admin, semua="true"), v)
    assert (b["terjual_30_hari"], b["transaksi_30_hari"], b["perkiraan_habis_status"]) == (terjual, 3, "ada")
    assert b["perkiraan_habis_hari"] == harapan


def test_jendela_30_hari_hari_ini_dan_29_hari_sebelumnya_ikut_hari_ke_31_tidak(klien, varian, admin, monkeypatch):
    beku(monkeypatch)
    v = varian["id"]
    jual(v, 1, hari_lalu=0)  # 23 Nov (hari ini)
    jual(v, 2, hari_lalu=29)  # 24 Okt
    jual(v, 4, hari_lalu=30)  # 23 Okt: di luar
    b = baris(stok_rendah(klien, admin, semua="true"), v)
    assert (b["terjual_30_hari"], b["transaksi_30_hari"]) == (3, 2)


def test_hari_ini_ditentukan_server_dalam_wib_bukan_utc(klien, varian, admin, monkeypatch):
    v = varian["id"]
    sisipkan(next(_nomor), JENIS_PENJUALAN, date(2026, 10, 24), [(v, "Original", 1.0, 35000, 3)])
    sisipkan(next(_nomor), JENIS_PENJUALAN, date(2026, 10, 23), [(v, "Original", 1.0, 35000, 5)])

    def terjual():
        return baris(stok_rendah(klien, admin, semua="true"), v)["terjual_30_hari"]

    # 22 Nov 17.30 UTC = 23 Nov 00.30 WIB: hari ini (WIB) 23 Nov, jendela 25 Okt..23 Nov. Kedua penjualan di luar jendela.
    # Bila server memakai tanggal UTC (22 Nov), jendelanya 24 Okt..22 Nov dan penjualan 24 Okt ikut: itulah yang dicegah di sini.
    bekukan(monkeypatch, 2026, 11, 22, 17, 30, 0)
    assert terjual() == 0
    # 22 Nov 16.59.59 UTC = 22 Nov 23.59.59 WIB: hari ini masih 22 Nov, jendela 24 Okt..22 Nov: 24 Okt ikut, 23 Okt tidak.
    bekukan(monkeypatch, 2026, 11, 22, 16, 59, 59)
    assert terjual() == 3
    # Tepat tengah malam WIB (22 Nov 17.00.00 UTC = 23 Nov 00.00.00 WIB): sudah 23 Nov.
    bekukan(monkeypatch, 2026, 11, 22, 17, 0, 0)
    assert terjual() == 0


def test_laju_jual_dibaca_dari_buku_bukan_dari_tabel_orders(klien, varian, admin, monkeypatch):
    beku(monkeypatch)
    v = varian["id"]
    pesanan_menunggu = pesan(klien, v, 9)  # belum dibayar: bukan penjualan
    assert baris(stok_rendah(klien, admin, semua="true"), v)["terjual_30_hari"] == 0
    dibayar = [pesanan_terverifikasi(klien, admin, v, jumlah=n) for n in (2, 3, 5)]
    b = baris(stok_rendah(klien, admin, semua="true"), v)
    assert (b["terjual_30_hari"], b["transaksi_30_hari"], b["perkiraan_habis_status"]) == (10, 3, "ada")

    # Pembatalan mengurangi bersih; menghapus pesanan yang sudah dibatalkan tidak mengubah angka (jejaknya ada di buku).
    assert batalkan(klien, admin, dibayar[2]["id"], kembalikan_stok=True).status_code == 200
    assert baris(stok_rendah(klien, admin, semua="true"), v)["terjual_30_hari"] == 5
    assert klien.delete(f"/order/{dibayar[2]['id']}", headers=admin).status_code == 200
    assert klien.delete(f"/order/{pesanan_menunggu['id']}", headers=admin).status_code == 200
    b = baris(stok_rendah(klien, admin, semua="true"), v)
    assert (b["terjual_30_hari"], b["transaksi_30_hari"]) == (5, 3)  # 3 pesanan terjual (satu di antaranya sudah dibatalkan; bersih 5 pcs)


def test_dua_baris_item_varian_sama_dalam_satu_pesanan_dihitung_satu_transaksi(klien, varian, admin, monkeypatch):
    beku(monkeypatch)
    v = varian["id"]
    sisipkan(next(_nomor), JENIS_PENJUALAN, HARI_INI, [(v, "Original", 1.0, 35000, 2), (v, "Original", 1.0, 35000, 3)])
    b = baris(stok_rendah(klien, admin, semua="true"), v)
    assert (b["terjual_30_hari"], b["transaksi_30_hari"]) == (5, 1)


# ---------------------------------------------------------------- 5. saran batas (tidak pernah otomatis)
def test_saran_batas_dari_penjualan_bersih_7_hari_terakhir_dan_tidak_menulis_apa_pun(klien, varian, admin, monkeypatch):
    beku(monkeypatch)
    v = varian["id"]
    assert baris(stok_rendah(klien, admin, semua="true"), v)["saran_batas"] is None  # tanpa penjualan: tidak ada saran
    jual(v, 4, hari_lalu=6)  # 17 Nov: hari ke-7 (ikut)
    jual(v, 9, hari_lalu=7)  # 16 Nov: di luar 7 hari, tetapi masih di 30 hari
    jual(v, 3, hari_lalu=0)
    jual(v, -1, hari_lalu=0, jenis=JENIS_PEMBATALAN)
    b = baris(stok_rendah(klien, admin, semua="true"), v)
    assert (b["terjual_7_hari"], b["saran_batas"], b["terjual_30_hari"]) == (6, 6, 15)
    assert batas_tersimpan(v) is None  # membaca laporan tidak mengisi batas

    # Admin sudah mengatur batas sendiri: penjualan baru dan pembacaan ulang tidak pernah menimpanya.
    klien.patch(f"/produk-varian/{v}/batas-stok", json={"batas_stok": 20}, headers=admin)
    jual(v, 50, hari_lalu=0)
    b = baris(stok_rendah(klien, admin, semua="true"), v)
    assert (b["batas_stok"], b["batas"], b["saran_batas"]) == (20, 20, 56)
    assert batas_tersimpan(v) == 20


@pytest.mark.parametrize("terjual, harapan", [(0, None), (-3, None), (1, 1), (12, 12), (5_000_000, 1_000_000)])
def test_saran_batas_murni(terjual, harapan):
    assert stok_laporan.saran_batas(terjual) == harapan


# ---------------------------------------------------------------- 6. urutan paling mendesak
def test_urutan_paling_mendesak_dulu_habis_lalu_perkiraan_habis_terkecil_lalu_stok(klien, varian, admin, monkeypatch):
    beku(monkeypatch)
    nama = {}

    def siapkan(label, stok, penjualan=()):
        vid = produk_tambahan(label, "Beras")
        atur_stok(vid, stok)
        for hari_lalu, jumlah in penjualan:
            jual(vid, jumlah, hari_lalu=hari_lalu)
        nama[vid] = label
        return vid

    tiga = lambda total: ((9, total - 2 * (total // 3)), (5, total // 3), (1, total // 3))  # tiga transaksi
    a = siapkan("A habis tanpa penjualan", 0)
    b = siapkan("B stok 5 habis 2 hari", 5, tiga(75))  # 75 pcs/30 hari -> 5 / 2,5 = 2 hari
    c = siapkan("C stok 10 habis 5 hari", 10, tiga(60))  # 60/30 = 2/hari -> 5 hari
    d = siapkan("D stok 3 tanpa penjualan", 3)
    e = siapkan("E stok 4 data kurang", 4, ((2, 8), (1, 8)))  # dua transaksi
    f = siapkan("F habis dengan penjualan", 0, tiga(30))
    g = siapkan("G stok 90 aman 90 hari", 90, tiga(30))
    urutan = [x["id"] for x in stok_rendah(klien, admin, semua="true") if x["id"] in nama]
    # habis dulu (F berperkiraan 0 hari sebelum A tanpa perkiraan); lalu B (2) dan C (5); lalu yang tanpa perkiraan menurut stok:
    # D (3) dan E (4); G berperkiraan 90 hari berada SEBELUM D dan E karena yang berperkiraan didahulukan.
    assert [nama[i] for i in urutan] == [nama[i] for i in (f, a, b, c, g, d, e)]


# ---------------------------------------------------------------- 7. kompatibilitas respons lama
def respons_lama(batas):
    """Salinan kueri `laporan_stok_rendah` SEBELUM P10 (tanpa urutan): himpunan (id, nama, berat, stok, status)."""
    with SessionLocal() as db:
        hasil = (
            db.query(ProdukVarian.id, Produk.nama, ProdukVarian.berat, ProdukVarian.stok)
            .join(Produk, Produk.id == ProdukVarian.produk_id)
            .filter(ProdukVarian.stok <= batas)
            .all()
        )
    return {(r.id, r.nama, r.berat, r.stok, "habis" if r.stok <= 0 else "rendah") for r in hasil}


@pytest.mark.parametrize("batas", [None, 0, 1, 5, 6, 50, 1000])
def test_respons_lama_tetap_sama_isi_dan_arti_lima_field_pertama(klien, varian, admin, batas):
    produk_id = varian["produk_id"]
    for berat, stok in ((2.0, 0), (5.0, 5), (10.0, 6), (0.5, 1)):
        buat_varian(produk_id, berat, stok)
    atur_stok(varian["id"], 50)
    r = klien.get("/laporan/stok-rendah", params={} if batas is None else {"batas": batas}, headers=admin)
    assert r.status_code == 200, r.text
    hasil = r.json()
    assert all(KUNCI_LAMA <= set(b) for b in hasil)  # kelima field lama masih ada
    baru = {(b["id"], b["nama"], b["berat"], b["stok"], b["status"]) for b in hasil}
    assert baru == respons_lama(5 if batas is None else batas)  # tanpa `semua` dan tanpa batas varian: persis respons lama
    assert all(b["status"] in ("habis", "rendah") for b in hasil)  # "aman" hanya muncul dengan semua=true


def test_bentuk_respons_dan_tidak_memuat_data_pembeli(klien, varian, admin):
    o = pesan(klien, varian["id"], 2)
    setujui_alamat(klien, admin, o["id"])
    hasil = stok_rendah(klien, admin, semua="true")
    assert len(hasil) == 1 and set(hasil[0]) == KUNCI_RESPONS
    mentah = str(hasil)
    for rahasia in ("Budi Santoso", TELP, "Jl. Raya Sumberejo", "Panji"):
        assert rahasia not in mentah


def test_semua_true_menyertakan_varian_aman_dan_tanpa_semua_tidak(klien, varian, admin):
    aman = buat_varian(varian["produk_id"], 5.0, stok=500)
    menipis = buat_varian(varian["produk_id"], 2.0, stok=2)
    tanpa = {b["id"] for b in stok_rendah(klien, admin)}
    dengan = {b["id"] for b in stok_rendah(klien, admin, semua="true")}
    assert (aman in tanpa, menipis in tanpa) == (False, True)
    assert {aman, menipis, varian["id"]} == dengan
    assert baris(stok_rendah(klien, admin, semua="true"), aman)["status"] == "aman"


def test_parameter_batas_negatif_ditolak_422(klien, admin):
    assert klien.get("/laporan/stok-rendah", params={"batas": -1}, headers=admin).status_code == 422


# ---------------------------------------------------------------- 8. migrasi d4f1b8a6c902 (naik-turun-naik)
def _modul_migrasi():
    berkas = next((BACKEND / "alembic" / "versions").glob(f"{REVISI_P10}_*.py"))
    spesifikasi = importlib.util.spec_from_file_location("migrasi_p10", berkas)
    modul = importlib.util.module_from_spec(spesifikasi)
    spesifikasi.loader.exec_module(modul)
    return modul


def _bawaan(db):
    with db.engine.connect() as k:
        return k.execute(text("SELECT nilai FROM pengaturan WHERE kunci = 'batas_stok_bawaan'")).scalars().all()


def test_migrasi_batas_stok_naik_turun_naik_dan_satu_head(db_sementara):
    skrip = ScriptDirectory.from_config(bootstrap._konfigurasi_alembic())
    assert len(skrip.get_heads()) == 1  # tetap satu head
    assert skrip.get_revision(REVISI_P10).down_revision == REVISI_SEBELUM_P10

    alembic(db_sementara, "upgrade", REVISI_SEBELUM_P10)
    assert ("produk_varian", "batas_stok") not in tipe_kolom(db_sementara)
    with db_sementara.engine.begin() as k:  # varian lama yang sudah ada sebelum migrasi
        k.execute(text("INSERT INTO kategori(nama) VALUES ('Beras')"))
        k.execute(text("INSERT INTO produk(nama, kategori_id) VALUES ('Original', 1)"))
        k.execute(text("INSERT INTO produk_varian(produk_id, berat, harga, stok) VALUES (1, 1, 35000, 7)"))

    alembic(db_sementara, "upgrade", REVISI_P10)  # naik
    assert versi_tercatat(db_sementara) == REVISI_P10
    assert tipe_kolom(db_sementara)[("produk_varian", "batas_stok")] == "int"
    assert _bawaan(db_sementara) == ["5"]
    with db_sementara.engine.connect() as k:  # baris lama: NULL (memakai bawaan), data lain utuh
        assert tuple(k.execute(text("SELECT batas_stok, stok, harga FROM produk_varian")).one()) == (None, 7, 35000)

    alembic(db_sementara, "downgrade", REVISI_SEBELUM_P10)  # turun
    assert versi_tercatat(db_sementara) == REVISI_SEBELUM_P10
    assert ("produk_varian", "batas_stok") not in tipe_kolom(db_sementara)
    assert _bawaan(db_sementara) == []
    with db_sementara.engine.connect() as k:
        assert tuple(k.execute(text("SELECT stok, harga FROM produk_varian")).one()) == (7, 35000)

    alembic(db_sementara, "upgrade", "head")  # naik lagi (sampai head terbaru)
    assert tipe_kolom(db_sementara)[("produk_varian", "batas_stok")] == "int"
    assert _bawaan(db_sementara) == ["5"]
    assert "No new upgrade operations detected" in alembic(db_sementara, "check")


def test_migrasi_batas_stok_aman_diulang_dan_tidak_menimpa_nilai_yang_sudah_diubah(db_sementara):
    alembic(db_sementara, "upgrade", REVISI_P10)
    with db_sementara.engine.begin() as k:
        k.execute(text("UPDATE pengaturan SET nilai = '9' WHERE kunci = 'batas_stok_bawaan'"))
        # Migrasi yang terhenti di tengah (DDL MySQL tidak bisa di-rollback): kolom sudah ada tetapi versi belum tercatat.
        k.execute(text("UPDATE alembic_version SET version_num = :v"), {"v": REVISI_SEBELUM_P10})
    alembic(db_sementara, "upgrade", REVISI_P10)  # tidak boleh gagal "duplicate column" dan tidak boleh menimpa '9'
    assert versi_tercatat(db_sementara) == REVISI_P10
    assert _bawaan(db_sementara) == ["9"]

    modul = _modul_migrasi()
    with db_sementara.engine.begin() as k:  # langkah isi ulang dipanggil dua kali lagi: tetap satu baris, tetap '9'
        modul.tambah_batas_bawaan(k)
        modul.tambah_batas_bawaan(k)
    assert _bawaan(db_sementara) == ["9"]

    with db_sementara.engine.begin() as k:  # baris hilang: dibuat ulang '5'
        k.execute(text("DELETE FROM pengaturan WHERE kunci = 'batas_stok_bawaan'"))
        modul.tambah_batas_bawaan(k)
    assert _bawaan(db_sementara) == ["5"]


def test_database_uji_bersama_dibuat_migrasi_dan_memiliki_kolom_batas_stok():
    """Skema tes dibuat dengan `alembic upgrade head` (conftest.skema_uji), bukan dari model: kolomnya harus ada dari migrasi.
    (Isi tabel `pengaturan` dikosongkan sebelum tiap tes oleh `db_bersih`, jadi baris awalnya diperiksa di tes migrasi di atas.)"""
    with SessionLocal() as db:
        kolom = {r[0]: r[1] for r in db.execute(text("SELECT column_name, is_nullable FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = 'produk_varian'")).all()}
    assert kolom.get("batas_stok") == "YES"  # ada, dan boleh NULL (NULL = pakai batas bawaan)
