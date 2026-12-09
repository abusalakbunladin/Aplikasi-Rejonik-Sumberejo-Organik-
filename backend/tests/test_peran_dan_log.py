"""P16 (tahap 7c): peran pemilik/admin dan log aktivitas.

- `users.peran`: "pemilik" atau "admin". Tindakan yang dibatasi untuk pemilik dijaga di SERVER oleh `deps.butuh_pemilik`
  (sekarang: Batalkan penjualan dan membaca log aktivitas); frontend hanya menyembunyikan tombol.
- `log_aktivitas`: hanya bertambah, ditulis dalam transaksi yang sama dengan tindakannya, tanpa data pribadi.
- Sistem tidak boleh sampai tanpa pemilik; `manage.py atur-peran` mengganti peran tanpa SQL.
- Migrasi b6d1f3a8c7e2 naik-turun-naik.

Fixture `admin` (conftest.py) berperan PEMILIK; `admin_biasa` berperan admin biasa; `buat_akun` membuat akun tambahan. Helper alur
pesanan dipakai ulang dari test_buku_penjualan.py dan test_migrasi_mysql.py.
"""
import json
import threading
from datetime import datetime

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import bootstrap, log_aktivitas, peran
from app.database import SessionLocal
from app.deps import butuh_pemilik
from app.main import app
from app.models import LogAktivitas, PemilikTerakhirError, User
from app.security import get_password_hash
from tests.test_buku_penjualan import (
    ALAMAT, TELP, _alembic, _kepala_skrip, _kolom_dan_tabel, _nama_indeks, _versi, batalkan, bayar, buku, pesan, pesanan_terverifikasi,
    setujui_alamat, stok,
)
from tests.test_migrasi_mysql import jalankan_manage

REVISI_P1 = "e8b2d4f6a1c3"  # head sebelum P16
REVISI_P16 = "b6d1f3a8c7e2"  # revisi P16 sendiri; sejak rilis gabungan 1.2.0 bukan lagi head (head = revisi penyatu cabang)


def _p16_sudah_terpasang(db_sementara) -> None:
    """Sesudah `upgrade head`: versi tercatat = satu-satunya head skrip, dan revisi P16 ada di riwayat head itu.
    (Sebelum rilis gabungan 1.2.0, tes ini membandingkan versi langsung dengan REVISI_P16 karena P16 adalah head.)"""
    from alembic.script import ScriptDirectory

    kepala = _kepala_skrip()
    assert _versi(db_sementara) == kepala
    riwayat = {r.revision for r in ScriptDirectory.from_config(bootstrap._konfigurasi_alembic()).iterate_revisions(kepala, REVISI_P1)}
    assert REVISI_P16 in riwayat


# ---------------------------------------------------------------- bantu
def log_db() -> list[dict]:
    """Seluruh isi log_aktivitas (urut id) langsung dari database."""
    with SessionLocal() as db:
        return [
            dict(id=b.id, waktu=b.waktu, oleh=b.oleh, aksi=b.aksi, objek=b.objek, ringkasan=b.ringkasan)
            for b in db.query(LogAktivitas).order_by(LogAktivitas.id).all()
        ]


def baca_log(klien, header, **param):
    return klien.get("/log-aktivitas", params=param, headers=header)


def peran_db(username: str) -> str:
    with SessionLocal() as db:
        return db.query(User.peran).filter(User.username == username).one()[0]


def pemilik_db() -> list[str]:
    with SessionLocal() as db:
        return peran.daftar_pemilik(db)


def tambah_akun(username: str, peran_akun: str) -> None:
    with SessionLocal() as db:
        db.add(User(username=username, hashed_password=get_password_hash("Rahasia#123"), peran=peran_akun))
        db.commit()


def isi_log(*baris):
    """Tulis baris log langsung dengan waktu yang ditentukan. `baris` = (utc_naif, oleh, aksi, objek, ringkasan)."""
    with SessionLocal() as db:
        for saat, oleh, aksi, objek, ringkasan in baris:
            log_aktivitas.catat(db, oleh, aksi, objek, ringkasan, saat=saat)
        db.commit()


# ================================================================ penegakan di server
def test_admin_biasa_tidak_boleh_batalkan_penjualan_bila_peran_aktif(klien, varian, admin, admin_biasa):
    o = pesanan_terverifikasi(klien, admin, varian["id"], jumlah=3, ongkir=15000)
    stok_sebelum = stok(varian["id"])
    assert len(buku()) == 1

    r = batalkan(klien, admin_biasa, o["id"], kembalikan_stok=True)
    assert r.status_code == 403, r.text
    assert "pemilik" in r.json()["detail"].lower()
    # tidak ada yang berubah: buku, stok, status pesanan, dan log
    assert len(buku()) == 1 and stok(varian["id"]) == stok_sebelum
    (order,) = [x for x in klien.get("/order", headers=admin).json() if x["id"] == o["id"]]
    assert order["status_konfirmasi"] == "dikonfirmasi"
    assert log_db() == []

    r = batalkan(klien, admin, o["id"], kembalikan_stok=True)  # pemilik diterima
    assert r.status_code == 200, r.text
    assert [b["jenis"] for b in buku()] == ["penjualan", "pembatalan"]
    assert stok(varian["id"]) == stok_sebelum + 3
    (baris,) = log_db()
    assert (baris["oleh"], baris["aksi"], baris["objek"]) == ("admin", "batalkan_penjualan", f"pesanan:{o['id']}")


def test_penolakan_peran_mendahului_validasi_dan_pencarian(klien, varian, admin, admin_biasa):
    o = pesanan_terverifikasi(klien, admin, varian["id"])
    url = f"/order/{o['id']}/batalkan-penjualan"
    assert klien.post(url, json={"alasan": "Barang rusak"}).status_code == 401  # tanpa login: 401, bukan 403
    # admin biasa tidak bisa mengintip: isi salah (422) dan pesanan yang tidak ada (404) tetap dijawab 403
    assert klien.post(url, json={}, headers=admin_biasa).status_code == 403
    assert klien.post("/order/999999/batalkan-penjualan", json={"alasan": "Barang rusak"}, headers=admin_biasa).status_code == 403
    # pemilik mendapat jawaban yang sebenarnya
    assert klien.post(url, json={}, headers=admin).status_code == 422
    assert klien.post("/order/999999/batalkan-penjualan", json={"alasan": "Barang rusak"}, headers=admin).status_code == 404
    assert log_db() == []


def test_peran_dibaca_dari_database_tiap_permintaan_bukan_dari_token(klien, varian, admin, buat_akun):
    """Pemilik yang diturunkan kehilangan hak seketika, walau tokennya masih berlaku."""
    kedua = buat_akun("kedua", "pemilik")
    o = pesanan_terverifikasi(klien, admin, varian["id"])
    with SessionLocal() as db:
        assert peran.atur_peran(db, "kedua", "admin") == "diubah"
    assert batalkan(klien, kedua, o["id"]).status_code == 403  # token lama, peran baru
    with SessionLocal() as db:
        peran.atur_peran(db, "kedua", "pemilik")
    assert batalkan(klien, kedua, o["id"]).status_code == 200  # dan sebaliknya


# Rute yang dibatasi untuk pemilik. Endpoint pemilik berikutnya (ekspor P9, Tutup bulan P15, Hapus data pembeli P17, laba P19) menambah daftar ini.
RUTE_PEMILIK = [
    ("POST", "/order/1/batalkan-penjualan", {"json": {"alasan": "Barang rusak"}}),
    ("GET", "/log-aktivitas", {}),
    ("POST", "/privasi/hapus-data-pembeli/pratinjau", {"json": {"nomor_order": 1}}),
]


@pytest.mark.parametrize("metode,url,kw", RUTE_PEMILIK)
def test_dependensi_butuh_pemilik_benar_benar_terpasang_pada_rute_terbatas(klien, admin_biasa, metode, url, kw):
    """Struktural lewat API publik FastAPI: dependensi `butuh_pemilik` diganti penanda; rute yang memakainya menjawab penanda itu (418).
    Rute yang tidak memakainya akan menjawab hal lain, jadi dependensinya tidak bisa terlepas tanpa tes ini gagal."""
    def penanda():
        raise HTTPException(status_code=418, detail="butuh_pemilik dipanggil")

    app.dependency_overrides[butuh_pemilik] = penanda
    try:
        assert klien.request(metode, url, headers=admin_biasa, **kw).status_code == 418
    finally:
        app.dependency_overrides.pop(butuh_pemilik, None)


def test_login_dan_sesi_menyertakan_peran(klien, admin, admin_biasa):
    r = klien.post("/login", data={"username": "admin", "password": "Rahasia#123"})
    assert r.status_code == 200 and r.json()["peran"] == "pemilik"
    r = klien.post("/login", data={"username": "staf", "password": "Rahasia#456"})
    assert r.status_code == 200 and r.json()["peran"] == "admin"
    assert klien.get("/sesi", headers=admin).json() == {"username": "admin", "peran": "pemilik"}
    assert klien.get("/sesi", headers=admin_biasa).json() == {"username": "staf", "peran": "admin"}
    klien.cookies.clear()
    assert klien.get("/sesi").status_code == 401


# ================================================================ log aktivitas
def test_log_tidak_memuat_data_pribadi(klien, varian, admin):
    rahasia_pembeli = dict(
        nama_pembeli="Budi Santoso", no_telepon="081298765432", nama_jalan="Jl. Mawar No. 7 RT 03", detail_lainnya="rumah cat hijau dekat masjid",
    )
    o = pesan(klien, varian["id"], 2, **rahasia_pembeli)
    setujui_alamat(klien, admin, o["id"], 10000)
    assert bayar(klien, admin, o["id"]).status_code == 200
    # `alasan` bebas diketik admin dan bisa memuat data pribadi: harus tetap di buku penjualan saja, tidak di log
    r = batalkan(
        klien, admin, o["id"], alasan_kode="pembeli_membatalkan",
        alasan="Pak Budi Santoso minta batal, WA 081298765432, rumah Jl. Mawar No. 7", kembalikan_stok=True,
    )
    assert r.status_code == 200, r.text
    # satu lagi tanpa kode (alasan bebas saja)
    o2 = pesanan_terverifikasi(klien, admin, varian["id"], jumlah=1, ongkir=0)
    assert batalkan(klien, admin, o2["id"], alasan="Titipan ibu Sari 085711112222 salah alamat").status_code == 200
    # perubahan harga juga masuk log
    assert klien.put(f"/produk-varian/{varian['id']}", json={"produk_id": varian["produk_id"], "berat": 1.0, "harga": 36000, "stok": 0}, headers=admin).status_code == 200

    lewat_api = baca_log(klien, admin).json()["item"]
    lewat_db = log_db()
    assert len(lewat_api) == len(lewat_db) == 3
    # tidak kosong-melompong: log memang merujuk pesanannya lewat nomor dan kode baku
    assert any(f"#{o['id']}" in b["ringkasan"] and "Pembeli membatalkan" in b["ringkasan"] for b in lewat_db)
    assert any("tanpa kode" in b["ringkasan"] for b in lewat_db)

    with SessionLocal() as db:  # seluruh isi tabel mentah, semua kolom
        mentah = [tuple(str(k) for k in r) for r in db.execute(text("SELECT * FROM log_aktivitas")).all()]
    gabungan = json.dumps(lewat_api, ensure_ascii=False) + json.dumps(mentah, ensure_ascii=False)
    terlarang = [
        "Budi", "Santoso", "081298765432", "98765432", "Mawar", "cat hijau", "masjid", "minta batal", "Pak ", "WA ",
        "Sari", "085711112222", "Titipan", "salah alamat",  # alasan bebas pesanan kedua
        TELP, ALAMAT["nama_jalan"], "Sumberejo", ALAMAT["provinsi"], ALAMAT["kota"], ALAMAT["kecamatan"], ALAMAT["kode_pos"],
    ]
    for kata in terlarang:
        assert kata not in gabungan, f"log memuat data pribadi: {kata!r}"
    # alasan bebasnya sendiri tetap tersimpan di buku penjualan (tempatnya)
    assert any("Budi Santoso" in (b["alasan"] or "") for b in buku())


def test_tabel_log_aktivitas_hanya_berisi_kolom_yang_dijanjikan(db_bersih):
    with SessionLocal() as db:
        kolom = {r[0] for r in db.execute(text(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = 'log_aktivitas'"
        )).all()}
    assert kolom == {"id", "waktu", "oleh", "aksi", "objek", "ringkasan"}


def test_log_hanya_bertambah_tidak_bisa_diubah_atau_dihapus(klien, admin):
    isi_log((datetime(2026, 11, 20, 3, 0, 0), "admin", "ubah_harga", "varian:1", "Harga contoh."))
    with SessionLocal() as db:
        baris = db.query(LogAktivitas).one()
        baris.ringkasan = "diubah diam-diam"
        with pytest.raises(RuntimeError, match="hanya bertambah"):
            db.commit()
        db.rollback()
        db.delete(db.query(LogAktivitas).one())
        with pytest.raises(RuntimeError, match="hanya bertambah"):
            db.commit()
        db.rollback()
    assert [b["ringkasan"] for b in log_db()] == ["Harga contoh."]
    # lewat API tidak ada jalan menulis atau menghapus
    for metode in (klien.post, klien.put, klien.patch, klien.delete):
        assert metode("/log-aktivitas", headers=admin).status_code == 405


def test_log_ditulis_dalam_transaksi_yang_sama_dengan_tindakannya(varian, admin, monkeypatch):
    """Bila log gagal ditulis, pembatalan ikut batal seluruhnya (buku, stok, status pesanan)."""
    klien_aman = TestClient(app, base_url="http://testserver/api", raise_server_exceptions=False)
    o = pesanan_terverifikasi(klien_aman, admin, varian["id"], jumlah=3)
    stok_sebelum = stok(varian["id"])

    def rusak(*a, **k):
        raise RuntimeError("log gagal ditulis")

    monkeypatch.setattr(log_aktivitas, "catat", rusak)
    r = batalkan(klien_aman, admin, o["id"], kembalikan_stok=True)
    assert r.status_code == 500
    monkeypatch.undo()
    assert len(buku()) == 1 and stok(varian["id"]) == stok_sebelum and log_db() == []
    (order,) = [x for x in klien_aman.get("/order", headers=admin).json() if x["id"] == o["id"]]
    assert order["status_konfirmasi"] == "dikonfirmasi"
    # dan sesudah masalahnya hilang, pembatalan yang sama berhasil dengan satu baris log
    assert batalkan(klien_aman, admin, o["id"], kembalikan_stok=True).status_code == 200
    assert len(log_db()) == 1


def test_pembatalan_yang_ditolak_atau_diulang_tidak_menambah_log(klien, varian, admin):
    o = pesanan_terverifikasi(klien, admin, varian["id"])
    assert batalkan(klien, admin, o["id"]).status_code == 200
    assert batalkan(klien, admin, o["id"]).status_code == 409  # sudah dibatalkan
    belum_bayar = pesan(klien, varian["id"], 1)
    assert batalkan(klien, admin, belum_bayar["id"]).status_code == 409  # bukan penjualan terverifikasi
    assert klien.post(f"/order/{o['id']}/batalkan-penjualan", json={"alasan_kode": "tidak-ada"}, headers=admin).status_code == 422
    assert [b["aksi"] for b in log_db()] == ["batalkan_penjualan"]


def test_ringkasan_pembatalan_memuat_angka_dan_kode_baku(klien, varian, admin):
    o = pesanan_terverifikasi(klien, admin, varian["id"], jumlah=3, ongkir=15000)  # 3 x 35.000 + ongkir 15.000
    assert batalkan(klien, admin, o["id"], alasan_kode="barang_rusak", kembalikan_stok=False).status_code == 200
    (baris,) = log_db()
    assert baris["ringkasan"] == (
        f"Penjualan pesanan #{o['id']} dibatalkan: 3 pcs, produk Rp105.000, ongkir Rp15.000; alasan: Barang rusak; stok tidak dikembalikan."
    )


def test_ubah_harga_dicatat_siapa_pun_pelakunya_dan_hanya_bila_harga_berubah(klien, varian, admin, admin_biasa):
    url = f"/produk-varian/{varian['id']}"
    badan = dict(produk_id=varian["produk_id"], berat=1.0, harga=36000, stok=0)
    assert klien.put(url, json=badan, headers=admin_biasa).status_code == 200  # mengubah harga tidak dibatasi pemilik
    (baris,) = log_db()
    assert (baris["oleh"], baris["aksi"], baris["objek"]) == ("staf", "ubah_harga", f"varian:{varian['id']}")
    assert baris["ringkasan"] == "Harga Original 1 kg diubah dari Rp35.000 menjadi Rp36.000."
    assert klien.put(url, json=badan, headers=admin).status_code == 200  # harga sama: tidak ada log baru
    assert klien.put(url, json={**badan, "stok": 99}, headers=admin).status_code == 200  # stok tidak diubah lewat sini, harga sama
    assert len(log_db()) == 1
    assert klien.put(url, json={**badan, "harga": 0}, headers=admin).status_code == 422  # gagal validasi: tidak ada log
    assert len(log_db()) == 1


def test_catat_menolak_aksi_tidak_dikenal_dan_memangkas_teks_panjang(db_bersih):
    with SessionLocal() as db:
        with pytest.raises(ValueError, match="tidak dikenal"):
            log_aktivitas.catat(db, "admin", "salah_ketik", None, "x")
        log_aktivitas.catat(db, "a" * 80, "ekspor", "o" * 300, "r" * 900)
        db.commit()
    (baris,) = log_db()
    assert len(baris["oleh"]) == 50 and len(baris["objek"]) == 100 and len(baris["ringkasan"]) == 500
    assert baris["ringkasan"].endswith("…")
    assert log_aktivitas.rupiah(0) == "Rp0" and log_aktivitas.rupiah(1050000) == "Rp1.050.000" and log_aktivitas.rupiah(-105000) == "-Rp105.000"


# ================================================================ endpoint baca log
def test_endpoint_baca_log_hanya_untuk_pemilik(klien, admin, admin_biasa):
    isi_log((datetime(2026, 11, 20, 3, 0, 0), "admin", "ubah_harga", "varian:1", "Harga contoh."))
    assert klien.get("/log-aktivitas").status_code == 401
    assert baca_log(klien, admin_biasa).status_code == 403
    assert baca_log(klien, admin_biasa, aksi="tidak-ada", dari="bukan-tanggal", per_halaman=0).status_code == 403  # parameter salah pun 403
    r = baca_log(klien, admin)
    assert r.status_code == 200 and r.json()["total"] == 1


def test_endpoint_baca_log_urutan_halaman_dan_saringan(klien, admin):
    isi_log(
        (datetime(2026, 11, 20, 16, 59, 59), "admin", "batalkan_penjualan", "pesanan:1", "A: 23.59.59 WIB tanggal 20."),
        (datetime(2026, 11, 20, 17, 0, 0), "staf", "ubah_harga", "varian:1", "B: 00.00.00 WIB tanggal 21."),
        (datetime(2026, 11, 21, 3, 0, 0), "admin", "ubah_harga", "varian:2", "C: 10.00 WIB tanggal 21."),
        (datetime(2026, 11, 21, 16, 59, 59), "admin", "ekspor", "laporan", "D: 23.59.59 WIB tanggal 21."),
        (datetime(2026, 11, 21, 17, 0, 0), "admin", "tutup_bulan", "2026-11", "E: 00.00.00 WIB tanggal 22."),
    )
    semua = baca_log(klien, admin).json()
    assert semua["total"] == 5 and semua["halaman"] == 1 and semua["per_halaman"] == 50
    assert [b["ringkasan"][0] for b in semua["item"]] == list("EDCBA")  # terbaru dulu
    pertama = semua["item"][-1]
    assert pertama["waktu"] == "2026-11-21T06:59:59+07:00" or pertama["waktu"] == "2026-11-20T23:59:59+07:00"
    assert pertama["waktu"] == "2026-11-20T23:59:59+07:00" and set(pertama) == {"id", "waktu", "oleh", "aksi", "objek", "ringkasan"}

    # halaman: total tetap jumlah semua yang cocok
    h2 = baca_log(klien, admin, per_halaman=2, halaman=2).json()
    assert h2["total"] == 5 and [b["ringkasan"][0] for b in h2["item"]] == list("CB")
    assert [b["ringkasan"][0] for b in baca_log(klien, admin, per_halaman=2, halaman=3).json()["item"]] == ["A"]
    assert baca_log(klien, admin, per_halaman=2, halaman=4).json()["item"] == []

    # tanggal WIB inklusif, batas tepat tengah malam WIB
    huruf = lambda **p: [b["ringkasan"][0] for b in baca_log(klien, admin, **p).json()["item"]]  # noqa: E731
    assert huruf(dari="2026-11-21", sampai="2026-11-21") == list("DCB")
    assert huruf(sampai="2026-11-20") == ["A"]
    assert huruf(dari="2026-11-22") == ["E"]
    assert huruf(dari="2026-11-21") == list("EDCB")
    # aksi dan pelaku, juga digabung
    assert huruf(aksi="ubah_harga") == list("CB")
    assert huruf(oleh="staf") == ["B"]
    assert huruf(aksi="ubah_harga", oleh="admin") == ["C"]
    assert huruf(aksi="ekspor", dari="2026-11-20", sampai="2026-11-20") == []


@pytest.mark.parametrize(
    "param",
    [
        dict(aksi="tidak-ada"), dict(dari="2026-11-22", sampai="2026-11-21"), dict(dari="1999-12-31"), dict(sampai="2101-01-01"),
        dict(dari="bukan-tanggal"), dict(halaman=0), dict(per_halaman=0), dict(per_halaman=201),
    ],
)
def test_endpoint_baca_log_menolak_parameter_tidak_sah(klien, admin, param):
    assert baca_log(klien, admin, **param).status_code == 422


# ================================================================ peran akun dan pemilik terakhir
def test_pemilik_terakhir_tidak_bisa_diturunkan(klien, admin):
    assert pemilik_db() == ["admin"]
    with SessionLocal() as db:
        with pytest.raises(PemilikTerakhirError, match="satu-satunya pemilik"):
            peran.atur_peran(db, "admin", "admin")
    assert peran_db("admin") == "pemilik" and log_db() == []  # tidak berubah, dan tidak ada log untuk yang gagal

    # penjaga ada di model, jadi berlaku juga untuk jalan lain lewat ORM
    with SessionLocal() as db:
        db.query(User).filter(User.username == "admin").one().peran = "admin"
        with pytest.raises(PemilikTerakhirError):
            db.commit()
        db.rollback()
        db.delete(db.query(User).filter(User.username == "admin").one())
        with pytest.raises(PemilikTerakhirError):
            db.commit()
        db.rollback()
    assert pemilik_db() == ["admin"]

    # dengan pemilik kedua, salah satunya boleh turun; sisanya terkunci lagi
    tambah_akun("kedua", "admin")
    with SessionLocal() as db:
        assert peran.atur_peran(db, "kedua", "pemilik") == "diubah"
        assert peran.atur_peran(db, "admin", "admin") == "diubah"
    assert pemilik_db() == ["kedua"]
    with SessionLocal() as db:
        with pytest.raises(PemilikTerakhirError):
            peran.atur_peran(db, "kedua", "admin")
    assert pemilik_db() == ["kedua"]
    assert [(b["aksi"], b["oleh"]) for b in log_db()] == [("atur_peran", "manage.py")] * 2


def test_ubah_password_pemilik_terakhir_tidak_dianggap_menurunkan(klien, admin):
    with SessionLocal() as db:
        assert bootstrap.pastikan_admin(db, "admin", "Sandi-Baru-123", perbarui_sandi=True) == "sandi diperbarui"
    assert pemilik_db() == ["admin"]


def test_dua_penurunan_serentak_tidak_bisa_membuat_sistem_tanpa_pemilik(klien, admin):
    """Penurunan A belum di-commit; penurunan B (pemilik lain) harus MENUNGGU, lalu ditolak. Tanpa kunci pada baris pemilik, keduanya
    lolos dan sistem tanpa pemilik."""
    tambah_akun("b", "pemilik")
    s1 = SessionLocal()
    s1.query(User).filter(User.username == "admin").with_for_update().one().peran = "admin"
    s1.flush()  # penjaga berjalan (ada pemilik lain: b), UPDATE belum di-commit

    hasil = {}

    def kerja():
        with SessionLocal() as s2:
            try:
                hasil["r"] = peran.atur_peran(s2, "b", "admin")
            except PemilikTerakhirError as e:
                hasil["r"] = e

    t = threading.Thread(target=kerja)
    t.start()
    t.join(timeout=1.5)
    assert t.is_alive(), "penurunan kedua tidak menunggu penurunan pertama: ada celah sistem tanpa pemilik"
    s1.commit()
    s1.close()
    t.join(timeout=30)
    assert not t.is_alive()
    assert isinstance(hasil["r"], PemilikTerakhirError)
    assert pemilik_db() == ["b"]


def test_akun_baru_pertama_menjadi_pemilik_berikutnya_admin(db_bersih):
    with SessionLocal() as db:
        assert peran.peran_akun_baru(db) == "pemilik"  # belum ada pemilik
        assert bootstrap.pastikan_admin(db, "satu", "Sandi-Kuat-1") == "dibuat"
        assert bootstrap.pastikan_admin(db, "dua", "Sandi-Kuat-2") == "dibuat"
        assert bootstrap.pastikan_admin(db, "satu", "Sandi-Kuat-9", perbarui_sandi=True) == "sandi diperbarui"
        assert peran.daftar_akun(db) == [(1, "satu", "pemilik"), (2, "dua", "admin")]
        assert peran.peran_akun_baru(db) == "admin"


def test_akun_tanpa_peran_eksplisit_adalah_admin_biasa(db_bersih):
    """Hak paling sedikit sebagai bawaan: lewat ORM maupun lewat SQL mentah."""
    with SessionLocal() as db:
        db.add(User(username="orm", hashed_password="x"))
        db.commit()
        db.execute(text("INSERT INTO users (username, hashed_password) VALUES ('sql', 'x')"))
        db.commit()
        assert dict(db.query(User.username, User.peran).all()) == {"orm": "admin", "sql": "admin"}


def test_peran_di_luar_pilihan_ditolak_database_dan_fungsi(db_bersih):
    tambah_akun("satu", "pemilik")
    with SessionLocal() as db:
        with pytest.raises(ValueError, match="Peran harus"):
            peran.atur_peran(db, "satu", "bos")
        with pytest.raises(peran.AkunTidakAda):
            peran.atur_peran(db, "tidak-ada", "admin")
    with SessionLocal() as db:
        with pytest.raises(Exception, match="ck_users_peran|check"):
            db.execute(text("UPDATE users SET peran = 'bos' WHERE username = 'satu'"))
            db.commit()


# ================================================================ manage.py
SANDI = "Sandi-Kuat-123"


def test_manage_atur_peran_end_to_end(db_sementara, tmp_path):
    def manage(*perintah, **env):
        return jalankan_manage(db_sementara.url, tmp_path, *perintah, **env)

    r = manage("siapkan", ADMIN_USERNAME="siti", ADMIN_PASSWORD=SANDI)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "belum ada akun" in r.stdout  # migrasi pada database kosong: belum ada pemilik...
    assert "Akun admin 'siti': dibuat" in r.stdout and "Pemilik usaha: siti" in r.stdout  # ...akun pertama menjadi pemilik
    r = manage("admin", "--username", "budi", "--sandi", SANDI)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Pemilik usaha: siti" in r.stdout  # akun kedua bukan pemilik

    daftar = manage("atur-peran", "--daftar")
    assert daftar.returncode == 0, daftar.stdout + daftar.stderr
    baris = [b.split() for b in daftar.stdout.splitlines() if b.strip() and b.split()[0].isdigit()]
    assert baris == [["1", "siti", "pemilik"], ["2", "budi", "admin"]]

    def peran_di_db():
        with db_sementara.engine.connect() as k:
            return dict(k.execute(text("SELECT username, peran FROM users")).all())

    r = manage("atur-peran", "budi", "pemilik")  # pemilik diganti tanpa SQL: angkat dulu...
    assert r.returncode == 0 and "sekarang berperan pemilik" in r.stdout, r.stdout + r.stderr
    assert "Pemilik usaha: siti, budi" in r.stdout
    assert manage("atur-peran", "budi", "pemilik").stdout.count("sudah berperan pemilik") == 1  # diulang: tidak ada yang berubah
    r = manage("atur-peran", "siti", "admin")  # ...baru turunkan yang lama
    assert r.returncode == 0, r.stdout + r.stderr
    assert peran_di_db() == {"siti": "admin", "budi": "pemilik"}

    r = manage("atur-peran", "budi", "admin")  # pemilik terakhir: ditolak
    assert r.returncode == 1 and "satu-satunya pemilik" in r.stdout, r.stdout + r.stderr
    assert peran_di_db() == {"siti": "admin", "budi": "pemilik"}
    r = manage("atur-peran", "tidak-ada", "admin")
    assert r.returncode == 1 and "tidak ada" in r.stdout
    assert manage("atur-peran", "budi", "bos").returncode == 2  # argparse menolak peran di luar pilihan
    r = manage("atur-peran")
    assert r.returncode == 1 and "Pemakaian" in r.stdout
    assert SANDI not in r.stdout + r.stderr

    with db_sementara.engine.connect() as k:  # perubahan peran tercatat di log; yang ditolak tidak
        log = k.execute(text("SELECT oleh, aksi, objek, ringkasan FROM log_aktivitas ORDER BY id")).all()
    assert [tuple(b[:3]) for b in log] == [("manage.py", "atur_peran", "akun:budi"), ("manage.py", "atur_peran", "akun:siti")]
    assert log[0][3] == "Peran akun 'budi' diubah dari admin menjadi pemilik." and SANDI not in str(log)


def test_manage_cek_melaporkan_sistem_tanpa_pemilik(db_sementara, tmp_path):
    env = dict(ADMIN_USERNAME="siti", ADMIN_PASSWORD=SANDI)
    assert jalankan_manage(db_sementara.url, tmp_path, "siapkan", **env).returncode == 0
    ok = jalankan_manage(db_sementara.url, tmp_path, "cek", **env)
    assert "Pemilik usaha: siti" in ok.stdout, ok.stdout + ok.stderr

    with db_sementara.engine.begin() as k:  # SQL mentah melewati penjaga ORM: persis keadaan yang harus terdeteksi
        k.execute(text("UPDATE users SET peran = 'admin'"))
    r = jalankan_manage(db_sementara.url, tmp_path, "cek", **env)
    assert r.returncode == 1 and "Tidak ada akun PEMILIK" in r.stdout and "atur-peran USERNAME pemilik" in r.stdout, r.stdout
    s = jalankan_manage(db_sementara.url, tmp_path, "siapkan", **env)
    assert "Belum ada akun PEMILIK" in s.stdout  # siapkan juga memperingatkan
    assert jalankan_manage(db_sementara.url, tmp_path, "atur-peran", "siti", "pemilik").returncode == 0
    assert "Pemilik usaha: siti" in jalankan_manage(db_sementara.url, tmp_path, "cek", **env).stdout


# ================================================================ migrasi
def _isi_akun_lama(db_sementara):
    """Tiga akun seperti di instalasi lama (skema sebelum P16): id 1 = yang pertama dibuat."""
    with db_sementara.engine.begin() as k:
        k.execute(text("INSERT INTO users (username, hashed_password) VALUES ('siti', 'x'), ('andi', 'x'), ('budi', 'x')"))


def _peran_sql(db_sementara) -> dict:
    with db_sementara.engine.connect() as k:
        return dict(k.execute(text("SELECT username, peran FROM users")).all())


def _punya_check(db_sementara) -> bool:
    with db_sementara.engine.connect() as k:
        return bool(k.execute(text(
            "SELECT COUNT(*) FROM information_schema.table_constraints WHERE table_schema = DATABASE() AND table_name = 'users' "
            "AND constraint_name = 'ck_users_peran' AND constraint_type = 'CHECK'"
        )).scalar_one())


def test_migrasi_peran_naik_turun_naik(db_sementara):
    _alembic(db_sementara, "upgrade", REVISI_P1)
    _isi_akun_lama(db_sementara)
    assert ("users", "peran") not in _kolom_dan_tabel(db_sementara)[0]

    keluaran = _alembic(db_sementara, "upgrade", "head")
    _p16_sudah_terpasang(db_sementara)
    assert "Peran akun: 'siti' adalah PEMILIK" in keluaran  # dilaporkan akun mana yang menjadi pemilik
    assert _peran_sql(db_sementara) == {"siti": "pemilik", "andi": "admin", "budi": "admin"}  # id terkecil
    kolom, tabel = _kolom_dan_tabel(db_sementara)
    assert ("users", "peran") in kolom and "log_aktivitas" in tabel
    assert {c for t, c in kolom if t == "log_aktivitas"} == {"id", "waktu", "oleh", "aksi", "objek", "ringkasan"}
    assert {"ix_log_aktivitas_waktu", "ix_log_aktivitas_aksi_waktu"} <= _nama_indeks(db_sementara)
    assert _punya_check(db_sementara)
    with pytest.raises(Exception, match="ck_users_peran|check"):  # CHECK di database menolak peran di luar pilihan
        with db_sementara.engine.begin() as k:
            k.execute(text("UPDATE users SET peran = 'bos' WHERE username = 'siti'"))
    assert "No new upgrade operations detected" in _alembic(db_sementara, "check")  # head = model, tanpa selisih

    _alembic(db_sementara, "downgrade", REVISI_P1)  # downgrade() berfungsi dan tidak menyentuh akun
    assert _versi(db_sementara) == REVISI_P1
    kolom, tabel = _kolom_dan_tabel(db_sementara)
    assert ("users", "peran") not in kolom and "log_aktivitas" not in tabel and not _punya_check(db_sementara)
    with db_sementara.engine.connect() as k:
        assert k.execute(text("SELECT COUNT(*) FROM users")).scalar_one() == 3

    _alembic(db_sementara, "upgrade", "head")  # naik lagi: hasil sama
    _p16_sudah_terpasang(db_sementara)
    assert _peran_sql(db_sementara) == {"siti": "pemilik", "andi": "admin", "budi": "admin"}
    assert "No new upgrade operations detected" in _alembic(db_sementara, "check")


def test_migrasi_peran_idempoten_dan_tidak_mengembalikan_pemilik_yang_sudah_diganti(db_sementara):
    """Migrasi yang terhenti di tengah (kolom dan tabel sudah ada, versi belum tercatat) bisa dijalankan ulang tanpa galat dan tanpa
    mengembalikan pemilik ke id terkecil."""
    _alembic(db_sementara, "upgrade", REVISI_P1)
    _isi_akun_lama(db_sementara)
    _alembic(db_sementara, "upgrade", "head")
    with db_sementara.engine.begin() as k:  # pemilik sudah diganti lewat atur-peran
        k.execute(text("UPDATE users SET peran = 'pemilik' WHERE username = 'andi'"))
        k.execute(text("UPDATE users SET peran = 'admin' WHERE username = 'siti'"))
        k.execute(text("INSERT INTO log_aktivitas (waktu, oleh, aksi, ringkasan) VALUES ('2026-11-21 03:00:00', 'manage.py', 'atur_peran', 'ada')"))
        k.execute(text("DROP INDEX ix_log_aktivitas_aksi_waktu ON log_aktivitas"))  # satu indeks hilang di tengah jalan

    _alembic(db_sementara, "stamp", REVISI_P1)  # seolah-olah versi belum tercatat
    _alembic(db_sementara, "upgrade", "head")  # tidak ada galat "duplicate column" / "already exists"
    _p16_sudah_terpasang(db_sementara)
    assert _peran_sql(db_sementara) == {"siti": "admin", "andi": "pemilik", "budi": "admin"}
    assert "ix_log_aktivitas_aksi_waktu" in _nama_indeks(db_sementara)  # yang hilang dilengkapi
    with db_sementara.engine.connect() as k:
        assert k.execute(text("SELECT COUNT(*) FROM log_aktivitas")).scalar_one() == 1  # isi log tidak tersentuh
    assert "No new upgrade operations detected" in _alembic(db_sementara, "check")


def test_migrasi_peran_pada_database_tanpa_akun(db_sementara):
    keluaran = _alembic(db_sementara, "upgrade", "head")
    assert "belum ada akun" in keluaran
    with db_sementara.engine.connect() as k:
        assert k.execute(text("SELECT COUNT(*) FROM users")).scalar_one() == 0
    _alembic(db_sementara, "downgrade", REVISI_P1)
    _alembic(db_sementara, "upgrade", "head")
    _p16_sudah_terpasang(db_sementara)


def test_cek_pesanan_merupakan_rute_publik_berdasarkan_nomor_telepon(klien):
    """Rute pencarian riwayat tidak memerlukan sesi admin; cukup nomor telepon/WhatsApp di body."""
    respons = klien.post("/order/cek", json={"no_telepon": "081234567890"})
    assert respons.status_code == 404
    assert respons.json() == {"detail": "Pesanan tidak ditemukan. Periksa kembali nomor telepon / WhatsApp Anda."}
    assert respons.headers.get("cache-control") == "no-store"
