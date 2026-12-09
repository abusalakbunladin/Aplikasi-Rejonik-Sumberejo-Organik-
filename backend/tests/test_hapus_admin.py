"""Tes tombol hapus admin untuk data yang sebelumnya tidak bisa dihapus: pemasok, penerimaan bahan baku, penggilingan,
pengemasan, dan penyesuaian stok. Fokusnya menjaga stok: apa yang dihapus tidak boleh membuat stok minus atau membuat
beras yang sudah dikemas kehilangan asal-usulnya."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.database import SessionLocal
from app.models import ProdukVarian
from app.schemas import INT_MAX

TELP = "081234567890"


def stok(varian_id):
    with SessionLocal() as db:
        return db.get(ProdukVarian, varian_id).stok


def atur_stok(varian_id, nilai):
    with SessionLocal() as db:
        db.get(ProdukVarian, varian_id).stok = nilai
        db.commit()


def buat_pemasok(klien, admin, nama="Pak Slamet"):
    r = klien.post("/pemasok", json={"nama": nama, "kontak": TELP}, headers=admin)
    assert r.status_code == 200, r.text
    return r.json()["id"]


def buat_penerimaan(klien, admin, produk_id, pemasok_id, berat=100, lolos=True):
    r = klien.post(
        "/penerimaan",
        json={"pemasok_id": pemasok_id, "produk_id": produk_id, "berat_kg": berat},
        headers=admin,
    )
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    if lolos:
        assert klien.patch(f"/penerimaan/{pid}/mutu", json={"status_mutu": "lolos"}, headers=admin).status_code == 200
    return pid


def buat_giling(klien, admin, penerimaan_id, masuk=100, hasil=70):
    r = klien.post(
        "/penggilingan",
        json={"penerimaan_id": penerimaan_id, "berat_masuk_kg": masuk, "berat_hasil_kg": hasil},
        headers=admin,
    )
    assert r.status_code == 200, r.text
    return r.json()["id"]


def buat_kemas(klien, admin, varian_id, pcs):
    r = klien.post("/pengemasan", json={"produk_varian_id": varian_id, "jumlah_pcs": pcs}, headers=admin)
    assert r.status_code == 200, r.text
    return r.json()["id"]


def sisa_giling(klien, admin, produk_id):
    baris = [h for h in klien.get("/hasil-giling", headers=admin).json() if h["produk_id"] == produk_id]
    return baris[0]["sisa_kg"] if baris else None


@pytest.fixture()
def rantai(klien, admin, varian):
    """Satu rantai produksi lengkap: pemasok -> penerimaan 100 kg -> giling 100 kg jadi 70 kg -> kemas 10 pcs (1 kg).
    Stok varian awal 50 jadi 60."""
    pemasok = buat_pemasok(klien, admin)
    penerimaan = buat_penerimaan(klien, admin, varian["produk_id"], pemasok)
    giling = buat_giling(klien, admin, penerimaan)
    kemas = buat_kemas(klien, admin, varian["id"], 10)
    assert stok(varian["id"]) == 60
    return {"pemasok": pemasok, "penerimaan": penerimaan, "giling": giling, "kemas": kemas}


# ---------- akses ----------
@pytest.mark.parametrize("alamat", ["/pemasok/1", "/penerimaan/1", "/penggilingan/1", "/pengemasan/1", "/penyesuaian-stok/1"])
def test_hapus_wajib_login(klien, alamat):
    assert klien.delete(alamat).status_code == 401


@pytest.mark.parametrize("alamat", ["/pemasok/999", "/penerimaan/999", "/penggilingan/999", "/pengemasan/999", "/penyesuaian-stok/999"])
def test_hapus_id_tidak_ada_404(klien, admin, alamat):
    assert klien.delete(alamat, headers=admin).status_code == 404


# ---------- pemasok ----------
def test_hapus_pemasok_tanpa_penerimaan(klien, admin):
    pid = buat_pemasok(klien, admin)
    r = klien.delete(f"/pemasok/{pid}", headers=admin)
    assert r.status_code == 200, r.text
    assert klien.get("/pemasok", headers=admin).json() == []


def test_hapus_pemasok_ditolak_bila_punya_penerimaan(klien, admin, varian):
    pemasok = buat_pemasok(klien, admin)
    buat_penerimaan(klien, admin, varian["produk_id"], pemasok, lolos=False)
    r = klien.delete(f"/pemasok/{pemasok}", headers=admin)
    assert r.status_code == 400 and "1 catatan penerimaan" in r.json()["detail"]
    assert len(klien.get("/pemasok", headers=admin).json()) == 1


# ---------- penyesuaian stok ----------
def test_hapus_penyesuaian_mengembalikan_stok(klien, admin, varian):
    r = klien.post("/penyesuaian-stok", json={"produk_varian_id": varian["id"], "jumlah": 5, "alasan": "rusak"}, headers=admin)
    assert r.status_code == 200, r.text
    assert stok(varian["id"]) == 45

    h = klien.delete(f"/penyesuaian-stok/{r.json()['id']}", headers=admin)
    assert h.status_code == 200, h.text
    assert h.json()["stok_dikembalikan"] == 5 and h.json()["stok_sekarang"] == 50
    assert stok(varian["id"]) == 50
    assert klien.get("/penyesuaian-stok", headers=admin).json() == []


def test_hapus_penyesuaian_tidak_boleh_melampaui_batas_angka(klien, admin, varian):
    r = klien.post("/penyesuaian-stok", json={"produk_varian_id": varian["id"], "jumlah": 5, "alasan": "rusak"}, headers=admin)
    atur_stok(varian["id"], INT_MAX - 2)
    h = klien.delete(f"/penyesuaian-stok/{r.json()['id']}", headers=admin)
    assert h.status_code == 400
    assert stok(varian["id"]) == INT_MAX - 2
    assert len(klien.get("/penyesuaian-stok", headers=admin).json()) == 1


# ---------- pengemasan ----------
def test_hapus_pengemasan_menarik_stok_dan_melepas_beras(klien, admin, varian, rantai):
    assert sisa_giling(klien, admin, varian["produk_id"]) == pytest.approx(60)

    r = klien.delete(f"/pengemasan/{rantai['kemas']}", headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["stok_ditarik"] == 10 and r.json()["stok_sekarang"] == 50
    assert stok(varian["id"]) == 50
    assert sisa_giling(klien, admin, varian["produk_id"]) == pytest.approx(70)
    assert klien.get("/pengemasan", headers=admin).json() == []


def test_hapus_pengemasan_ditolak_bila_stok_sudah_terpakai(klien, admin, varian, rantai):
    # Stok 60, lalu 55 pcs berkurang (terjual/rusak) -> sisa 5, padahal pengemasan ini menambah 10.
    assert klien.post("/penyesuaian-stok", json={"produk_varian_id": varian["id"], "jumlah": 55, "alasan": "hilang"}, headers=admin).status_code == 200
    assert stok(varian["id"]) == 5

    r = klien.delete(f"/pengemasan/{rantai['kemas']}", headers=admin)
    assert r.status_code == 409 and "stok tersedia 5 pcs" in r.json()["detail"]
    assert stok(varian["id"]) == 5
    assert len(klien.get("/pengemasan", headers=admin).json()) == 1


def test_hapus_pengemasan_tepat_sebesar_stok_diterima(klien, admin, varian, rantai):
    assert klien.post("/penyesuaian-stok", json={"produk_varian_id": varian["id"], "jumlah": 50, "alasan": "hilang"}, headers=admin).status_code == 200
    assert stok(varian["id"]) == 10
    assert klien.delete(f"/pengemasan/{rantai['kemas']}", headers=admin).status_code == 200
    assert stok(varian["id"]) == 0


# ---------- penggilingan ----------
def test_hapus_penggilingan_ditolak_bila_hasilnya_sudah_dikemas(klien, admin, varian, rantai):
    r = klien.delete(f"/penggilingan/{rantai['giling']}", headers=admin)
    assert r.status_code == 400 and "sudah dikemas" in r.json()["detail"]
    assert len(klien.get("/penggilingan", headers=admin).json()) == 1
    assert sisa_giling(klien, admin, varian["produk_id"]) == pytest.approx(60)


def test_hapus_penggilingan_setelah_pengemasan_dihapus(klien, admin, varian, rantai):
    assert klien.delete(f"/pengemasan/{rantai['kemas']}", headers=admin).status_code == 200
    r = klien.delete(f"/penggilingan/{rantai['giling']}", headers=admin)
    assert r.status_code == 200, r.text
    assert klien.get("/penggilingan", headers=admin).json() == []
    # Bahan baku kembali utuh dan bisa digiling lagi.
    penerimaan = klien.get("/penerimaan", headers=admin).json()[0]
    assert penerimaan["berat_sisa_kg"] == pytest.approx(100)
    buat_giling(klien, admin, rantai["penerimaan"], masuk=100, hasil=60)


def test_hapus_satu_dari_dua_penggilingan_yang_hasilnya_belum_dipakai(klien, admin, varian):
    pemasok = buat_pemasok(klien, admin)
    penerimaan = buat_penerimaan(klien, admin, varian["produk_id"], pemasok, berat=200)
    g1 = buat_giling(klien, admin, penerimaan, masuk=100, hasil=70)
    buat_giling(klien, admin, penerimaan, masuk=100, hasil=60)
    buat_kemas(klien, admin, varian["id"], 20)  # memakai 20 kg dari total 130 kg: sisa 110

    r = klien.delete(f"/penggilingan/{g1}", headers=admin)
    assert r.status_code == 200, r.text  # sisa 110 - 70 = 40, masih tidak minus
    assert sisa_giling(klien, admin, varian["produk_id"]) == pytest.approx(40)


# ---------- penerimaan ----------
def test_hapus_penerimaan_tanpa_penggilingan(klien, admin, varian):
    pemasok = buat_pemasok(klien, admin)
    pid = buat_penerimaan(klien, admin, varian["produk_id"], pemasok, lolos=False)
    r = klien.delete(f"/penerimaan/{pid}", headers=admin)
    assert r.status_code == 200 and r.json()["penggilingan_ikut_terhapus"] == 0
    assert klien.get("/penerimaan", headers=admin).json() == []


def test_hapus_penerimaan_ikut_menghapus_penggilingannya(klien, admin, varian):
    pemasok = buat_pemasok(klien, admin)
    pid = buat_penerimaan(klien, admin, varian["produk_id"], pemasok)
    buat_giling(klien, admin, pid, masuk=50, hasil=35)
    buat_giling(klien, admin, pid, masuk=50, hasil=35)

    r = klien.delete(f"/penerimaan/{pid}", headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["penggilingan_ikut_terhapus"] == 2
    assert klien.get("/penerimaan", headers=admin).json() == []
    assert klien.get("/penggilingan", headers=admin).json() == []


def test_hapus_penerimaan_ditolak_bila_hasil_gilingnya_sudah_dikemas(klien, admin, varian, rantai):
    r = klien.delete(f"/penerimaan/{rantai['penerimaan']}", headers=admin)
    assert r.status_code == 400 and "sudah dikemas" in r.json()["detail"]
    assert len(klien.get("/penerimaan", headers=admin).json()) == 1
    assert len(klien.get("/penggilingan", headers=admin).json()) == 1
    assert stok(varian["id"]) == 60


def test_hapus_penerimaan_lain_tetap_boleh_walau_produk_sama_sudah_dikemas(klien, admin, varian, rantai):
    # Penerimaan kedua (belum digiling) tidak berkaitan dengan beras yang sudah dikemas.
    kedua = buat_penerimaan(klien, admin, varian["produk_id"], rantai["pemasok"], berat=30, lolos=False)
    assert klien.delete(f"/penerimaan/{kedua}", headers=admin).status_code == 200
    assert len(klien.get("/penerimaan", headers=admin).json()) == 1


# ---------- semuanya bisa dibersihkan berurutan ----------
def test_seluruh_rantai_bisa_dihapus_dari_bawah_ke_atas(klien, admin, varian, rantai):
    assert klien.post("/penyesuaian-stok", json={"produk_varian_id": varian["id"], "jumlah": 3, "alasan": "rusak"}, headers=admin).status_code == 200

    # Selama masih ada isinya, induknya menolak dengan alasan yang jelas.
    assert klien.delete(f"/pemasok/{rantai['pemasok']}", headers=admin).status_code == 400
    assert klien.delete(f"/produk-varian/{varian['id']}", headers=admin).status_code == 400
    assert klien.delete(f"/produk/{varian['produk_id']}", headers=admin).status_code == 400

    for h in klien.get("/penyesuaian-stok", headers=admin).json():
        assert klien.delete(f"/penyesuaian-stok/{h['id']}", headers=admin).status_code == 200
    assert klien.delete(f"/pengemasan/{rantai['kemas']}", headers=admin).status_code == 200
    assert klien.delete(f"/penggilingan/{rantai['giling']}", headers=admin).status_code == 200
    assert klien.delete(f"/penerimaan/{rantai['penerimaan']}", headers=admin).status_code == 200
    assert klien.delete(f"/pemasok/{rantai['pemasok']}", headers=admin).status_code == 200

    # Stok kembali persis seperti sebelum rantai dibuat.
    assert stok(varian["id"]) == 50
    assert klien.delete(f"/produk-varian/{varian['id']}", headers=admin).status_code == 200
    assert klien.delete(f"/produk/{varian['produk_id']}", headers=admin).status_code == 200


# ---------- dua penghapusan bersamaan ----------
def test_hapus_pengemasan_bersamaan_hanya_menarik_stok_sekali(klien, admin, varian, rantai):
    def hapus(_):
        return klien.delete(f"/pengemasan/{rantai['kemas']}", headers=admin).status_code

    with ThreadPoolExecutor(max_workers=6) as kolam:
        kode = sorted(kolam.map(hapus, range(6)))

    assert kode == [200] + [404] * 5, kode
    assert stok(varian["id"]) == 50


def test_hapus_penyesuaian_bersamaan_hanya_mengembalikan_stok_sekali(klien, admin, varian):
    r = klien.post("/penyesuaian-stok", json={"produk_varian_id": varian["id"], "jumlah": 5, "alasan": "rusak"}, headers=admin)
    pid = r.json()["id"]

    def hapus(_):
        return klien.delete(f"/penyesuaian-stok/{pid}", headers=admin).status_code

    with ThreadPoolExecutor(max_workers=6) as kolam:
        kode = sorted(kolam.map(hapus, range(6)))

    assert kode == [200] + [404] * 5, kode
    assert stok(varian["id"]) == 50


def test_hapus_penggilingan_dan_pengemasan_bersamaan_tidak_membuat_sisa_minus(klien, admin, varian):
    """Penggilingan menghasilkan 70 kg. Menghapusnya dan mengemas 10 kg pada saat yang sama: tepat satu yang menang.
    Keadaan akhir yang mustahil: beras sudah dikemas padahal gilingannya terhapus (sisa minus)."""
    pemasok = buat_pemasok(klien, admin)
    penerimaan = buat_penerimaan(klien, admin, varian["produk_id"], pemasok)
    giling = buat_giling(klien, admin, penerimaan, masuk=100, hasil=70)

    def hapus_giling():
        return "hapus", klien.delete(f"/penggilingan/{giling}", headers=admin).status_code

    def kemas():
        return "kemas", klien.post("/pengemasan", json={"produk_varian_id": varian["id"], "jumlah_pcs": 10}, headers=admin).status_code

    with ThreadPoolExecutor(max_workers=2) as kolam:
        f_hapus, f_kemas = kolam.submit(hapus_giling), kolam.submit(kemas)
        hasil = dict([f_hapus.result(), f_kemas.result()])

    sisa = sisa_giling(klien, admin, varian["produk_id"])
    jumlah_giling = len(klien.get("/penggilingan", headers=admin).json())
    if hasil["hapus"] == 200:  # penghapusan menang: tidak ada gilingan, jadi pengemasan harus gagal
        assert hasil["kemas"] == 400, hasil
        assert jumlah_giling == 0 and sisa is None and stok(varian["id"]) == 50
    else:  # pengemasan menang: hasil giling sudah terpakai, jadi penghapusan harus ditolak
        assert (hasil["hapus"], hasil["kemas"]) == (400, 200), hasil
        assert jumlah_giling == 1 and sisa == pytest.approx(60) and stok(varian["id"]) == 60


# ---------- penghapusan bertingkat varian ----------
def test_analisis_hapus_varian_menampilkan_relasi(klien, admin, varian, rantai):
    r = klien.get(f"/produk-varian/analisis-hapus?ids={varian['id']}", headers=admin)
    assert r.status_code == 200, r.text
    data = r.json()["varian"][0]
    assert data["pengemasan"]["jumlah_data"] == 1
    assert data["pengemasan"]["jumlah_pcs"] == 10
    assert data["stok"] == 60


def test_hapus_massal_varian_membutuhkan_izin_selisih_stok(klien, admin, varian, rantai):
    # Catatan pengemasan menambah 10 pcs, tetapi stok tinggal 8 karena dua pcs telah dikurangi.
    assert klien.post("/penyesuaian-stok", json={"produk_varian_id": varian["id"], "jumlah": 52, "alasan": "hilang"}, headers=admin).status_code == 200
    payload = {
        "ids": [varian["id"]], "hapus_pengemasan": True, "hapus_pesanan": True,
        "hapus_penyesuaian_stok": True, "termasuk_dikonfirmasi": False,
        "paksa_selisih_stok": False,
    }
    r = klien.post("/produk-varian/hapus-massal", json=payload, headers=admin)
    assert r.status_code == 409 and "selisih 2 pcs" in r.json()["detail"]
    assert klien.get("/produk-varian", headers=admin).json()[0]["id"] == varian["id"]
    assert len(klien.get("/pengemasan", headers=admin).json()) == 1

    payload["paksa_selisih_stok"] = True
    r = klien.post("/produk-varian/hapus-massal", json=payload, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["varian_terhapus"] == 1
    assert r.json()["pengemasan_terhapus"] == 1
    assert r.json()["total_selisih_tidak_tersedia"] == 2
    assert klien.get("/produk-varian", headers=admin).json() == []
    assert klien.get("/pengemasan", headers=admin).json() == []
    assert klien.get("/penyesuaian-stok", headers=admin).json() == []


def test_hapus_massal_varian_mengembalikan_stok_pesanan_menunggu(klien, admin, varian, rantai):
    r = klien.post("/order", json={
        "nama_pembeli": "Pembeli Uji", "no_telepon": TELP, "items": [{"produk_varian_id": varian["id"], "jumlah": 2}],
    })
    assert r.status_code == 200, r.text
    assert stok(varian["id"]) == 58
    payload = {
        "ids": [varian["id"]], "hapus_pengemasan": True, "hapus_pesanan": True,
        "hapus_penyesuaian_stok": True, "paksa_selisih_stok": False,
    }
    h = klien.post("/produk-varian/hapus-massal", json=payload, headers=admin)
    assert h.status_code == 200, h.text
    assert h.json()["baris_pesanan_terhapus"] == 1
    assert h.json()["pesanan_kosong_terhapus"] == 1
    assert h.json()["per_varian"][0]["stok_dikembalikan_dari_pesanan_menunggu"] == 2
    assert h.json()["total_selisih_tidak_tersedia"] == 0


def test_hapus_pengemasan_massal_dengan_selisih_tidak_membuat_stok_minus(klien, admin, varian, rantai):
    assert klien.post("/penyesuaian-stok", json={"produk_varian_id": varian["id"], "jumlah": 52, "alasan": "hilang"}, headers=admin).status_code == 200
    payload = {"ids": [rantai["kemas"]], "paksa_selisih_stok": True}
    h = klien.post("/pengemasan/hapus-massal", json=payload, headers=admin)
    assert h.status_code == 200, h.text
    assert h.json()["total_selisih_tidak_tersedia"] == 2
    assert stok(varian["id"]) == 0
    assert klien.get("/pengemasan", headers=admin).json() == []
