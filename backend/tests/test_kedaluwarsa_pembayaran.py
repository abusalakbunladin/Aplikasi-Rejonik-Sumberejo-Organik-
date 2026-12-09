"""P12 (tahap 5c): kedaluwarsa pesanan yang MENUNGGU PEMBAYARAN (alamat sudah disetujui, belum dibayar) dan daftar
"perlu diingatkan" untuk admin.

Yang diuji: batas dihitung sejak ALAMAT DISETUJUI (bukan sejak dibuat) dan tegas di batasnya; stok kembali tepat sekali
(dua panggilan, dua utas, dan balapan melawan verifikasi pembayaran); pesanan yang sudah dibayar atau di tahap lain tidak
tersentuh; pesanan lama tanpa catatan persetujuan tidak dikedaluwarsakan tetapi ditandai untuk ditinjau; kegagalan menulis
riwayat membatalkan seluruh perubahannya; pengaturan .env (bawaan 48 dan 24 jam, nilai tak masuk akal ditolak); perintah sekali jalan
menjalankan kedua tahap; dan endpoint GET /order/perlu-diingatkan beserta teks WhatsApp-nya.

Semua tes berjalan di MySQL uji (lihat conftest.py dan README-TES.md). Waktu dibekukan lewat `bekukan`. Helper dipakai ulang
dari test_buku_penjualan.py dan test_riwayat.py.
"""
import logging
import threading
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import kedaluwarsa, riwayat
from app.database import SessionLocal
from app.kedaluwarsa import batalkan_order_kedaluwarsa, batalkan_pembayaran_kedaluwarsa
from app.main import app
from app.models import Order, ProdukVarian, RiwayatStatusOrder
from tests.test_buku_penjualan import bayar, bekukan, buku, pesan, pesanan_terverifikasi, setujui_alamat, stok
from tests.test_riwayat import jejak, semua_status, tolak_alamat

AWAL_STOK = 50


# ---------------------------------------------------------------- bantu
def _jejak_kedaluwarsa_pembayaran():
    """Jejak riwayat pesanan yang dibuat, disetujui alamatnya oleh `admin`, lalu dikedaluwarsakan pada tahap pembayaran."""
    return [
        (None, "menunggu_alamat", "pembeli"),
        ("menunggu_alamat", "menunggu_pembayaran", "admin"),
        ("menunggu_pembayaran", "kedaluwarsa", "sistem"),
    ]


def tahap(klien, admin, nomor):
    r = klien.get("/order", headers=admin)
    assert r.status_code == 200, r.text
    return next(o["tahap"] for o in r.json() if o["id"] == nomor)


def pesanan_disetujui(klien, admin, monkeypatch, varian_id, jumlah=2, ongkir=5000, dibuat=(2026, 11, 10, 3), disetujui=None, **ubah):
    """Pesanan dibuat pada waktu `dibuat` lalu alamatnya disetujui pada `disetujui` (bawaan: saat yang sama)."""
    bekukan(monkeypatch, *dibuat)
    o = pesan(klien, varian_id, jumlah, **ubah)
    if disetujui is not None:
        bekukan(monkeypatch, *disetujui)
    setujui_alamat(klien, admin, o["id"], ongkir)
    return o


def hapus_riwayat_mentah(nomor, hanya_persetujuan=False):
    """Hapus baris riwayat lewat SQL mentah (penjaga ORM tidak berlaku) untuk meniru pesanan yang sudah berjalan sebelum
    riwayat ada (P2). `hanya_persetujuan=False` = pesanan tanpa satu pun baris riwayat."""
    sql = "DELETE FROM riwayat_status_order WHERE nomor_order = :n"
    if hanya_persetujuan:
        sql += " AND ke_tahap = 'menunggu_pembayaran'"
    with SessionLocal() as db:
        db.execute(text(sql), {"n": nomor})
        db.commit()


def klien_baru():
    """Klien terpisah per utas (klien bersama tidak dirancang untuk dipakai serentak)."""
    return TestClient(app, base_url="http://testserver/api")


def daftar_pengingat(klien, admin):
    r = klien.get("/order/perlu-diingatkan", headers=admin)
    assert r.status_code == 200, r.text
    return r.json()


def pecah_wa(link):
    """(nomor tujuan, teks pesan) dari tautan wa.me."""
    u = urlparse(link)
    assert u.scheme == "https" and u.netloc == "wa.me", link
    return u.path.strip("/"), parse_qs(u.query)["text"][0]


# ---------------------------------------------------------------- 1. kedaluwarsa dan stok kembali
def test_pesanan_menunggu_pembayaran_kedaluwarsa_dan_stok_kembali(klien, varian, admin, monkeypatch):
    """Dibuat 10 Nov 03.00 UTC, alamat disetujui 10 Nov 08.00 UTC. Batas 48 jam dihitung sejak PERSETUJUAN (12 Nov 08.00)."""
    o = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 2, dibuat=(2026, 11, 10, 3), disetujui=(2026, 11, 10, 8))
    assert stok(varian["id"]) == AWAL_STOK - 2  # stok ditahan sejak pesanan dibuat
    assert tahap(klien, admin, o["id"]) == "menunggu_pembayaran"

    # 48 jam sejak DIBUAT sudah lewat (12 Nov 03.00:01), tetapi belum 48 jam sejak disetujui: belum kedaluwarsa.
    bekukan(monkeypatch, 2026, 11, 12, 3, 0, 1)
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 0
    # 47 jam 59 menit 59 detik sejak disetujui: belum.
    bekukan(monkeypatch, 2026, 11, 12, 7, 59, 59)
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 0
    # TEPAT 48 jam sejak disetujui: masih berlaku (batasnya "lebih dari 48 jam", sama dengan tahap menunggu alamat).
    bekukan(monkeypatch, 2026, 11, 12, 8, 0, 0)
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 0
    assert stok(varian["id"]) == AWAL_STOK - 2
    assert tahap(klien, admin, o["id"]) == "menunggu_pembayaran"
    assert jejak(o["id"]) == _jejak_kedaluwarsa_pembayaran()[:2]

    # Satu detik lewat batas: kedaluwarsa, stok kembali, riwayat bertambah satu baris oleh "sistem" pada waktu itu.
    bekukan(monkeypatch, 2026, 11, 12, 8, 0, 1)
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 1
    assert stok(varian["id"]) == AWAL_STOK
    assert tahap(klien, admin, o["id"]) == "kedaluwarsa"
    assert jejak(o["id"]) == _jejak_kedaluwarsa_pembayaran()
    with SessionLocal() as db:
        baris = db.query(RiwayatStatusOrder).filter_by(nomor_order=o["id"]).order_by(RiwayatStatusOrder.id).all()
        assert baris[-1].waktu.isoformat() == "2026-11-12T08:00:01"
    assert buku() == []  # belum pernah menjadi penjualan


def test_kedaluwarsa_pembayaran_juga_untuk_ambil_di_tempat(klien, varian, admin, monkeypatch):
    o = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 3, ongkir=0, metode="ambil")
    assert stok(varian["id"]) == AWAL_STOK - 3
    bekukan(monkeypatch, 2026, 11, 12, 3, 0, 1)
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 1
    assert stok(varian["id"]) == AWAL_STOK
    assert tahap(klien, admin, o["id"]) == "kedaluwarsa"


def test_hanya_pesanan_yang_melewati_batas_dikedaluwarsakan(klien, varian, admin, monkeypatch):
    lama = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 1, dibuat=(2026, 11, 10, 0))
    tengah = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 2, dibuat=(2026, 11, 11, 0))
    baru = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 4, dibuat=(2026, 11, 12, 0))
    assert stok(varian["id"]) == AWAL_STOK - 7

    bekukan(monkeypatch, 2026, 11, 12, 12)  # lama: 60 jam, tengah: 36 jam, baru: 12 jam
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 1
    assert [tahap(klien, admin, x["id"]) for x in (lama, tengah, baru)] == ["kedaluwarsa", "menunggu_pembayaran", "menunggu_pembayaran"]
    assert stok(varian["id"]) == AWAL_STOK - 6  # hanya 1 pcs milik pesanan lama yang kembali


def test_beberapa_item_dan_varian_semuanya_kembali(klien, varian, admin, monkeypatch):
    with SessionLocal() as db:
        v2 = ProdukVarian(produk_id=varian["produk_id"], berat=5.0, harga=160000, stok=20)
        db.add(v2)
        db.commit()
        id2 = v2.id
    bekukan(monkeypatch, 2026, 11, 10, 3)
    r = klien.post(
        "/order",
        json=dict(
            nama_pembeli="Budi", no_telepon="081234567890", metode="ambil",
            items=[{"produk_varian_id": varian["id"], "jumlah": 3}, {"produk_varian_id": id2, "jumlah": 4}],
        ),
    )
    assert r.status_code == 200, r.text
    nomor = r.json()["id"]
    setujui_alamat(klien, admin, nomor, 0)
    assert (stok(varian["id"]), stok(id2)) == (AWAL_STOK - 3, 20 - 4)
    bekukan(monkeypatch, 2026, 11, 12, 3, 0, 1)
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 1
    assert (stok(varian["id"]), stok(id2)) == (AWAL_STOK, 20)


# ---------------------------------------------------------------- 2. stok tidak kembali dua kali
def test_stok_tidak_kembali_dua_kali_panggilan_kedua_tidak_menemukan_apa_apa(klien, varian, admin, monkeypatch):
    o = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 5)
    bekukan(monkeypatch, 2026, 11, 13)
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 1
    assert stok(varian["id"]) == AWAL_STOK
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 0
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 0
    assert stok(varian["id"]) == AWAL_STOK  # tidak melebihi stok awal
    assert jejak(o["id"]) == _jejak_kedaluwarsa_pembayaran()  # tepat satu baris kedaluwarsa


def test_dua_pemeriksaan_serentak_mengembalikan_stok_tepat_sekali_per_pesanan(klien, varian, admin, monkeypatch):
    """Dua pemeriksaan kedaluwarsa serentak: dua utas yang berebut pesanan sama hanya boleh mengembalikan stok dan menulis
    riwayat sekali per pesanan."""
    nomor = [pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 2)["id"] for _ in range(6)]
    assert stok(varian["id"]) == AWAL_STOK - 12
    bekukan(monkeypatch, 2026, 11, 13)
    gerbang = threading.Barrier(2)

    def jalankan():
        gerbang.wait()
        return batalkan_pembayaran_kedaluwarsa(jam=48)

    with ThreadPoolExecutor(2) as kolam:
        hasil = [f.result() for f in [kolam.submit(jalankan), kolam.submit(jalankan)]]
    assert sum(hasil) == 6  # tiap pesanan diproses tepat satu eksekusi
    assert stok(varian["id"]) == AWAL_STOK
    for n in nomor:
        assert jejak(n) == _jejak_kedaluwarsa_pembayaran()


def test_kedaluwarsa_berebut_dengan_verifikasi_pembayaran_tiap_pesanan_berakhir_di_satu_keadaan(klien, varian, admin, monkeypatch):
    """Admin menekan Konfirmasi pembayaran tepat saat loop mengedaluwarsakan pesanan yang sama. Salah satu menang, dan
    keadaannya konsisten: terbayar (stok tetap ditahan, satu baris buku, tanpa baris kedaluwarsa) ATAU kedaluwarsa (stok
    kembali, pembayaran dijawab 409, tanpa baris buku). Tidak pernah keduanya, tidak pernah stok ganda."""
    nomor = [pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 1)["id"] for _ in range(8)]
    bekukan(monkeypatch, 2026, 11, 13)
    gerbang = threading.Barrier(2)

    def kedaluwarsakan():
        gerbang.wait()
        return batalkan_pembayaran_kedaluwarsa(jam=48)

    def bayari():
        gerbang.wait()
        k = klien_baru()
        return {n: bayar(k, admin, n).status_code for n in nomor}

    with ThreadPoolExecutor(2) as kolam:
        f_exp, f_bayar = kolam.submit(kedaluwarsakan), kolam.submit(bayari)
        jumlah_kedaluwarsa, kode = f_exp.result(), f_bayar.result()

    assert set(kode.values()) <= {200, 409}, kode  # tidak ada 500 (deadlock) dari balapan
    terbayar = [n for n in nomor if kode[n] == 200]
    kedaluwarsa_n = [n for n in nomor if kode[n] == 409]
    assert len(terbayar) + len(kedaluwarsa_n) == 8
    assert jumlah_kedaluwarsa == len(kedaluwarsa_n)

    penjualan = [b["nomor_order"] for b in buku() if b["jenis"] == "penjualan"]
    assert sorted(penjualan) == sorted(terbayar)
    for n in terbayar:
        assert tahap(klien, admin, n) == "dikonfirmasi"
        assert [x for x in jejak(n) if x[1] == "kedaluwarsa"] == []
    for n in kedaluwarsa_n:
        assert tahap(klien, admin, n) == "kedaluwarsa"
        assert jejak(n) == _jejak_kedaluwarsa_pembayaran()
    assert stok(varian["id"]) == AWAL_STOK - len(terbayar)  # tiap pesanan 1 pcs: hanya yang terbayar masih menahan stok


# ---------------------------------------------------------------- 3. yang tidak boleh tersentuh
def test_pesanan_terbayar_tidak_terpengaruh(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 10, 3)
    o = pesanan_terverifikasi(klien, admin, varian["id"], jumlah=3, ongkir=15000)
    stok_sebelum, buku_sebelum, jejak_sebelum = stok(varian["id"]), buku(), jejak(o["id"])
    assert stok_sebelum == AWAL_STOK - 3

    bekukan(monkeypatch, 2026, 12, 25)  # jauh melewati batas
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 0
    assert batalkan_pembayaran_kedaluwarsa(jam=-0.01) == 0  # bahkan dengan batas yang mustahil
    assert batalkan_order_kedaluwarsa(jam=-0.01) == 0
    assert tahap(klien, admin, o["id"]) == "dikonfirmasi"
    assert stok(varian["id"]) == stok_sebelum
    assert buku() == buku_sebelum
    assert jejak(o["id"]) == jejak_sebelum
    with SessionLocal() as db:
        order = db.get(Order, o["id"])
        assert (order.status_konfirmasi, order.status_pembayaran) == ("dikonfirmasi", "dikonfirmasi")


def test_tahap_lain_tidak_tersentuh_oleh_kedaluwarsa_pembayaran(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 10, 3)
    menunggu_alamat = pesan(klien, varian["id"], 1)
    alamat_ditolak = pesan(klien, varian["id"], 1)
    tolak_alamat(klien, admin, alamat_ditolak["id"])
    bayar_ditolak = pesan(klien, varian["id"], 1)
    setujui_alamat(klien, admin, bayar_ditolak["id"], 0)
    assert bayar(klien, admin, bayar_ditolak["id"], "ditolak").status_code == 200
    dibatalkan_penjualan = pesanan_terverifikasi(klien, admin, varian["id"], 1)
    assert klien.post(
        f"/order/{dibatalkan_penjualan['id']}/batalkan-penjualan", json={"alasan_kode": "barang_rusak", "kembalikan_stok": True}, headers=admin
    ).status_code == 200
    dibatalkan_pembeli = pesan(klien, varian["id"], 1)
    r = klien.post(f"/order/lacak/{dibatalkan_pembeli['id']}/batal", headers={"X-Token-Lacak": dibatalkan_pembeli["token_lacak"]})
    assert r.status_code == 200

    sebelum = ([tahap(klien, admin, x["id"]) for x in (menunggu_alamat, alamat_ditolak, bayar_ditolak, dibatalkan_penjualan, dibatalkan_pembeli)], stok(varian["id"]), semua_status())
    assert sebelum[0] == ["menunggu_alamat", "ditolak", "ditolak", "dibatalkan", "dibatalkan"]

    bekukan(monkeypatch, 2026, 12, 25)
    assert batalkan_pembayaran_kedaluwarsa(jam=-0.01) == 0
    assert ([tahap(klien, admin, x["id"]) for x in (menunggu_alamat, alamat_ditolak, bayar_ditolak, dibatalkan_penjualan, dibatalkan_pembeli)], stok(varian["id"]), semua_status()) == sebelum


def test_kedaluwarsa_tahap_alamat_tidak_menyentuh_pesanan_yang_sudah_disetujui(klien, varian, admin, monkeypatch):
    """Fungsi lama (tahap menunggu alamat, ORDER_KEDALUWARSA_JAM) tetap hanya untuk tahapnya: batas 24 jam sejak dibuat
    tidak boleh mengedaluwarsakan pesanan yang menunggu pembayaran (batasnya 48 jam sejak disetujui)."""
    o = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 2)
    bekukan(monkeypatch, 2026, 11, 20)
    assert batalkan_order_kedaluwarsa(jam=24) == 0
    assert tahap(klien, admin, o["id"]) == "menunggu_pembayaran"
    assert stok(varian["id"]) == AWAL_STOK - 2


def test_batas_pembayaran_terpisah_dari_batas_alamat(klien, varian, admin, monkeypatch):
    o = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 1)
    bekukan(monkeypatch, 2026, 11, 11, 4)  # 25 jam sejak disetujui
    monkeypatch.setenv("ORDER_KEDALUWARSA_JAM", "1")  # batas tahap alamat diperketat: tidak boleh berpengaruh
    assert batalkan_pembayaran_kedaluwarsa() == 0
    monkeypatch.setenv("ORDER_KEDALUWARSA_PEMBAYARAN_JAM", "12")
    assert batalkan_pembayaran_kedaluwarsa() == 1
    assert tahap(klien, admin, o["id"]) == "kedaluwarsa"


# ---------------------------------------------------------------- 4. pesanan lama tanpa catatan persetujuan
def test_pesanan_lama_tanpa_catatan_persetujuan_tidak_dikedaluwarsakan_dan_ditandai_ditinjau(klien, varian, admin, monkeypatch):
    """Pesanan yang sudah berjalan sebelum riwayat ada: alamat disetujui, belum dibayar, tidak punya baris riwayat apa pun.
    Keputusan: tidak dikedaluwarsakan otomatis (waktu persetujuannya tidak diketahui), ditandai `perlu_ditinjau`."""
    o = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 2, dibuat=(2026, 11, 1, 3))
    hapus_riwayat_mentah(o["id"])
    assert jejak(o["id"]) == []

    bekukan(monkeypatch, 2027, 3, 1)  # berbulan-bulan kemudian
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 0
    assert batalkan_pembayaran_kedaluwarsa(jam=-0.01) == 0
    assert tahap(klien, admin, o["id"]) == "menunggu_pembayaran"
    assert stok(varian["id"]) == AWAL_STOK - 2
    assert jejak(o["id"]) == []  # tidak ada riwayat karangan

    j = daftar_pengingat(klien, admin)
    assert [x["id"] for x in j["daftar"]] == [o["id"]]
    item = j["daftar"][0]
    assert item["perlu_ditinjau"] is True and item["disetujui_pada"] is None and item["batas_bayar"] is None
    # Dihitung sejak pesanan DIBUAT (batas atas waktu menunggu yang sebenarnya), karena persetujuannya tidak tercatat.
    assert item["jam_menunggu"] == int((datetime(2027, 3, 1) - datetime(2026, 11, 1, 3)).total_seconds() // 3600)
    _, teks = pecah_wa(item["wa_link"])
    assert f"#{o['id']}" in teks and "dibatalkan otomatis" not in teks  # tanpa janji batas waktu yang tidak pasti

    # Admin menolak pembayarannya: stok kembali dan pesanan hilang dari daftar.
    assert bayar(klien, admin, o["id"], "ditolak").status_code == 200
    assert stok(varian["id"]) == AWAL_STOK
    assert daftar_pengingat(klien, admin)["daftar"] == []


def test_pesanan_lama_yang_baru_dibuat_belum_masuk_daftar_ditinjau(klien, varian, admin, monkeypatch):
    """Tanpa catatan persetujuan, waktu menunggu paling lama = sejak dibuat. Dibuat 10 jam lalu = pasti belum 24 jam."""
    o = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 1, dibuat=(2026, 11, 10, 3))
    hapus_riwayat_mentah(o["id"])
    bekukan(monkeypatch, 2026, 11, 10, 13)
    assert daftar_pengingat(klien, admin)["daftar"] == []
    bekukan(monkeypatch, 2026, 11, 11, 3, 0, 1)
    assert [x["id"] for x in daftar_pengingat(klien, admin)["daftar"]] == [o["id"]]


def test_pesanan_dengan_catatan_persetujuan_setelah_p2_tetap_dihitung_walau_dibuat_sebelum_p2(klien, varian, admin, monkeypatch):
    """Pesanan dibuat sebelum P2 (tanpa baris 'dibuat') tetapi alamatnya disetujui sesudahnya: baris persetujuannya ada,
    jadi dikedaluwarsakan normal."""
    o = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 2, dibuat=(2026, 11, 1, 3), disetujui=(2026, 11, 10, 3))
    with SessionLocal() as db:  # hapus hanya baris 'pesanan dibuat' (dari_tahap NULL)
        db.execute(text("DELETE FROM riwayat_status_order WHERE nomor_order = :n AND dari_tahap IS NULL"), {"n": o["id"]})
        db.commit()
    bekukan(monkeypatch, 2026, 11, 12, 3, 0, 1)
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 1
    assert stok(varian["id"]) == AWAL_STOK


def test_baris_riwayat_yang_lebih_tua_dari_pesanan_dianggap_tidak_tercatat(klien, varian, admin, monkeypatch):
    """Penjaga nomor pesanan yang dipakai ulang: baris riwayat bernomor sama tetapi waktunya SEBELUM pesanan dibuat bukan
    milik pesanan ini, jadi tidak boleh dipakai menghitung batas (akibatnya pesanan baru dikedaluwarsakan terlalu cepat)."""
    o = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 2, dibuat=(2026, 11, 10, 3))
    with SessionLocal() as db:
        db.execute(
            text("UPDATE riwayat_status_order SET waktu = '2026-01-01 00:00:00' WHERE nomor_order = :n AND ke_tahap = 'menunggu_pembayaran'"),
            {"n": o["id"]},
        )
        db.commit()
    bekukan(monkeypatch, 2026, 11, 20)
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 0
    assert tahap(klien, admin, o["id"]) == "menunggu_pembayaran"
    assert [x["perlu_ditinjau"] for x in daftar_pengingat(klien, admin)["daftar"]] == [True]


# ---------------------------------------------------------------- 5. atomik dan tahan galat
def test_kegagalan_menulis_riwayat_membatalkan_pengembalian_stok_dan_tidak_menghentikan_pesanan_lain(klien, varian, admin, monkeypatch, caplog):
    a = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 2)
    b = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 3)
    assert stok(varian["id"]) == AWAL_STOK - 5
    bekukan(monkeypatch, 2026, 11, 13)

    asli = riwayat.catat_status

    def catat_gagal_untuk_a(db, nomor_order, dari_tahap, ke_tahap, oleh, saat=None):
        if nomor_order == a["id"] and ke_tahap == "kedaluwarsa":
            raise RuntimeError("riwayat gagal ditulis")
        return asli(db, nomor_order, dari_tahap, ke_tahap, oleh, saat)

    monkeypatch.setattr(riwayat, "catat_status", catat_gagal_untuk_a)
    with caplog.at_level(logging.ERROR, logger="app.kedaluwarsa"):
        assert batalkan_pembayaran_kedaluwarsa(jam=48) == 1  # hanya b
    assert f"#{a['id']}" in caplog.text
    # a: satu transaksi dibatalkan utuh. Status tetap, stok tetap ditahan, dan tidak ada baris riwayat setengah jadi.
    assert tahap(klien, admin, a["id"]) == "menunggu_pembayaran"
    assert jejak(a["id"]) == _jejak_kedaluwarsa_pembayaran()[:2]
    assert tahap(klien, admin, b["id"]) == "kedaluwarsa"
    assert stok(varian["id"]) == AWAL_STOK - 2  # hanya milik b yang kembali

    monkeypatch.setattr(riwayat, "catat_status", asli)
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 1  # dicoba lagi pada putaran berikutnya
    assert stok(varian["id"]) == AWAL_STOK
    assert jejak(a["id"]) == _jejak_kedaluwarsa_pembayaran()


def test_pesanan_dihapus_admin_setelah_kedaluwarsa_tidak_mengembalikan_stok_lagi(klien, varian, admin, monkeypatch):
    o = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 4)
    bekukan(monkeypatch, 2026, 11, 13)
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 1
    assert stok(varian["id"]) == AWAL_STOK
    r = klien.delete(f"/order/{o['id']}", headers=admin)
    assert r.status_code == 200 and r.json()["status_sebelumnya"] == "kedaluwarsa" and r.json()["stok_dikembalikan"] is False
    assert stok(varian["id"]) == AWAL_STOK


def test_pembeli_melihat_kedaluwarsa_dan_tidak_bisa_membatalkan_lagi(klien, varian, admin, monkeypatch):
    o = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 1)
    bekukan(monkeypatch, 2026, 11, 13)
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 1
    kepala = {"X-Token-Lacak": o["token_lacak"]}
    r = klien.get(f"/order/lacak/{o['id']}", headers=kepala)
    assert r.status_code == 200
    assert r.json()["status_konfirmasi"] == "kedaluwarsa" and r.json()["tahap"] == "kedaluwarsa" and r.json()["wa_link"] is None
    assert klien.post(f"/order/lacak/{o['id']}/batal", headers=kepala).status_code == 409
    assert stok(varian["id"]) == AWAL_STOK


def test_verifikasi_pembayaran_pesanan_kedaluwarsa_dijawab_409_yang_jelas(klien, varian, admin, monkeypatch):
    o = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 2)
    bekukan(monkeypatch, 2026, 11, 13)
    assert batalkan_pembayaran_kedaluwarsa(jam=48) == 1
    r = bayar(klien, admin, o["id"])
    assert r.status_code == 409
    assert "kedaluwarsa" in r.json()["detail"] and "pesanan baru" in r.json()["detail"]
    assert bayar(klien, admin, o["id"], "ditolak").status_code == 409  # menolak pun tidak mengembalikan stok lagi
    assert stok(varian["id"]) == AWAL_STOK
    assert buku() == []
    assert jejak(o["id"]) == _jejak_kedaluwarsa_pembayaran()


# ---------------------------------------------------------------- 6. pengaturan .env
def test_pengaturan_jam_bawaan_48_dan_24_serta_terpisah_dari_batas_alamat(monkeypatch):
    for nama in ("ORDER_KEDALUWARSA_PEMBAYARAN_JAM", "ORDER_PENGINGAT_PEMBAYARAN_JAM", "ORDER_KEDALUWARSA_JAM"):
        monkeypatch.delenv(nama, raising=False)
    assert kedaluwarsa.jam_kedaluwarsa_pembayaran() == 48.0
    assert kedaluwarsa.jam_pengingat_pembayaran() == 24.0
    assert kedaluwarsa._jam_kedaluwarsa() == 24.0  # batas tahap alamat tidak berubah
    monkeypatch.setenv("ORDER_KEDALUWARSA_PEMBAYARAN_JAM", "12.5")
    monkeypatch.setenv("ORDER_PENGINGAT_PEMBAYARAN_JAM", "6")
    monkeypatch.setenv("ORDER_KEDALUWARSA_JAM", "3")
    assert (kedaluwarsa.jam_kedaluwarsa_pembayaran(), kedaluwarsa.jam_pengingat_pembayaran(), kedaluwarsa._jam_kedaluwarsa()) == (12.5, 6.0, 3.0)


@pytest.mark.parametrize("salah", ["abc", "0", "-3", "-0.5", "nan", "inf", "-inf", "1e999"])
def test_nilai_pengaturan_yang_tidak_masuk_akal_diganti_bawaan_dengan_peringatan(salah, monkeypatch, caplog):
    """Batas 0 atau negatif akan mengedaluwarsakan SEMUA pesanan yang menunggu pembayaran pada putaran berikutnya, dan
    NaN/inf membuat perhitungan batas gagal terus: salah ketik tidak boleh berakibat pesanan pembeli dibatalkan massal."""
    monkeypatch.setenv("ORDER_KEDALUWARSA_PEMBAYARAN_JAM", salah)
    monkeypatch.setenv("ORDER_PENGINGAT_PEMBAYARAN_JAM", salah)
    with caplog.at_level(logging.WARNING, logger="app.kedaluwarsa"):
        assert kedaluwarsa.jam_kedaluwarsa_pembayaran() == 48.0
        assert kedaluwarsa.jam_pengingat_pembayaran() == 24.0
    assert "ORDER_KEDALUWARSA_PEMBAYARAN_JAM" in caplog.text and "ORDER_PENGINGAT_PEMBAYARAN_JAM" in caplog.text


@pytest.mark.parametrize("kosong", ["", "   "])
def test_pengaturan_kosong_memakai_bawaan_tanpa_peringatan(kosong, monkeypatch, caplog):
    monkeypatch.setenv("ORDER_KEDALUWARSA_PEMBAYARAN_JAM", kosong)
    with caplog.at_level(logging.WARNING, logger="app.kedaluwarsa"):
        assert kedaluwarsa.jam_kedaluwarsa_pembayaran() == 48.0
    assert caplog.text == ""


def test_batas_nol_di_env_tidak_mengedaluwarsakan_pesanan(klien, varian, admin, monkeypatch):
    o = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 2)
    bekukan(monkeypatch, 2026, 11, 10, 4)  # satu jam sejak disetujui
    monkeypatch.setenv("ORDER_KEDALUWARSA_PEMBAYARAN_JAM", "0")
    assert batalkan_pembayaran_kedaluwarsa() == 0  # jatuh ke bawaan 48 jam, bukan "kedaluwarsa seketika"
    assert tahap(klien, admin, o["id"]) == "menunggu_pembayaran"


# ---------------------------------------------------------------- 7. pemrosesan sekali jalan
def _jalankan_satu_putaran(_monkeypatch=None):
    """Jalankan satu siklus seperti yang dipanggil perintah CLI/systemd."""
    return kedaluwarsa.proses_kedaluwarsa()


def test_perintah_satu_kali_menjalankan_kedua_tahap(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 11, 10, 3)
    menunggu_alamat = pesan(klien, varian["id"], 2)
    menunggu_bayar = pesan(klien, varian["id"], 3)
    setujui_alamat(klien, admin, menunggu_bayar["id"], 0)
    lama_di_alamat = pesan(klien, varian["id"], 1)  # tahap alamat yang sudah lebih dari 24 jam
    bekukan(monkeypatch, 2026, 11, 13, 3)
    baru = pesan(klien, varian["id"], 1)
    setujui_alamat(klien, admin, baru["id"], 0)
    assert stok(varian["id"]) == AWAL_STOK - 2 - 3 - 1 - 1

    hasil, tahap_gagal = _jalankan_satu_putaran(monkeypatch)
    assert hasil == {"alamat": 2, "pembayaran": 1} and tahap_gagal == []
    assert tahap(klien, admin, menunggu_alamat["id"]) == "kedaluwarsa"
    assert tahap(klien, admin, menunggu_bayar["id"]) == "kedaluwarsa"
    assert tahap(klien, admin, lama_di_alamat["id"]) == "kedaluwarsa"
    assert tahap(klien, admin, baru["id"]) == "menunggu_pembayaran"
    assert stok(varian["id"]) == AWAL_STOK - 1
    assert jejak(menunggu_bayar["id"])[-1] == ("menunggu_pembayaran", "kedaluwarsa", "sistem")
    assert jejak(menunggu_alamat["id"])[-1] == ("menunggu_alamat", "kedaluwarsa", "sistem")


def _rusak(*_a, **_k):
    raise RuntimeError("tahap ini rusak")


def test_galat_di_tahap_alamat_tidak_menghentikan_tahap_pembayaran(klien, varian, admin, monkeypatch, caplog):
    o = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 2)
    bekukan(monkeypatch, 2026, 11, 13)
    monkeypatch.setattr(kedaluwarsa, "batalkan_order_kedaluwarsa", _rusak)
    with caplog.at_level(logging.ERROR, logger="app.kedaluwarsa"):
        hasil, tahap_gagal = _jalankan_satu_putaran(monkeypatch)
    assert tahap_gagal == ["alamat"] and hasil == {"pembayaran": 1}
    assert "tahap ini rusak" in caplog.text
    assert tahap(klien, admin, o["id"]) == "kedaluwarsa"
    assert stok(varian["id"]) == AWAL_STOK


def test_galat_di_tahap_pembayaran_tidak_menghentikan_tahap_alamat(klien, varian, admin, monkeypatch, caplog):
    bekukan(monkeypatch, 2026, 11, 10, 3)
    menunggu_alamat = pesan(klien, varian["id"], 2)
    menunggu_bayar = pesan(klien, varian["id"], 3)
    setujui_alamat(klien, admin, menunggu_bayar["id"], 0)
    bekukan(monkeypatch, 2026, 11, 13)
    monkeypatch.setattr(kedaluwarsa, "batalkan_pembayaran_kedaluwarsa", _rusak)
    with caplog.at_level(logging.ERROR, logger="app.kedaluwarsa"):
        hasil, tahap_gagal = _jalankan_satu_putaran(monkeypatch)
    assert tahap_gagal == ["pembayaran"] and hasil == {"alamat": 1}
    assert "tahap ini rusak" in caplog.text
    assert tahap(klien, admin, menunggu_alamat["id"]) == "kedaluwarsa"
    assert tahap(klien, admin, menunggu_bayar["id"]) == "menunggu_pembayaran"  # tahapnya rusak: dicoba lagi pada jadwal berikutnya
    assert stok(varian["id"]) == AWAL_STOK - 3


# ---------------------------------------------------------------- 8. daftar perlu diingatkan
def test_daftar_perlu_diingatkan_membutuhkan_login(klien):
    assert klien.get("/order/perlu-diingatkan").status_code == 401


def test_daftar_kosong_bila_tidak_ada_yang_menunggu_pembayaran(klien, varian, admin):
    j = daftar_pengingat(klien, admin)
    assert j == {"jam_pengingat": 24.0, "jam_kedaluwarsa": 48.0, "daftar": []}


def test_daftar_perlu_diingatkan_batas_24_jam_tegas_dan_isi_pesannya(klien, varian, admin, monkeypatch):
    o = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 2, ongkir=5000, dibuat=(2026, 11, 10, 3))  # disetujui Sel 10 Nov 10.00 WIB

    bekukan(monkeypatch, 2026, 11, 11, 2, 59, 59)  # 23 jam 59 menit 59 detik
    assert daftar_pengingat(klien, admin)["daftar"] == []
    bekukan(monkeypatch, 2026, 11, 11, 3, 0, 0)  # tepat 24 jam: belum
    assert daftar_pengingat(klien, admin)["daftar"] == []

    bekukan(monkeypatch, 2026, 11, 11, 3, 0, 1)  # lebih dari 24 jam
    j = daftar_pengingat(klien, admin)
    assert j["jam_pengingat"] == 24.0 and j["jam_kedaluwarsa"] == 48.0
    assert len(j["daftar"]) == 1
    item = j["daftar"][0]
    assert item["id"] == o["id"] and item["nama_pembeli"] == "Budi Santoso" and item["metode"] == "kirim"
    assert item["total_dibayar"] == 2 * 35000 + 5000
    assert item["perlu_ditinjau"] is False and item["jam_menunggu"] == 24
    assert item["disetujui_pada"].startswith("2026-11-10T03:00:00") and item["batas_bayar"].startswith("2026-11-12T03:00:00")

    nomor_tujuan, teks = pecah_wa(item["wa_link"])
    assert nomor_tujuan == "6281234567890"  # nomor PEMBELI (08… dinormalkan ke 62…), bukan nomor admin
    assert "Budi Santoso" in teks and f"Pesanan #{o['id']}" in teks and "Rp75.000" in teks
    assert "Kamis, 12 November 2026 pukul 10.00 WIB" in teks  # batas bayar ditulis dalam WIB
    assert "pembayaran" in teks and "bukti transfer" in teks


def test_daftar_perlu_diingatkan_tidak_memuat_data_pribadi_selain_nama(klien, varian, admin, monkeypatch):
    pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 1)
    bekukan(monkeypatch, 2026, 11, 12)
    item = daftar_pengingat(klien, admin)["daftar"][0]
    assert set(item) == {
        "id", "nama_pembeli", "metode", "total_dibayar", "dibuat_pada", "disetujui_pada", "batas_bayar", "jam_menunggu",
        "perlu_ditinjau", "wa_link",
    }
    for kunci in ("no_telepon", "nama_jalan", "kota", "provinsi", "kecamatan", "kode_pos", "detail_lainnya", "token_lacak"):
        assert kunci not in item


def test_daftar_hanya_tahap_menunggu_pembayaran_terlama_dulu(klien, varian, admin, monkeypatch):
    baru = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 1, dibuat=(2026, 11, 10, 20))
    lama = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 1, dibuat=(2026, 11, 9, 20))
    terbayar = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 1, dibuat=(2026, 11, 9, 1))
    assert bayar(klien, admin, terbayar["id"]).status_code == 200
    bekukan(monkeypatch, 2026, 11, 9, 1)
    menunggu_alamat = pesan(klien, varian["id"], 1)  # tahap alamat, jauh lebih lama dari 24 jam: bukan urusan daftar ini
    ditolak = pesan(klien, varian["id"], 1)
    tolak_alamat(klien, admin, ditolak["id"])

    bekukan(monkeypatch, 2026, 11, 11, 21)  # lama: 49 jam (lewat 48, tetap tampil sampai loop mengedaluwarsakannya), baru: 25 jam
    j = daftar_pengingat(klien, admin)
    assert [x["id"] for x in j["daftar"]] == [lama["id"], baru["id"]]
    assert menunggu_alamat["id"] not in [x["id"] for x in j["daftar"]]


def test_pesanan_keluar_dari_daftar_saat_dibayar_ditolak_atau_kedaluwarsa(klien, varian, admin, monkeypatch):
    a = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 1)
    b = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 1)
    c = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 1)
    bekukan(monkeypatch, 2026, 11, 11, 12)  # 33 jam
    assert sorted(x["id"] for x in daftar_pengingat(klien, admin)["daftar"]) == sorted([a["id"], b["id"], c["id"]])
    assert bayar(klien, admin, a["id"]).status_code == 200
    assert bayar(klien, admin, b["id"], "ditolak").status_code == 200
    assert [x["id"] for x in daftar_pengingat(klien, admin)["daftar"]] == [c["id"]]
    bekukan(monkeypatch, 2026, 11, 13)
    assert batalkan_pembayaran_kedaluwarsa() == 1
    assert daftar_pengingat(klien, admin)["daftar"] == []


def test_batas_pengingat_mengikuti_pengaturan(klien, varian, admin, monkeypatch):
    pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 1)
    bekukan(monkeypatch, 2026, 11, 10, 5)  # 2 jam
    assert daftar_pengingat(klien, admin)["daftar"] == []
    monkeypatch.setenv("ORDER_PENGINGAT_PEMBAYARAN_JAM", "1")
    monkeypatch.setenv("ORDER_KEDALUWARSA_PEMBAYARAN_JAM", "72")
    j = daftar_pengingat(klien, admin)
    assert (j["jam_pengingat"], j["jam_kedaluwarsa"], len(j["daftar"])) == (1.0, 72.0, 1)
    assert j["daftar"][0]["batas_bayar"].startswith("2026-11-13T03:00:00")  # disetujui + 72 jam


def test_nomor_tidak_valid_menghasilkan_daftar_tanpa_tautan_whatsapp(klien, varian, admin, monkeypatch):
    o = pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 1)
    with SessionLocal() as db:
        db.execute(text("UPDATE orders SET no_telepon = '123' WHERE id = :n"), {"n": o["id"]})
        db.commit()
    bekukan(monkeypatch, 2026, 11, 12)
    item = daftar_pengingat(klien, admin)["daftar"][0]
    assert item["wa_link"] is None and item["id"] == o["id"]


def test_teks_pengingat_tidak_menyebut_batas_yang_sudah_lewat(klien, varian, admin, monkeypatch):
    """Bila loop terlambat dan batas bayar sudah lewat (pesanan belum sempat dikedaluwarsakan), teks tidak menjanjikan
    pembatalan pada waktu yang sudah lewat."""
    pesanan_disetujui(klien, admin, monkeypatch, varian["id"], 1)
    bekukan(monkeypatch, 2026, 11, 13)  # disetujui 10 Nov 03.00 -> 69 jam; batas bayar (12 Nov 03.00) sudah lewat; loop belum jalan
    item = daftar_pengingat(klien, admin)["daftar"][0]
    assert item["jam_menunggu"] == 69 and item["batas_bayar"].startswith("2026-11-12T03:00:00")
    _, teks = pecah_wa(item["wa_link"])
    assert "dibatalkan otomatis" not in teks
    assert "Pesanan #" in teks and "bukti transfer" in teks  # sisa teks pengingat tetap ada
