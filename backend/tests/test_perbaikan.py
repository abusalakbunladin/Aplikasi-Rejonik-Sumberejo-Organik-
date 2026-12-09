"""Tes untuk perbaikan v1.1.1: presisi berat (Double), urutan kunci saat menolak pesanan, batas rendemen inklusif,
validasi SECRET_KEY di production, pembulatan keluaran, dan urutan baris yang pasti."""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from sqlalchemy import Double, event

from app.database import SessionLocal, engine
from app.models import Order, OrderItem, Pemasok, Penggilingan, PenerimaanBahanBaku, ProdukVarian
from app.routers.produksi import fmt_kg

from tests.test_gabungan import badan_order, stok

BACKEND = Path(__file__).resolve().parents[1]


# ---------- bantu ----------
def buat_varian(produk_id, berat, harga=10000, stok_awal=100):
    with SessionLocal() as db:
        v = ProdukVarian(produk_id=produk_id, berat=berat, harga=harga, stok=stok_awal)
        db.add(v)
        db.commit()
        return v.id


def siapkan_bahan(klien, admin, produk_id, berat_kg):
    with SessionLocal() as db:
        p = Pemasok(nama="Tani Makmur", kontak="0812")
        db.add(p)
        db.commit()
        pemasok_id = p.id
    r = klien.post("/penerimaan", json={"pemasok_id": pemasok_id, "produk_id": produk_id, "berat_kg": berat_kg}, headers=admin)
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    r = klien.patch(f"/penerimaan/{pid}/mutu", json={"status_mutu": "lolos"}, headers=admin)
    assert r.status_code == 200, r.text
    return pid


def giling(klien, admin, penerimaan_id, masuk, hasil):
    return klien.post("/penggilingan", json={"penerimaan_id": penerimaan_id, "berat_masuk_kg": masuk, "berat_hasil_kg": hasil}, headers=admin)


# ---------- 1. presisi berat ----------
def test_kolom_berat_memakai_double():
    for model, kolom in [(ProdukVarian, "berat"), (PenerimaanBahanBaku, "berat_kg"), (Penggilingan, "berat_masuk_kg"), (Penggilingan, "berat_hasil_kg")]:
        assert isinstance(model.__table__.c[kolom].type, Double), f"{model.__name__}.{kolom} harus Double"


def test_migrasi_presisi_ganda_mengubah_empat_kolom():
    isi = (BACKEND / "alembic/versions/7a3c9e1b5d28_berat_kg_presisi_ganda.py").read_text()
    for kolom in ("berat", "berat_kg", "berat_masuk_kg", "berat_hasil_kg"):
        assert f'"{kolom}"' in isi
    assert "def downgrade" in isi and "sa.Double()" in isi


def test_berat_besar_tidak_terpotong(klien, admin, varian):
    pid = siapkan_bahan(klien, admin, varian["produk_id"], 12345.67)
    r = klien.get("/penerimaan", headers=admin)
    assert r.json()[0]["berat_kg"] == 12345.67
    assert r.json()[0]["id"] == pid


def test_kemas_dua_kali_500_pcs_dari_giling_2200_kg(klien, admin, varian):
    pid = siapkan_bahan(klien, admin, varian["produk_id"], 3000)
    assert giling(klien, admin, pid, 3000, 2200).status_code == 200
    v = buat_varian(varian["produk_id"], 2.2)
    for _ in range(2):
        r = klien.post("/pengemasan", json={"produk_varian_id": v, "jumlah_pcs": 500}, headers=admin)
        assert r.status_code == 200, r.text
    r = klien.post("/pengemasan", json={"produk_varian_id": v, "jumlah_pcs": 1}, headers=admin)
    assert r.status_code == 400  # 2200 kg habis


# ---------- 2. menolak pesanan ----------
def test_tolak_pesanan_mengunci_varian_urut_id_dan_mengembalikan_stok(klien, admin, varian):
    v2 = buat_varian(varian["produk_id"], 5.0, stok_awal=20)
    # item sengaja ditulis dari id besar ke kecil
    r = klien.post("/order", json=badan_order(varian["id"], 3, items=[{"produk_varian_id": v2, "jumlah": 4}, {"produk_varian_id": varian["id"], "jumlah": 3}]))
    assert r.status_code == 200, r.text
    assert stok(varian["id"]) == 47 and stok(v2) == 16

    sql = []

    def rekam(conn, cursor, statement, *a):
        sql.append(statement)

    event.listen(engine, "before_cursor_execute", rekam)
    try:
        h = klien.patch(f"/order/{r.json()['id']}/konfirmasi", json={"status_konfirmasi": "ditolak", "ongkir": 0}, headers=admin)
    finally:
        event.remove(engine, "before_cursor_execute", rekam)
    assert h.status_code == 200, h.text
    assert stok(varian["id"]) == 50 and stok(v2) == 20
    kunci = [s for s in sql if "FROM produk_varian" in s and "IN (" in s]
    # semua varian dikunci dalam SATU kueri, urut id, dengan kunci baris sungguhan (MySQL InnoDB)
    assert len(kunci) == 1 and "ORDER BY produk_varian.id" in kunci[0] and kunci[0].rstrip().endswith("FOR UPDATE")


def test_tolak_pesanan_serentak_tidak_deadlock_dan_stok_semuanya_kembali(klien, admin, varian):
    """Dulu: dari 240 penolakan serentak 89 gagal HTTP 500 (deadlock MySQL) dan stoknya tidak kembali. Pesanan dengan
    urutan item berlawanan (A,B) dan (B,A) dikunci satu per satu menurut urutan item sehingga saling menunggu."""
    v_a = varian["id"]
    v_b = buat_varian(varian["produk_id"], 5.0, stok_awal=0)
    jumlah_pesanan = 160
    with SessionLocal() as db:
        id_pesanan = []
        for n in range(jumlah_pesanan):
            urutan = (v_a, v_b) if n % 2 == 0 else (v_b, v_a)
            pesanan = Order(nama_pembeli="Budi", no_telepon="081234567890", metode="ambil", total=2000)
            db.add(pesanan)
            db.flush()
            for v in urutan:
                db.add(OrderItem(order_id=pesanan.id, produk_varian_id=v, jumlah=1, harga_saat_itu=1000))
            id_pesanan.append(pesanan.id)
        db.commit()
    awal_a, awal_b = stok(v_a), stok(v_b)

    def tolak(id_order):
        return klien.patch(f"/order/{id_order}/konfirmasi", json={"status_konfirmasi": "ditolak", "ongkir": 0}, headers=admin).status_code

    with ThreadPoolExecutor(max_workers=24) as kolam:
        kode = list(kolam.map(tolak, id_pesanan))

    assert kode.count(200) == jumlah_pesanan, f"gagal: {[k for k in kode if k != 200]}"
    assert stok(v_a) == awal_a + jumlah_pesanan and stok(v_b) == awal_b + jumlah_pesanan
    with SessionLocal() as db:
        assert db.query(Order).filter(Order.status_konfirmasi == "ditolak").count() == jumlah_pesanan


# ---------- 3. rendemen inklusif ----------
@pytest.mark.parametrize("masuk,hasil", [(1.4, 1.12), (2.0, 1.6), (3.0, 2.4), (1.4, 0.63), (2.2, 0.99), (4.0, 1.8)])
def test_rendemen_tepat_di_batas_diterima(klien, admin, varian, masuk, hasil):
    pid = siapkan_bahan(klien, admin, varian["produk_id"], 100)
    r = giling(klien, admin, pid, masuk, hasil)
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("masuk,hasil", [(1.4, 1.13), (10, 8.01), (10, 4.49), (1.4, 0.62)])
def test_rendemen_di_luar_batas_tetap_ditolak(klien, admin, varian, masuk, hasil):
    pid = siapkan_bahan(klien, admin, varian["produk_id"], 100)
    assert giling(klien, admin, pid, masuk, hasil).status_code == 400


# ---------- 4. SECRET_KEY ----------
def _impor_security(**env):
    e = {k: v for k, v in os.environ.items() if k not in ("SECRET_KEY", "APP_ENV")}
    e.update(REJONIK_TANPA_DOTENV="1", DATABASE_URL=os.environ["DATABASE_URL"], **env)
    return subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, '.'); import app.security"], cwd=BACKEND, env=e, capture_output=True, text=True)


def test_secret_key_pendek_ditolak_di_production():
    r = _impor_security(APP_ENV="production", SECRET_KEY="a" * 31)
    assert r.returncode != 0 and "terlalu pendek" in r.stderr


def test_secret_key_kuat_diterima_di_production_dan_pendek_di_development():
    assert _impor_security(APP_ENV="production", SECRET_KEY="a" * 32).returncode == 0
    assert _impor_security(APP_ENV="development", SECRET_KEY="pendek").returncode == 0


# ---------- 5. pembulatan keluaran ----------
def test_respons_tanpa_ekor_float(klien, admin, varian):
    pid = siapkan_bahan(klien, admin, varian["produk_id"], 10)
    assert giling(klien, admin, pid, 0.1, 0.08).status_code == 200
    assert giling(klien, admin, pid, 0.2, 0.16).status_code == 200
    r = klien.get("/penerimaan", headers=admin)
    assert r.json()[0]["berat_sudah_digiling"] == 0.3
    assert "0000000000" not in r.text and "9999999999" not in r.text


def test_pesan_galat_tanpa_ekor_float(klien, admin, varian):
    pid = siapkan_bahan(klien, admin, varian["produk_id"], 100)
    assert giling(klien, admin, pid, 0.3, 0.24).status_code == 200
    v = buat_varian(varian["produk_id"], 0.1)
    r = klien.post("/pengemasan", json={"produk_varian_id": v, "jumlah_pcs": 3}, headers=admin)
    assert r.status_code == 400
    assert "0000000" not in r.json()["detail"] and "9999999" not in r.json()["detail"]


def test_fmt_kg():
    assert fmt_kg(1099.99999999999) == "1100"
    assert fmt_kg(0.30000000000000004) == "0.3"
    assert fmt_kg(12345.67) == "12345.67"
    assert fmt_kg(0) == "0"


# ---------- 6. urutan pasti ----------
def test_laporan_penjualan_berurutan(klien, admin, varian):
    v_besar = buat_varian(varian["produk_id"], 5.0)
    for vid in (v_besar, varian["id"]):
        o = klien.post("/order", json=badan_order(vid, 1, metode="ambil")).json()
        klien.patch(f"/order/{o['id']}/konfirmasi", json={"status_konfirmasi": "dikonfirmasi", "ongkir": 0}, headers=admin)
        klien.patch(f"/order/{o['id']}/pembayaran", json={"status_pembayaran": "dikonfirmasi"}, headers=admin)  # baru dihitung setelah dibayar
    berat = [x["berat"] for x in klien.get("/laporan/penjualan", headers=admin).json()]
    assert berat == sorted(berat) and len(berat) == 2


def test_laporan_stok_rendah_berurutan(klien, admin, varian):
    buat_varian(varian["produk_id"], 2.0, stok_awal=0)
    buat_varian(varian["produk_id"], 3.0, stok_awal=3)
    buat_varian(varian["produk_id"], 4.0, stok_awal=1)
    stoks = [x["stok"] for x in klien.get("/laporan/stok-rendah?batas=5", headers=admin).json()]
    assert stoks == [0, 1, 3]


def test_daftar_varian_dan_order_berurutan(klien, admin, varian):
    buat_varian(varian["produk_id"], 0.5)
    buat_varian(varian["produk_id"], 2.5)
    p = klien.get("/produk").json()[0]
    assert [v["berat"] for v in p["varian"]] == [0.5, 1.0, 2.5]
    assert [v["berat"] for v in klien.get(f"/produk-varian?produk_id={p['id']}").json()] == [0.5, 1.0, 2.5]
    id_order = [klien.post("/order", json=badan_order(varian["id"], 1)).json()["id"] for _ in range(3)]
    assert [o["id"] for o in klien.get("/order", headers=admin).json()] == sorted(id_order, reverse=True)
