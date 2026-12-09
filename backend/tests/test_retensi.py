"""P18: retensi pembeli/kontak, dry-run bawaan, batas kalender, dan larangan menyentuh buku permanen."""
from datetime import datetime

import pytest
import re

from sqlalchemy import event

from app import retensi, waktu
from app.database import SessionLocal, engine
from app.models import LogAktivitas, Order, PesanKontak, PenghapusanData, RekapBulanan
from app.penghapusan_data import terapkan_penghapusan_tercatat
from tests.test_buku_penjualan import bekukan, buku, pesanan_terverifikasi

NAMA = "Budi Santoso"
TELEPON = "081234567890"


def _pesan_kontak(tanggal):
    with SessionLocal() as db:
        row = PesanKontak(nama=NAMA, kontak=TELEPON, subjek="Pertanyaan", pesan="Tolong hubungi saya", tanggal=tanggal)
        db.add(row)
        db.commit()
        return row.id


def _aktifkan_penerapan(monkeypatch):
    monkeypatch.setenv("RETENSI_KEPUTUSAN_PEMILIK", "true")
    monkeypatch.setenv("RETENSI_KONSULTAN_TERVERIFIKASI", "true")
    monkeypatch.setenv("RETENSI_KONSULTAN_REFERENSI", "Notulen konsultasi 2026-11-20")


def _buat_rekap():
    with SessionLocal() as db:
        db.add(RekapBulanan(
            bulan="2024-01", penjualan=35000, pembatalan=0, bersih=35000, ongkir=10000,
            total_diterima=45000, pesanan_terjual=1, pesanan_dibatalkan=0, pcs_bersih=1,
            jumlah_baris_buku=1, id_buku_terakhir=1, checksum="a" * 64,
            ditutup_oleh="admin", ditutup_pada=datetime(2024, 2, 1, 0, 0, 0),
        ))
        db.commit()


def _rekap_semua():
    with SessionLocal() as db:
        return [
            (r.bulan, r.penjualan, r.pembatalan, r.bersih, r.ongkir, r.total_diterima,
             r.pesanan_terjual, r.pesanan_dibatalkan, r.pcs_bersih, r.jumlah_baris_buku,
             r.id_buku_terakhir, r.checksum, r.ditutup_oleh, r.ditutup_pada)
            for r in db.query(RekapBulanan).order_by(RekapBulanan.bulan).all()
        ]


def test_dry_run_tidak_mengubah_apa_pun(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2024, 1, 1, 2)
    order = pesanan_terverifikasi(klien, admin, varian["id"], jumlah=2, ongkir=5000)
    kontak_id = _pesan_kontak(datetime(2024, 1, 1, 2))
    buku_sebelum = buku()
    bekukan(monkeypatch, 2025, 1, 2, 2)

    with SessionLocal() as db:
        hasil_order = retensi.anonimkan_pesanan_lama(db, terapkan=False, bulan=12)
        hasil_kontak = retensi.hapus_pesan_kontak_lama(db, terapkan=False, bulan=12)
        pesanan_db = db.get(Order, order["id"])
        kontak_db = db.get(PesanKontak, kontak_id)
        assert hasil_order["mode"] == "simulasi"
        assert hasil_order["pesanan_perlu_dianonimkan"] == 1
        assert hasil_kontak["pesan_kontak_memenuhi_batas"] == 1
        assert pesanan_db.no_telepon == TELEPON and pesanan_db.nama_pembeli == NAMA
        assert kontak_db is not None and kontak_db.kontak == TELEPON
        assert db.query(PenghapusanData).count() == 0
    assert buku() == buku_sebelum


def test_anonimisasi_tidak_mengubah_angka_buku(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2024, 1, 1, 2)
    order = pesanan_terverifikasi(klien, admin, varian["id"], jumlah=3, ongkir=12500)
    buku_sebelum = buku()
    bekukan(monkeypatch, 2025, 1, 2, 2)
    _aktifkan_penerapan(monkeypatch)

    with SessionLocal() as db:
        hasil = retensi.anonimkan_pesanan_lama(db, terapkan=True, bulan=12)
        assert hasil["pesanan_dianonimkan"] == 1
    with SessionLocal() as db:
        row = db.get(Order, order["id"])
        assert row.nama_pembeli == "Pembeli (anonim)"
        assert row.no_telepon is None and row.nama_jalan is None and row.detail_lainnya is None
    assert buku() == buku_sebelum


def test_batas_12_bulan_tepat_tidak_dianggap_lebih_tua_dan_plus_satu_detik_termasuk(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2024, 1, 1, 2)
    pesanan_terverifikasi(klien, admin, varian["id"], jumlah=1)
    with SessionLocal() as db:
        selesai = db.query(Order).first().tanggal
        assert selesai == datetime(2024, 1, 1, 2)
        # Tepat pada batas 12 bulan: belum lebih tua.
        assert retensi.draf_anonimisasi_pesanan_lama(db, sekarang=datetime(2025, 1, 1, 2), bulan=12)["pesanan_memenuhi_batas"] == 0
        # Satu detik setelah batas: sudah lebih tua.
        assert retensi.draf_anonimisasi_pesanan_lama(db, sekarang=datetime(2025, 1, 1, 2, 0, 1), bulan=12)["pesanan_memenuhi_batas"] == 1


def test_penerapan_dikunci_tanpa_keputusan_pemilik_dan_konfirmasi_konsultan(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2024, 1, 1)
    pesanan_terverifikasi(klien, admin, varian["id"], jumlah=1)
    bekukan(monkeypatch, 2025, 1, 2)
    monkeypatch.delenv("RETENSI_KEPUTUSAN_PEMILIK", raising=False)
    monkeypatch.delenv("RETENSI_KONSULTAN_TERVERIFIKASI", raising=False)
    monkeypatch.delenv("RETENSI_KONSULTAN_REFERENSI", raising=False)
    with SessionLocal() as db:
        with pytest.raises(PermissionError, match="Penerapan retensi dikunci"):
            retensi.anonimkan_pesanan_lama(db, terapkan=True, bulan=12)


def test_pekerjaan_pembersihan_tidak_menyentuh_penjualan(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2024, 1, 1)
    pesanan_terverifikasi(klien, admin, varian["id"], jumlah=4, ongkir=7000)
    _pesan_kontak(datetime(2024, 1, 1))
    _buat_rekap()
    buku_sebelum = buku()
    rekap_sebelum = _rekap_semua()
    bekukan(monkeypatch, 2025, 1, 2)
    _aktifkan_penerapan(monkeypatch)

    perintah_terlarang = []

    def pantau_sql(_conn, _cursor, statement, _parameters, _context, _many):
        sql = " ".join(statement.lower().split())
        m = re.match(r"^(?:update|delete from|truncate table)\s+`?(penjualan|penjualan_item|rekap_bulanan)`?(?:\s|$)", sql)
        if m:
            perintah_terlarang.append(sql[:180])

    event.listen(engine, "before_cursor_execute", pantau_sql)
    try:
        with SessionLocal() as db:
            hasil_order = retensi.anonimkan_pesanan_lama(db, terapkan=True, bulan=12)
            hasil_kontak = retensi.hapus_pesan_kontak_lama(db, terapkan=True, bulan=12)
            assert hasil_order["pesanan_dianonimkan"] == 1
            assert hasil_kontak["pesan_kontak_dihapus"] == 1
    finally:
        event.remove(engine, "before_cursor_execute", pantau_sql)
    assert perintah_terlarang == []
    assert buku() == buku_sebelum
    assert _rekap_semua() == rekap_sebelum


def test_idempoten_dan_log_hanya_memuat_hitungan(klien, varian, admin, monkeypatch):
    bekukan(monkeypatch, 2024, 1, 1)
    order = pesanan_terverifikasi(klien, admin, varian["id"], jumlah=1)
    bekukan(monkeypatch, 2025, 1, 2)
    _aktifkan_penerapan(monkeypatch)
    with SessionLocal() as db:
        pertama = retensi.anonimkan_pesanan_lama(db, terapkan=True, bulan=12)
    with SessionLocal() as db:
        jumlah_audit = db.query(PenghapusanData).count()
        kedua = retensi.anonimkan_pesanan_lama(db, terapkan=True, bulan=12)
        assert kedua["pesanan_dianonimkan"] == 0
        assert db.query(PenghapusanData).count() == jumlah_audit
        logs = db.query(LogAktivitas).filter(LogAktivitas.aksi == "hapus_data_pembeli").all()
        for log in logs:
            gabung = f"{log.objek or ''} {log.ringkasan}"
            assert TELEPON not in gabung and NAMA not in gabung
        assert db.get(Order, order["id"]).no_telepon is None
    assert pertama["pesanan_dianonimkan"] == 1


def test_hapus_pesan_kontak_lama_dry_run_dan_terapkan(klien, monkeypatch):
    bekukan(monkeypatch, 2024, 1, 1)
    kontak_id = _pesan_kontak(datetime(2024, 1, 1))
    bekukan(monkeypatch, 2025, 1, 2)
    with SessionLocal() as db:
        pratinjau = retensi.hapus_pesan_kontak_lama(db, bulan=12)
        assert pratinjau["pesan_kontak_memenuhi_batas"] == 1
        assert db.get(PesanKontak, kontak_id) is not None
    _aktifkan_penerapan(monkeypatch)
    with SessionLocal() as db:
        hasil = retensi.hapus_pesan_kontak_lama(db, terapkan=True, bulan=12)
        assert hasil["pesan_kontak_dihapus"] == 1
        assert db.get(PesanKontak, kontak_id) is None
        log = db.query(LogAktivitas).filter(LogAktivitas.aksi == "hapus_data_pembeli").one()
        assert TELEPON not in log.ringkasan and NAMA not in log.ringkasan


def test_setelah_pulih_menerapkan_ulang_daftar_penghapusan(klien, varian, admin):
    from app.penghapusan_data import anonimisasi, buat_pratinjau

    order = klien.post("/order", json={
        "nama_pembeli": NAMA, "no_telepon": TELEPON, "provinsi": "Jawa Timur", "kota": "Situbondo",
        "kecamatan": "Panji", "kode_pos": "68323", "nama_jalan": "Jalan Lama", "detail_lainnya": "Rumah merah",
        "metode": "kirim", "items": [{"produk_varian_id": varian["id"], "jumlah": 1}],
    })
    assert order.status_code == 200, order.text
    with SessionLocal() as db:
        preview = buat_pratinjau(db, nomor_order=order.json()["id"])
        anonimisasi(db, oleh="admin", alasan="permintaan_subjek", nomor_order=order.json()["id"], target_order_ids=preview.nomor_order, target_pesan_ids=preview.pesan_kontak)
        # Simulasikan pemulihan dump lama: pulihkan kolom identitas, audit P17 tetap dipertahankan.
        row = db.get(Order, order.json()["id"])
        row.nama_pembeli = NAMA
        row.no_telepon = TELEPON
        row.nama_jalan = "Jalan Lama"
        db.commit()
        draf = retensi.pratinjau_penghapusan_tercatat(db)
        assert draf["pesanan_perlu_direplay"] == 1
        hasil = terapkan_penghapusan_tercatat(db)
        assert hasil["pesanan_dianonimkan"] == 1
        assert db.get(Order, order.json()["id"]).no_telepon is None


def test_semua_tahap_final_status_order_diakui_dan_riwayat_hilang_dilewati(monkeypatch):
    from app.models import RiwayatStatusOrder

    tahap = [
        ("dikonfirmasi", "dikonfirmasi", "dikonfirmasi"),
        ("ditolak", "ditolak", "menunggu"),
        ("dibatalkan", "dibatalkan", "menunggu"),
        ("kedaluwarsa", "kedaluwarsa", "menunggu"),
    ]
    waktu_order = datetime(2024, 1, 1, 1)
    with SessionLocal() as db:
        rows = []
        for status, tahap_akhir, status_bayar in tahap:
            order = Order(
                nama_pembeli=NAMA, no_telepon=TELEPON, provinsi="Jawa Timur", kota="Situbondo",
                tanggal=waktu_order, total=1000, ongkir=0, status_konfirmasi=status,
                status_pembayaran=status_bayar,
            )
            db.add(order)
            db.flush()
            db.add(RiwayatStatusOrder(
                nomor_order=order.id, dari_tahap=None, ke_tahap=tahap_akhir,
                waktu=datetime(2024, 1, 1, 2), oleh="tes",
            ))
            rows.append(order.id)
        # Record final tanpa history P2: tidak ditebak dari tanggal order.
        tanpa = Order(
            nama_pembeli=NAMA, no_telepon=TELEPON, provinsi="Jawa Timur", kota="Situbondo",
            tanggal=waktu_order, total=1000, ongkir=0, status_konfirmasi="dibatalkan",
            status_pembayaran="menunggu",
        )
        db.add(tanpa)
        db.commit()
        hasil = retensi.draf_anonimisasi_pesanan_lama(db, sekarang=datetime(2025, 1, 2, 2), bulan=12)
        assert hasil["pesanan_memenuhi_batas"] == 4
        assert hasil["pesanan_tanpa_waktu_selesai_tercatat"] == 1


def test_batas_pesan_kontak_tepat_12_bulan(monkeypatch):
    bekukan(monkeypatch, 2024, 1, 1, 2)
    kontak_id = _pesan_kontak(waktu.sekarang_utc())
    bekukan(monkeypatch, 2025, 1, 1, 2)
    with SessionLocal() as db:
        tepat = retensi.draf_hapus_pesan_kontak_lama(db, bulan=12)
        assert tepat["pesan_kontak_memenuhi_batas"] == 0
        bekukan(monkeypatch, 2025, 1, 1, 2, 0, 1)
        lewat = retensi.draf_hapus_pesan_kontak_lama(db, bulan=12)
        assert lewat["pesan_kontak_memenuhi_batas"] == 1
        assert db.get(PesanKontak, kontak_id) is not None
