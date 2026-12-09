"""P3 (tahap 2c): snapshot stok harian, perintah `manage.py tutup-hari`, migrasi ee9cbb01878e, dan berkas timer systemd.

Semua tes berjalan di MySQL uji (lihat conftest.py dan README-TES.md). Waktu dibekukan lewat `bekukan` (helper P1):
`waktu.sekarang_utc()` dibaca SEKALI per run oleh `tutup_hari.buat_konteks()`. Catatan kalender yang dipakai di sini:
WIB = UTC+7, jadi 17.05 UTC tanggal D adalah 00.05 WIB tanggal D+1, yaitu jam jadwal timer, dan saat itu yang ditutup
adalah hari D (stok AKHIR hari D).
"""
import re
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app import bootstrap, tutup_hari, waktu
from app.database import SessionLocal
from app.models import Pengaturan, Produk, ProdukVarian, SnapshotStok

# Helper tahap 1 dan P1 dipakai ulang (tes ini bukan paket, jadi diimpor langsung dari berkas tetangganya).
from test_buku_penjualan import (
    REVISI_P1, KOLOM_P1, _alembic, _kepala_skrip, _kolom_dan_tabel, _versi, batalkan, bekukan, buku, pesanan_terverifikasi,
)
from test_migrasi_mysql import _env as _env_database

BACKEND = Path(__file__).resolve().parents[1]
RAIZ = BACKEND.parent
DEPLOY = RAIZ / "deploy"
REVISI_SNAPSHOT = "ee9cbb01878e"
KOLOM_SNAPSHOT = {"id", "tanggal_wib", "produk_varian_id", "nama_produk", "berat_kg", "harga", "stok", "diambil_pada", "susulan"}


# ---------------------------------------------------------------- bantu
def langkah_snapshot():
    """Hanya langkah snapshot: tes P3 tidak boleh bergantung pada langkah yang kelak ditambah prompt lain (mis. P14)."""
    return [l for l in tutup_hari.LANGKAH if l.nama == "snapshot-stok"]


def tutup(monkeypatch, tahun, bulan, hari, jam=17, menit=5, detik=0):
    """Jalankan langkah snapshot seperti timer pada waktu UTC yang dibekukan (bawaan 17.05 UTC = 00.05 WIB hari berikutnya)."""
    bekukan(monkeypatch, tahun, bulan, hari, jam, menit, detik)
    konteks = tutup_hari.buat_konteks()
    gagal = [(h.nama, h.ringkasan) for h in tutup_hari.jalankan_semua(konteks, langkah_snapshot()) if not h.berhasil]
    assert not gagal, gagal
    return konteks.data["snapshot-stok"]


def foto(tanggal=None):
    """Isi snapshot_stok sebagai daftar kamus, urut (tanggal, varian)."""
    with SessionLocal() as db:
        q = db.query(SnapshotStok).order_by(SnapshotStok.tanggal_wib, SnapshotStok.produk_varian_id)
        if tanggal is not None:
            q = q.filter(SnapshotStok.tanggal_wib == tanggal)
        return [
            dict(
                id=r.id, tanggal=r.tanggal_wib, varian=r.produk_varian_id, nama=r.nama_produk, berat=r.berat_kg, harga=r.harga,
                stok=r.stok, diambil=r.diambil_pada, susulan=bool(r.susulan),
            )
            for r in q.all()
        ]


def hitung_unik() -> tuple[int, int]:
    """(jumlah baris, jumlah pasangan tanggal+varian yang berbeda)."""
    with SessionLocal() as db:
        return (
            db.execute(text("SELECT COUNT(*) FROM snapshot_stok")).scalar_one(),
            db.execute(text("SELECT COUNT(*) FROM (SELECT 1 FROM snapshot_stok GROUP BY tanggal_wib, produk_varian_id) t")).scalar_one(),
        )


def penanda():
    with SessionLocal() as db:
        baris = db.get(Pengaturan, tutup_hari.KUNCI_TERAKHIR_DITUTUP)
        return None if baris is None else baris.nilai


def atur_stok(varian_id, stok):
    with SessionLocal() as db:
        db.execute(text("UPDATE produk_varian SET stok = :s WHERE id = :i"), {"s": stok, "i": varian_id})
        db.commit()


def banyak_varian(jumlah, nama="Massal"):
    with SessionLocal() as db:
        produk = Produk(nama=nama)
        db.add(produk)
        db.flush()
        db.add_all([ProdukVarian(produk_id=produk.id, berat=1.0 + i / 100, harga=1000 + i, stok=i) for i in range(jumlah)])
        db.commit()
        return produk.id


def kosongkan_foto():
    with SessionLocal() as db:
        db.execute(text("TRUNCATE TABLE snapshot_stok"))
        db.execute(text("DELETE FROM pengaturan"))
        db.commit()


# ---------------------------------------------------------------- tes wajib P3
def test_snapshot_harian_idempoten_dan_catch_up_menandai_susulan(klien, varian, admin, monkeypatch):
    v = varian["id"]
    # Senin 2 Nov: satu pesanan terverifikasi (3 pcs) -> stok 47.
    bekukan(monkeypatch, 2026, 11, 2, 3)
    o = pesanan_terverifikasi(klien, admin, v, 3)

    # Timer pertama: 2 Nov 17.05 UTC = 3 Nov 00.05 WIB. Yang ditutup adalah hari 2 Nov (stok AKHIR 2 Nov).
    h1 = tutup(monkeypatch, 2026, 11, 2)
    assert h1.hari == [date(2026, 11, 2)] and h1.susulan == [] and h1.baris_baru == 1
    (baris1,) = foto()
    assert (baris1["tanggal"], baris1["varian"], baris1["nama"], baris1["berat"], baris1["harga"], baris1["stok"]) == (date(2026, 11, 2), v, "Original", 1.0, 35000, 47)
    assert baris1["diambil"] == datetime(2026, 11, 2, 17, 5, 0)  # waktu ambil APA ADANYA (00.05 WIB), bukan tengah malam
    assert baris1["diambil"] != datetime(2026, 11, 2, 17, 0, 0) and baris1["susulan"] is False

    # Dijalankan lagi pada detik yang sama, lalu siang harinya: tidak menggandakan dan tidak mengubah baris aslinya.
    for ulang in ((2026, 11, 2, 17, 5, 0), (2026, 11, 3, 5, 0, 0)):
        h = tutup(monkeypatch, *ulang)
        assert h.hari == [] and h.baris_baru == 0
        assert foto() == [baris1]

    # Hari berikutnya stok berubah (pembatalan, stok kembali -> 50). Foto 2 Nov tetap 47; foto 3 Nov memuat 50.
    bekukan(monkeypatch, 2026, 11, 3, 3)
    assert batalkan(klien, admin, o["id"], kembalikan_stok=True).status_code == 200
    h2 = tutup(monkeypatch, 2026, 11, 3)
    assert h2.hari == [date(2026, 11, 3)] and h2.susulan == []
    assert [(b["tanggal"], b["stok"], b["susulan"]) for b in foto()] == [(date(2026, 11, 2), 47, False), (date(2026, 11, 3), 50, False)]
    assert foto(date(2026, 11, 2)) == [baris1]  # baris lama utuh, termasuk id dan diambil_pada

    # Server mati 4-6 Nov; tugas baru jalan lagi 7 Nov 05.00 UTC (12.00 WIB). Tiga hari terlewat dikejar, semuanya susulan.
    atur_stok(v, 40)
    h3 = tutup(monkeypatch, 2026, 11, 7, 5, 0, 0)
    assert h3.hari == [date(2026, 11, 4), date(2026, 11, 5), date(2026, 11, 6)] and h3.susulan == h3.hari
    susulan = foto()[2:]
    assert [(b["tanggal"], b["stok"], b["susulan"]) for b in susulan] == [(date(2026, 11, d), 40, True) for d in (4, 5, 6)]
    assert {b["diambil"] for b in susulan} == {datetime(2026, 11, 7, 5, 0, 0)}  # waktu pembuatan aslinya, bukan akhir hari yang dikejar
    assert foto(date(2026, 11, 3))[0]["susulan"] is False  # yang tepat waktu tidak ikut berubah

    # Run normal berikutnya (7 Nov 17.05 UTC) menutup 7 Nov dan kembali tepat waktu. Total: 6 hari, tanpa ganda.
    h4 = tutup(monkeypatch, 2026, 11, 7)
    assert h4.hari == [date(2026, 11, 7)] and h4.susulan == []
    assert hitung_unik() == (6, 6)
    assert penanda() == "2026-11-07"


def test_dua_pemanggilan_beruntun_tidak_menggandakan_baris(varian, monkeypatch):
    banyak_varian(4)
    pertama = tutup(monkeypatch, 2026, 11, 2)
    awal = foto()
    assert pertama.baris_baru == 5 and len(awal) == 5
    for _ in range(3):
        assert tutup(monkeypatch, 2026, 11, 2).baris_baru == 0
        assert foto() == awal  # id, stok, dan diambil_pada tidak berubah
    assert hitung_unik() == (5, 5)


def test_dua_proses_serentak_tidak_menggandakan_baris(varian, monkeypatch):
    """Dua thread dengan sesi masing-masing (tiruan --workers 2, atau timer yang bertumpuk dengan jalan manual): tiap baris
    ditulis tepat satu kali, tidak ada yang hilang, dan tidak ada galat."""
    banyak_varian(120)  # bersama varian bawaan: 121 varian
    bekukan(monkeypatch, 2026, 11, 5, 5)  # 12.00 WIB 5 Nov; penanda di 1 Nov -> hari 2, 3, 4 Nov dikejar
    hari_dikejar, total = 3, 3 * 121

    for putaran in range(6):
        kosongkan_foto()
        with SessionLocal() as db:
            db.add(Pengaturan(kunci=tutup_hari.KUNCI_TERAKHIR_DITUTUP, nilai="2026-11-01"))
            db.commit()
        gerbang = threading.Barrier(2)

        def kerja():
            gerbang.wait()  # keduanya mulai bersamaan
            konteks = tutup_hari.buat_konteks()
            hasil = tutup_hari.jalankan_semua(konteks, langkah_snapshot())
            assert all(h.berhasil for h in hasil), [h.ringkasan for h in hasil]
            return konteks.data["snapshot-stok"]

        with ThreadPoolExecutor(2) as pool:
            hasil = [f.result(timeout=120) for f in [pool.submit(kerja), pool.submit(kerja)]]
        assert [h.hari for h in hasil] == [[date(2026, 11, d) for d in (2, 3, 4)]] * 2, f"putaran {putaran}"
        assert hitung_unik() == (total, total), f"putaran {putaran}"
        assert sum(h.baris_baru for h in hasil) == total, f"putaran {putaran}: ada baris ditulis dua kali atau terlewat"
        assert sum(h.baris_sudah_ada for h in hasil) == total  # yang tidak ditulis suatu proses = yang ditulis proses lain
        assert penanda() == "2026-11-04"


def test_baris_yang_sudah_ditulis_proses_lain_dilewati_tanpa_ditimpa(varian, monkeypatch):
    """Tiruan balapan: proses B membaca keadaan SEBELUM proses A commit (penanda masih 1 Nov), lalu A menulis varian pertama
    untuk 2 Nov dan commit. INSERT IGNORE milik B melewati baris itu tanpa galat dan tanpa menimpanya."""
    v = varian["id"]
    lain = banyak_varian(1, "Lain")  # varian kedua
    with SessionLocal() as db:
        v2 = db.query(ProdukVarian).filter(ProdukVarian.produk_id == lain).one().id
        db.execute(text(
            "INSERT INTO snapshot_stok(tanggal_wib, produk_varian_id, nama_produk, berat_kg, harga, stok, diambil_pada, susulan) "
            "VALUES ('2026-11-02', :v, 'Dari Proses Lain', 9, 1, 999, '2026-11-02 17:00:30', 0)"
        ), {"v": v})
        db.add(Pengaturan(kunci=tutup_hari.KUNCI_TERAKHIR_DITUTUP, nilai="2026-11-01"))  # keadaan yang dibaca B
        db.commit()
    h = tutup(monkeypatch, 2026, 11, 2)
    assert (h.hari, h.baris_baru, h.baris_sudah_ada) == ([date(2026, 11, 2)], 1, 1)
    baris = {b["varian"]: b for b in foto()}
    assert baris[v]["stok"] == 999 and baris[v]["nama"] == "Dari Proses Lain"  # tidak ditimpa
    assert baris[v2]["stok"] == 0 and baris[v2]["diambil"] == datetime(2026, 11, 2, 17, 5, 0)  # yang belum ada tetap ditulis
    assert penanda() == "2026-11-02"


def test_penanda_adalah_sumber_kebenaran_dan_foto_hanya_cadangan_bila_penanda_hilang(varian, monkeypatch):
    banyak_varian(2)
    # satu baris foto tertulis sendirian untuk 5 Nov (mis. disisipkan tangan), tanpa penanda: dipakai sebagai cadangan
    with SessionLocal() as db:
        db.execute(text(
            "INSERT INTO snapshot_stok(tanggal_wib, produk_varian_id, nama_produk, berat_kg, harga, stok, diambil_pada, susulan) "
            "VALUES ('2026-11-05', 1, 'X', 1, 1, 1, '2026-11-06 17:05:00', 0)"
        ))
        db.commit()
        assert tutup_hari.terakhir_ditutup(db) == date(2026, 11, 5)
        db.add(Pengaturan(kunci=tutup_hari.KUNCI_TERAKHIR_DITUTUP, nilai="2026-11-02"))
        db.commit()
        assert tutup_hari.terakhir_ditutup(db) == date(2026, 11, 2)  # penanda ada: dialah yang menentukan, bukan foto yang lebih baru
        db.execute(text("UPDATE pengaturan SET nilai = 'bukan-tanggal' WHERE kunci = :k"), {"k": tutup_hari.KUNCI_TERAKHIR_DITUTUP})
        db.commit()
        assert tutup_hari.terakhir_ditutup(db) == date(2026, 11, 5)  # penanda rusak: jatuh ke foto terakhir


# ---------------------------------------------------------------- varian baru dan terhapus, salinan
def test_varian_baru_dan_varian_terhapus_ditangani(klien, varian, admin, monkeypatch):
    lama = varian["id"]
    tutup(monkeypatch, 2026, 11, 2)
    assert [b["varian"] for b in foto(date(2026, 11, 2))] == [lama]

    # Varian baru muncul mulai foto berikutnya (tidak dikarang mundur); nama dan harga varian lama diganti.
    with SessionLocal() as db:
        baru_produk = Produk(nama="Beras Baru")
        db.add(baru_produk)
        db.flush()
        baru = ProdukVarian(produk_id=baru_produk.id, berat=5.0, harga=170000, stok=8)
        db.add(baru)
        db.get(Produk, varian["produk_id"]).nama = "Original Premium"
        db.execute(text("UPDATE produk_varian SET harga = 36000 WHERE id = :i"), {"i": lama})
        db.commit()
        baru_id = baru.id
    tutup(monkeypatch, 2026, 11, 3)
    assert [b["varian"] for b in foto(date(2026, 11, 2))] == [lama]
    lama_2nov = foto(date(2026, 11, 2))[0]
    assert (lama_2nov["nama"], lama_2nov["harga"]) == ("Original", 35000)  # salinan saat itu: ganti nama/harga tidak mengubahnya
    tiga_nov = {b["varian"]: b for b in foto(date(2026, 11, 3))}
    assert set(tiga_nov) == {lama, baru_id}
    assert (tiga_nov[lama]["nama"], tiga_nov[lama]["harga"]) == ("Original Premium", 36000)
    assert (tiga_nov[baru_id]["nama"], tiga_nov[baru_id]["berat"], tiga_nov[baru_id]["harga"], tiga_nov[baru_id]["stok"]) == ("Beras Baru", 5.0, 170000, 8)

    # Varian lama dihapus lewat API: tidak ditolak oleh foto, dan foto lama tetap ada. Foto berikutnya tidak memuatnya.
    r = klien.delete(f"/produk-varian/{lama}", headers=admin)
    assert r.status_code == 200, r.text
    tutup(monkeypatch, 2026, 11, 4)
    assert [b["varian"] for b in foto(date(2026, 11, 4))] == [baru_id]
    assert {b["varian"] for b in foto(date(2026, 11, 2))} == {lama} and {b["varian"] for b in foto(date(2026, 11, 3))} == {lama, baru_id}
    with SessionLocal() as db:
        assert db.get(ProdukVarian, lama) is None
        # produk_varian_id sengaja bukan foreign key: tidak ada kunci asing dari snapshot_stok ke mana pun
        assert db.execute(text(
            "SELECT COUNT(*) FROM information_schema.key_column_usage WHERE table_schema = DATABASE() "
            "AND table_name = 'snapshot_stok' AND referenced_table_name IS NOT NULL"
        )).scalar_one() == 0


def test_varian_baru_ikut_baris_susulan_dengan_stok_saat_diambil(varian, monkeypatch):
    """Batas yang diketahui: varian yang dibuat SESUDAH hari yang terlewat tetap ikut di baris susulan hari itu, karena
    varian tidak mencatat kapan dibuat. Barisnya sudah bertanda susulan: stoknya stok saat diambil, bukan stok hari itu."""
    tutup(monkeypatch, 2026, 11, 2)
    baru = banyak_varian(1, "Dibuat Kemudian")
    h = tutup(monkeypatch, 2026, 11, 5, 5, 0, 0)  # hari 3 dan 4 Nov terlewat
    assert h.susulan == [date(2026, 11, 3), date(2026, 11, 4)]
    with SessionLocal() as db:
        id_baru = db.query(ProdukVarian).filter(ProdukVarian.produk_id == baru).one().id
    assert [(b["tanggal"], b["susulan"]) for b in foto() if b["varian"] == id_baru] == [(date(2026, 11, 3), True), (date(2026, 11, 4), True)]


def test_katalog_kosong_menggeser_penanda_tanpa_membuat_baris_hantu(monkeypatch):
    h = tutup(monkeypatch, 2026, 11, 2)  # belum ada varian sama sekali
    assert h.hari == [date(2026, 11, 2)] and h.varian == 0 and h.baris_baru == 0 and foto() == []
    assert penanda() == "2026-11-02"  # hari itu tetap dianggap sudah diproses

    banyak_varian(2)  # varian dibuat sesudahnya
    h = tutup(monkeypatch, 2026, 11, 3)
    assert h.hari == [date(2026, 11, 3)]  # 2 Nov tidak dikejar ulang
    assert {b["tanggal"] for b in foto()} == {date(2026, 11, 3)} and len(foto()) == 2


def test_stok_kosong_di_database_dicatat_nol(varian, monkeypatch):
    # Hasilnya sama dengan atau tanpa konversi eksplisit di kode (MySQL mengubah NULL jadi 0 di bawah IGNORE); tes ini menjaga hasilnya.
    with SessionLocal() as db:
        db.execute(text("UPDATE produk_varian SET stok = NULL WHERE id = :i"), {"i": varian["id"]})
        db.commit()
    tutup(monkeypatch, 2026, 11, 2)
    assert foto()[0]["stok"] == 0


def test_katalog_besar_ditulis_per_potongan_tanpa_baris_hilang(varian, monkeypatch):
    monkeypatch.setattr(tutup_hari, "UKURAN_POTONGAN", 7)
    banyak_varian(19)  # 20 varian
    with SessionLocal() as db:
        db.add(Pengaturan(kunci=tutup_hari.KUNCI_TERAKHIR_DITUTUP, nilai="2026-11-01"))
        db.commit()
    h = tutup(monkeypatch, 2026, 11, 4, 5, 0, 0)  # 2 dan 3 Nov
    assert (len(h.hari), h.varian, h.baris_baru) == (2, 20, 40)
    assert hitung_unik() == (40, 40)


# ---------------------------------------------------------------- hari mana yang ditutup
@pytest.mark.parametrize(
    "utc, ditutup",
    [
        ((2026, 11, 2, 16, 59, 59), date(2026, 11, 1)),  # 23.59.59 WIB 2 Nov: hari 2 Nov belum berakhir
        ((2026, 11, 2, 17, 0, 0), date(2026, 11, 2)),  # 00.00.00 WIB 3 Nov: 2 Nov baru saja berakhir
        ((2026, 11, 3, 10, 0, 0), date(2026, 11, 2)),  # 17.00 WIB 3 Nov: hari berjalan tidak pernah ditutup
        ((2026, 10, 31, 17, 5, 0), date(2026, 10, 31)),  # stok akhir Oktober: diambil 00.05 WIB 1 Nov, berlabel 31 Okt
    ],
)
def test_hanya_hari_yang_sudah_berakhir_ditutup_dan_bertanggal_hari_itu(varian, monkeypatch, utc, ditutup):
    h = tutup(monkeypatch, *utc)
    assert h.hari == [ditutup]
    assert {b["tanggal"] for b in foto()} == {ditutup}


def test_run_pertama_hanya_menutup_kemarin_walau_ada_riwayat_penjualan_lama(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2026, 9, 1, 3)
    pesanan_terverifikasi(klien, admin, varian["id"], 2)  # buku sudah berisi sejak September
    assert buku()[0]["tanggal_wib"] == date(2026, 9, 1)
    h = tutup(monkeypatch, 2026, 11, 20, 4, 0, 0)  # 11.00 WIB 20 Nov
    assert h.hari == [date(2026, 11, 19)]  # masa lalu sebelum tutup-hari pertama tidak dikarang
    assert hitung_unik() == (1, 1)
    assert foto()[0]["susulan"] is True  # 11 jam setelah hari itu berakhir: stok saat diambil, bukan stok akhir 19 Nov


@pytest.mark.parametrize(
    "utc, susulan",
    [
        ((2026, 11, 2, 17, 0, 0), False),  # tepat saat hari berakhir
        ((2026, 11, 2, 17, 5, 0), False),  # jadwal timer
        ((2026, 11, 2, 18, 0, 0), False),  # tepat di batas toleransi satu jam
        ((2026, 11, 2, 18, 0, 1), True),  # sedetik lewat batas
        ((2026, 11, 3, 5, 0, 0), True),  # siang harinya
    ],
)
def test_batas_toleransi_susulan(varian, monkeypatch, utc, susulan):
    tutup(monkeypatch, *utc)
    (baris,) = foto()
    assert baris["susulan"] is susulan and baris["diambil"] == datetime(*utc)


def test_penanda_tidak_pernah_mundur(varian):
    with SessionLocal() as db:
        tutup_hari._geser_penanda(db, date(2026, 11, 10))
        tutup_hari._geser_penanda(db, date(2026, 11, 3))  # proses yang lambat tidak boleh memundurkan
        tutup_hari._geser_penanda(db, date(2026, 11, 12))
        db.commit()
    assert penanda() == "2026-11-12"


# ---------------------------------------------------------------- foto menurut kejadian nyata
def test_foto_stok_akhir_hari_mengikuti_penjualan_dan_tidak_berubah_sesudahnya(klien, varian, admin, monkeypatch):
    v = varian["id"]
    bekukan(monkeypatch, 2026, 10, 30, 3)
    pesanan_terverifikasi(klien, admin, v, 5)  # 30 Okt: stok 45
    tutup(monkeypatch, 2026, 10, 31)  # menutup 31 Okt (stok akhir Oktober), diambil 00.05 WIB 1 Nov
    bekukan(monkeypatch, 2026, 11, 2, 3)
    pesanan_terverifikasi(klien, admin, v, 10)  # penjualan November: stok 35
    tutup(monkeypatch, 2026, 11, 2)
    akhir_oktober = foto(date(2026, 10, 31))
    assert [b["stok"] for b in akhir_oktober] == [45]  # "stok akhir Oktober" bisa dibaca kembali walau stok sekarang 35
    assert akhir_oktober[0]["diambil"] == datetime(2026, 10, 31, 17, 5, 0)
    with SessionLocal() as db:
        assert db.get(ProdukVarian, v).stok == 35


# ---------------------------------------------------------------- bentuk tabel
def test_snapshot_stok_unik_per_tanggal_dan_varian_di_level_database():
    def baris(tanggal, v):
        return SnapshotStok(tanggal_wib=tanggal, produk_varian_id=v, nama_produk="X", berat_kg=1, harga=1, stok=1, diambil_pada=datetime(2026, 11, 3, 17, 5))

    with SessionLocal() as db:
        db.add(baris(date(2026, 11, 2), 1))
        db.commit()
    with SessionLocal() as db:
        db.add(baris(date(2026, 11, 2), 1))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        db.add(baris(date(2026, 11, 3), 1))  # tanggal lain, varian sama: boleh
        db.add(baris(date(2026, 11, 2), 2))  # varian lain, tanggal sama: boleh
        db.commit()
    assert hitung_unik() == (3, 3)


def test_snapshot_stok_tidak_bisa_diubah_atau_dihapus_lewat_orm(varian, monkeypatch):
    tutup(monkeypatch, 2026, 11, 2)
    sebelum = foto()
    with SessionLocal() as db:
        db.query(SnapshotStok).one().stok = 1
        with pytest.raises(RuntimeError, match="hanya bertambah"):
            db.commit()
        db.rollback()
        db.delete(db.query(SnapshotStok).one())
        with pytest.raises(RuntimeError, match="hanya bertambah"):
            db.commit()
        db.rollback()
    assert foto() == sebelum


def test_snapshot_stok_tanpa_data_pribadi_pembeli():
    kolom = {c.name for c in SnapshotStok.__table__.columns}
    assert kolom == KOLOM_SNAPSHOT
    assert not kolom & {"nama_pembeli", "no_telepon", "kecamatan", "kode_pos", "nama_jalan", "detail_lainnya", "alamat", "provinsi", "kota"}


# ---------------------------------------------------------------- daftar langkah
def test_langkah_baru_mudah_ditambah_dan_satu_langkah_gagal_tidak_menghentikan_yang_lain(varian, monkeypatch):
    daftar = langkah_snapshot()
    monkeypatch.setattr(tutup_hari, "LANGKAH", daftar)  # daftar tersendiri: tes tidak mengotori daftar sungguhan
    lihat = []

    @tutup_hari.langkah("rusak")
    def rusak(konteks):
        raise ValueError("sengaja gagal")

    @tutup_hari.langkah("sesudah-snapshot")
    def sesudah(konteks):
        lihat.append((konteks.hari_ini, konteks.kemarin, konteks.data["snapshot-stok"].baris_baru))  # hasil langkah 1 tersedia
        return "ok"

    assert [l.nama for l in tutup_hari.LANGKAH] == ["snapshot-stok", "rusak", "sesudah-snapshot"]  # urutan = urutan didaftarkan
    bekukan(monkeypatch, 2026, 11, 2, 17, 5)
    hasil = tutup_hari.jalankan_semua()  # tanpa argumen: memakai daftar LANGKAH
    assert [(h.nama, h.berhasil) for h in hasil] == [("snapshot-stok", True), ("rusak", False), ("sesudah-snapshot", True)]
    assert "ValueError: sengaja gagal" in hasil[1].ringkasan
    assert lihat == [(date(2026, 11, 3), date(2026, 11, 2), 1)]
    assert len(foto()) == 1  # snapshot tetap tertulis walau langkah sesudahnya gagal


def test_snapshot_stok_langkah_pertama_dan_nama_langkah_unik():
    nama = [l.nama for l in tutup_hari.LANGKAH]
    assert nama[0] == "snapshot-stok" and len(nama) == len(set(nama))  # langkah lain (P14) boleh ditambah di belakangnya


def test_tidak_ada_modul_aplikasi_yang_mengimpor_tutup_hari():
    """Tugas harian hanya boleh dijalankan oleh timer lewat manage.py, bukan di worker Uvicorn."""
    pemakai = []
    for berkas in (BACKEND / "app").rglob("*.py"):
        if berkas.name == "tutup_hari.py":
            continue
        if re.search(r"^\s*(from\s+app\.tutup_hari\s+import|from\s+app\s+import\s+[^#\n]*\btutup_hari\b|import\s+app\.tutup_hari)", berkas.read_text(encoding="utf-8"), re.M):
            pemakai.append(str(berkas.relative_to(BACKEND)))
    assert pemakai == []
    assert "tutup_hari" not in (BACKEND / "app" / "kedaluwarsa.py").read_text(encoding="utf-8")
    assert "tutup_hari" not in (BACKEND / "app" / "main.py").read_text(encoding="utf-8")


# ---------------------------------------------------------------- perintah manage.py tutup-hari
def _env_manage(url, tmp_path):
    return _env_database(
        url, SECRET_KEY="kunci-uji-" + "x" * 40, APP_ENV="development", UPLOAD_DIR=str(tmp_path / "uploads"),
        RATE_LIMIT_AKTIF="false", CAPTCHA_AKTIF="false",
    )


def _siapkan_database_dengan_varian(db, tmp_path, jumlah=5):
    _alembic(db, "upgrade", "head")
    with db.engine.begin() as k:
        k.execute(text("INSERT INTO produk(nama) VALUES ('Uji')"))
        for i in range(jumlah):
            k.execute(text("INSERT INTO produk_varian(produk_id, berat, harga, stok) VALUES (1, :b, :h, :s)"), {"b": 1 + i, "h": 1000 * (i + 1), "s": i})


def _sandi_db(db) -> str:
    from sqlalchemy.engine import make_url

    return make_url(db.url).password


def _manage(db, tmp_path, *argumen):
    return subprocess.run([sys.executable, "manage.py", "tutup-hari", *argumen], cwd=BACKEND, env=_env_manage(db.url, tmp_path), capture_output=True, text=True, timeout=240)


def _jumlah_foto(db) -> tuple[int, int]:
    with db.engine.connect() as k:
        return (
            k.execute(text("SELECT COUNT(*) FROM snapshot_stok")).scalar_one(),
            k.execute(text("SELECT COUNT(*) FROM (SELECT 1 FROM snapshot_stok GROUP BY tanggal_wib, produk_varian_id) t")).scalar_one(),
        )


def test_manage_tutup_hari_membuat_foto_dan_aman_diulang(db_sementara, tmp_path):
    _siapkan_database_dengan_varian(db_sementara, tmp_path, 5)
    r1 = _manage(db_sementara, tmp_path)
    assert r1.returncode == 0, r1.stdout + r1.stderr
    assert "[ OK ] snapshot-stok: ditutup" in r1.stdout and "5 varian, 5 baris baru" in r1.stdout
    assert "Traceback" not in r1.stdout + r1.stderr and _sandi_db(db_sementara) not in r1.stdout + r1.stderr
    assert _jumlah_foto(db_sementara) == (5, 5)

    r2 = _manage(db_sementara, tmp_path)  # dijalankan dua kali: tidak menggandakan
    assert r2.returncode == 0, r2.stdout + r2.stderr
    assert "tidak ada hari yang perlu ditutup" in r2.stdout
    assert _jumlah_foto(db_sementara) == (5, 5)


def test_dua_proses_manage_serentak_tidak_menggandakan_baris(db_sementara, tmp_path):
    """Dua proses Python sungguhan (bukan thread) menjalankan `manage.py tutup-hari` bersamaan pada database yang sama."""
    _siapkan_database_dengan_varian(db_sementara, tmp_path, 40)
    hari_ini = waktu.tanggal_wib(waktu.sekarang_utc())
    penanda_awal = date.fromordinal(hari_ini.toordinal() - 4).isoformat()  # kemarin, 2 hari, dan 3 hari lalu dikejar
    for putaran in range(3):
        with db_sementara.engine.begin() as k:
            k.execute(text("TRUNCATE TABLE snapshot_stok"))
            k.execute(text("DELETE FROM pengaturan"))
            k.execute(text("INSERT INTO pengaturan(kunci, nilai) VALUES ('tutup_hari_terakhir', :n)"), {"n": penanda_awal})
        proses = [
            subprocess.Popen([sys.executable, "manage.py", "tutup-hari"], cwd=BACKEND, env=_env_manage(db_sementara.url, tmp_path), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            for _ in range(2)
        ]
        keluaran = [p.communicate(timeout=240) for p in proses]
        assert [p.returncode for p in proses] == [0, 0], keluaran
        assert _jumlah_foto(db_sementara) == (3 * 40, 3 * 40), f"putaran {putaran}"  # 3 hari x 40 varian, tanpa ganda


def test_manage_tutup_hari_menolak_database_yang_belum_dimigrasi(db_sementara, tmp_path):
    r = _manage(db_sementara, tmp_path)  # database kosong: tidak ada tabel
    keluaran = r.stdout + r.stderr
    assert r.returncode == 1, keluaran
    assert "python manage.py siapkan" in keluaran and "snapshot_stok" in keluaran
    assert "Traceback" not in keluaran
    with db_sementara.engine.connect() as k:  # tidak ada yang dibuat diam-diam
        assert k.execute(text("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE()")).scalar_one() == 0


def test_manage_tutup_hari_kode_keluar_1_bila_ada_langkah_gagal(varian, monkeypatch, capsys):
    import manage

    monkeypatch.setattr(tutup_hari, "LANGKAH", [*langkah_snapshot(), tutup_hari.Langkah("rusak", lambda konteks: 1 / 0)])
    bekukan(monkeypatch, 2026, 11, 2, 17, 5)
    kode = manage.perintah_tutup_hari()
    keluar = capsys.readouterr().out
    assert kode == 1
    assert "[ OK ] snapshot-stok" in keluar and "[GAGAL] rusak: ZeroDivisionError" in keluar
    assert len(foto()) == 1  # snapshot tetap tertulis


# ---------------------------------------------------------------- migrasi
def test_migrasi_snapshot_naik_turun_naik_dan_aman_diulang(db_sementara):
    from alembic.script import ScriptDirectory

    skrip = ScriptDirectory.from_config(bootstrap._konfigurasi_alembic())
    assert skrip.get_revision(REVISI_SNAPSHOT).down_revision == REVISI_P1  # satu berkas, tepat di atas migrasi P1
    assert len(skrip.get_heads()) == 1

    _alembic(db_sementara, "upgrade", "head")
    assert _versi(db_sementara) == _kepala_skrip()  # sejak rilis gabungan 1.2.0 head adalah revisi penyatu cabang, bukan REVISI_SNAPSHOT
    assert REVISI_SNAPSHOT in {r.revision for r in skrip.iterate_revisions(_kepala_skrip(), REVISI_P1)}  # tetapi P3 ada di riwayatnya
    kolom, tabel = _kolom_dan_tabel(db_sementara)
    assert "snapshot_stok" in tabel and {c for t, c in kolom if t == "snapshot_stok"} == KOLOM_SNAPSHOT
    with db_sementara.engine.connect() as k:
        indeks = k.execute(text(
            "SELECT column_name FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'snapshot_stok' "
            "AND index_name = 'uq_snapshot_stok_tanggal_varian' AND non_unique = 0 ORDER BY seq_in_index"
        )).scalars().all()
    assert indeks == ["tanggal_wib", "produk_varian_id"]  # kunci unik yang menjaga INSERT IGNORE
    assert "No new upgrade operations detected" in _alembic(db_sementara, "check")

    with db_sementara.engine.begin() as k:
        k.execute(text("INSERT INTO snapshot_stok(tanggal_wib, produk_varian_id, nama_produk, berat_kg, harga, stok, diambil_pada, susulan) VALUES ('2026-11-02', 1, 'X', 1, 1, 1, '2026-11-02 17:05:00', 0)"))
    _alembic(db_sementara, "downgrade", REVISI_P1)  # downgrade() berfungsi: hanya tabel snapshot yang hilang
    assert _versi(db_sementara) == REVISI_P1
    kolom, tabel = _kolom_dan_tabel(db_sementara)
    assert "snapshot_stok" not in tabel and KOLOM_P1 <= kolom and {"penjualan", "penjualan_item"} <= tabel

    _alembic(db_sementara, "upgrade", "head")  # naik lagi: tabel baru dan kosong
    assert _versi(db_sementara) == _kepala_skrip()
    with db_sementara.engine.connect() as k:
        assert k.execute(text("SELECT COUNT(*) FROM snapshot_stok")).scalar_one() == 0
    assert "No new upgrade operations detected" in _alembic(db_sementara, "check")

    # Migrasi yang pernah terhenti di tengah (tabel sudah ada tetapi versi belum tercatat): naik lagi tanpa galat "already exists".
    with db_sementara.engine.begin() as k:
        k.execute(text("INSERT INTO snapshot_stok(tanggal_wib, produk_varian_id, nama_produk, berat_kg, harga, stok, diambil_pada, susulan) VALUES ('2026-11-03', 1, 'X', 1, 1, 1, '2026-11-03 17:05:00', 0)"))
    _alembic(db_sementara, "stamp", REVISI_P1)
    _alembic(db_sementara, "upgrade", "head")
    assert _versi(db_sementara) == _kepala_skrip()
    with db_sementara.engine.connect() as k:
        assert k.execute(text("SELECT COUNT(*) FROM snapshot_stok")).scalar_one() == 1  # isinya tidak disentuh


# ---------------------------------------------------------------- berkas deploy dan dokumen
def _isi_unit(nama):
    return (DEPLOY / nama).read_text(encoding="utf-8")


def _baris_unit(nama):
    return [b.strip() for b in _isi_unit(nama).splitlines() if b.strip() and not b.strip().startswith("#")]


def test_unit_service_tutup_hari_oneshot_dengan_tanda_pengganti():
    baris = _baris_unit("rejonik-tutup-hari.service")
    assert "Type=oneshot" in baris
    assert "User=__USER__" in baris and "WorkingDirectory=__BACKEND__" in baris
    assert "ExecStart=__PYTHON__ __BACKEND__/manage.py tutup-hari" in baris
    # tanda yang sama dengan rejonik-backend.service (deploy.sh mengisinya lewat sed)
    assert {"User=__USER__", "WorkingDirectory=__BACKEND__"} <= set(_baris_unit("rejonik-backend.service"))
    assert not [b for b in baris if b.startswith("Restart=")]  # oneshot yang gagal diulang hari berikutnya lewat catch-up, bukan diputar ulang


def test_unit_timer_tutup_hari_00_05_wib_dengan_persistent():
    baris = _baris_unit("rejonik-tutup-hari.timer")
    assert "OnCalendar=*-*-* 17:05:00 UTC" in baris  # 17.05 UTC = 00.05 WIB
    assert "Persistent=true" in baris  # jadwal yang terlewat dijalankan begitu server hidup lagi
    assert "WantedBy=timers.target" in baris


@pytest.mark.skipif(shutil.which("systemd-analyze") is None, reason="systemd-analyze tidak ada di mesin ini")
def test_jadwal_timer_valid_menurut_systemd_dan_jatuh_pada_00_05_wib():
    ekspresi = next(b.split("=", 1)[1] for b in _baris_unit("rejonik-tutup-hari.timer") if b.startswith("OnCalendar="))
    r = subprocess.run(["systemd-analyze", "calendar", ekspresi, "--iterations=3"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(re.findall(r"17:05:00 UTC", r.stdout)) >= 3


def test_deploy_sh_memasang_kedua_unit_dan_sintaksnya_benar():
    isi = (DEPLOY / "deploy.sh").read_text(encoding="utf-8")
    assert 'TIMER_HARIAN="rejonik-tutup-hari"' in isi
    assert 'for unit in "$TIMER_HARIAN.service" "$TIMER_HARIAN.timer"' in isi  # kedua unit disalin
    assert 'sudo tee "/etc/systemd/system/$unit"' in isi and "__USER__" in isi and "__PYTHON__" in isi
    assert 'systemctl enable "$TIMER_HARIAN.timer"' in isi and 'systemctl restart "$TIMER_HARIAN.timer"' in isi
    assert isi.index("daemon-reload") < isi.index('systemctl enable "$TIMER_HARIAN.timer"')  # unit baru dibaca dulu
    assert "manage.py tutup-hari" in isi  # run pertama setelah pemasangan
    assert "\r" not in isi  # akhir baris LF (.gitattributes)
    if shutil.which("bash"):
        r = subprocess.run(["bash", "-n", str(DEPLOY / "deploy.sh")], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("unit", ["rejonik-tutup-hari.service", "rejonik-tutup-hari.timer"])
def test_unit_tutup_hari_tidak_menyisakan_tanda_setelah_diisi_seperti_deploy_sh(unit):
    """deploy.sh hanya mengganti __USER__, __BACKEND__, __PYTHON__ (sed). Tanda lain yang tersisa akan sampai ke systemd."""
    terisi = _isi_unit(unit).replace("__USER__", "pemilik").replace("__BACKEND__", "/srv/rejonik/backend").replace("__PYTHON__", "/srv/rejonik/.venv/bin/python")
    assert "__" not in terisi
    assert "\r" not in terisi  # LF, bukan CRLF (.gitattributes: *.service)


def test_keamanan_md_menjelaskan_pemasangan_timer_ubuntu_dan_task_scheduler():
    isi = (RAIZ / "docs" / "KEAMANAN.md").read_text(encoding="utf-8")
    for kata in ("systemctl enable --now", "systemctl list-timers", "Task Scheduler", "manage.py tutup-hari", "rejonik-tutup-hari.timer"):
        assert kata in isi, kata
