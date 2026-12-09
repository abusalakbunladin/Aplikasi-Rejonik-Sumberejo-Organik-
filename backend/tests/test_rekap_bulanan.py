"""P15: rekap bulanan adalah bukti beku dari buku yang selalu dihitung ulang.

Tes membutuhkan MySQL khusus dari conftest.py. Uji perubahan buku dilakukan melalui SQL langsung dengan trigger UPDATE
sementara dilepas, lalu trigger dipasang kembali dalam finally.
"""
from datetime import date, datetime

import pytest
from sqlalchemy import text

from app import pemeriksaan, rekap_bulanan, waktu
from app.database import SessionLocal, engine
from app.models import LogAktivitas, Penjualan, PenjualanItem, RekapBulanan


TRIGGER_UPDATE_BUKU = "penjualan_tolak_ubah"


def _buku(db, nomor, *, jenis="penjualan", tanggal=date(2026, 11, 10), subtotal=100000, ongkir=5000,
          jumlah=2, harga=50000, catatan=None):
    saat = datetime(tanggal.year, tanggal.month, tanggal.day, 5, 0, 0)  # 12.00 WIB
    baris = Penjualan(
        jenis=jenis,
        nomor_order=nomor,
        waktu=saat,
        tanggal_wib=tanggal,
        metode="kirim",
        subtotal=subtotal,
        ongkir=ongkir,
        catatan=catatan,
        items=[PenjualanItem(
            produk_varian_id=1,
            nama_produk="Original",
            berat_kg=1.0,
            harga_satuan=harga,
            jumlah=jumlah,
            kategori="Beras",
        )],
    )
    db.add(baris)
    db.flush()
    return baris


def _ubah_buku_dengan_trigger_dilepas(sql, params=None):
    with engine.begin() as db:
        db.execute(text(f"DROP TRIGGER IF EXISTS `{TRIGGER_UPDATE_BUKU}`"))
    try:
        with engine.begin() as db:
            db.execute(text(sql), params or {})
    finally:
        with engine.begin() as db:
            db.execute(text(
                "CREATE TRIGGER `penjualan_tolak_ubah` BEFORE UPDATE ON `penjualan` "
                "FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Buku penjualan hanya bertambah'"
            ))


def test_tutup_bulan_idempoten_checksum_stabil_dan_peringatan_bila_berbeda(monkeypatch):
    monkeypatch.setattr(waktu, "sekarang_utc", lambda: datetime(2026, 12, 2, 1, 0, 0))
    with SessionLocal() as db:
        _buku(db, 93001, tanggal=date(2026, 11, 10), subtotal=100000, ongkir=5000, jumlah=2, harga=50000)
        _buku(db, 93001, jenis="pembatalan", tanggal=date(2026, 11, 20), subtotal=-100000, ongkir=-5000, jumlah=-2, harga=50000)
        db.commit()
        draf = rekap_bulanan.draf_bulan(db, "2026-11", date(2026, 12, 2))
        draf_ulang = rekap_bulanan.draf_bulan(db, "2026-11", date(2026, 12, 2))
        assert draf["checksum"] == draf_ulang["checksum"]
        assert (draf["penjualan"], draf["pembatalan"], draf["bersih"], draf["ongkir"]) == (100000, -100000, 0, 0)
        assert draf["pesanan_terjual"] == 1 and draf["pesanan_dibatalkan"] == 1

        pertama = rekap_bulanan.tutup_bulan(
            db, "2026-11", "pemilik", draf["checksum"], True, hari_ini=date(2026, 12, 2)
        )
        tersimpan = db.get(RekapBulanan, "2026-11")
        checksum_tetap = tersimpan.checksum
        jumlah_log = db.query(LogAktivitas).filter(LogAktivitas.aksi == "tutup_bulan").count()
        kedua = rekap_bulanan.tutup_bulan(
            db, "2026-11", "pemilik", "f" * 64, hari_ini=date(2026, 12, 2)
        )
        db.refresh(tersimpan)
        assert pertama["sudah_ditutup_sebelumnya"] is False
        assert kedua["sudah_ditutup_sebelumnya"] is True
        assert tersimpan.checksum == checksum_tetap
        assert db.query(RekapBulanan).count() == 1
        assert db.query(LogAktivitas).filter(LogAktivitas.aksi == "tutup_bulan").count() == jumlah_log == 1
        assert rekap_bulanan.cocok_dengan_rekap(draf, tersimpan)


def test_tutup_bulan_berjalan_ditolak():
    with SessionLocal() as db:
        _buku(db, 93002, tanggal=date(2026, 11, 10))
        db.commit()
        with pytest.raises(rekap_bulanan.BulanBerjalan):
            rekap_bulanan.draf_bulan(db, "2026-11", date(2026, 11, 26))


def test_data_isi_ulang_memerlukan_konfirmasi_pemilik(monkeypatch):
    monkeypatch.setattr(waktu, "sekarang_utc", lambda: datetime(2026, 12, 2, 1, 0, 0))
    with SessionLocal() as db:
        _buku(db, 93003, catatan="isi ulang")
        db.commit()
        draf = rekap_bulanan.draf_bulan(db, "2026-11", date(2026, 12, 2))
        assert draf["perkiraan"] is True and draf["jumlah_pesanan_perkiraan"] == 1
        assert "1 pesanan lama diisi ulang" in draf["peringatan_perkiraan"]
        with pytest.raises(rekap_bulanan.PerkiraanBelumDikonfirmasi):
            rekap_bulanan.tutup_bulan(db, "2026-11", "pemilik", draf["checksum"], False, date(2026, 12, 2))
        hasil = rekap_bulanan.tutup_bulan(db, "2026-11", "pemilik", draf["checksum"], True, date(2026, 12, 2))
        assert hasil["sudah_ditutup_sebelumnya"] is False


def test_penutupan_pertama_tetap_meminta_persetujuan_p1_bila_tidak_ada_isi_ulang():
    with SessionLocal() as db:
        _buku(db, 93013, tanggal=date(2026, 10, 10), catatan=None)
        db.commit()
        draf = rekap_bulanan.draf_bulan(db, "2026-10", date(2026, 12, 2))
        syarat = rekap_bulanan.syarat_tutup_pertama(db)
        assert syarat["penutupan_pertama_perlu_konfirmasi"] is True
        assert syarat["bulan_isi_ulang_historis"] == []
        assert "pengayaan P1" in syarat["peringatan_penutupan_pertama"]
        with pytest.raises(rekap_bulanan.PerkiraanBelumDikonfirmasi):
            rekap_bulanan.tutup_bulan(db, "2026-10", "pemilik", draf["checksum"], False, date(2026, 12, 2))
        hasil = rekap_bulanan.tutup_bulan(
            db, "2026-10", "pemilik", draf["checksum"], True, date(2026, 12, 2)
        )
        assert hasil["sudah_ditutup_sebelumnya"] is False


def test_penutupan_pertama_mewajibkan_pemeriksaan_seluruh_bulan_isi_ulang():
    with SessionLocal() as db:
        _buku(db, 93011, tanggal=date(2026, 9, 10), catatan="isi ulang")
        _buku(db, 93012, tanggal=date(2026, 10, 10), catatan=None)
        db.commit()
        draf = rekap_bulanan.draf_bulan(db, "2026-10", date(2026, 12, 2))
        syarat = rekap_bulanan.syarat_tutup_pertama(db)
        assert draf["perkiraan"] is False  # bulan yang dipilih sendiri tidak berisi isi ulang
        assert syarat["penutupan_pertama_perlu_konfirmasi"] is True
        assert syarat["bulan_isi_ulang_historis"] == [{"bulan": "2026-09", "jumlah_pesanan": 1}]
        with pytest.raises(rekap_bulanan.PerkiraanBelumDikonfirmasi):
            rekap_bulanan.tutup_bulan(db, "2026-10", "pemilik", draf["checksum"], False, date(2026, 12, 2))
        hasil = rekap_bulanan.tutup_bulan(
            db, "2026-10", "pemilik", draf["checksum"], True, date(2026, 12, 2)
        )
        assert hasil["sudah_ditutup_sebelumnya"] is False


def test_checksum_berubah_dan_pemeriksaan_mendeteksi_perubahan_buku_lama(monkeypatch):
    monkeypatch.setattr(waktu, "sekarang_utc", lambda: datetime(2026, 12, 2, 1, 0, 0))
    with SessionLocal() as db:
        jual = _buku(db, 93004, subtotal=100000, jumlah=2, harga=50000)
        db.commit()
        draf_awal = rekap_bulanan.draf_bulan(db, "2026-11", date(2026, 12, 2))
        rekap_bulanan.tutup_bulan(db, "2026-11", "pemilik", draf_awal["checksum"], True, date(2026, 12, 2))
        _ubah_buku_dengan_trigger_dilepas(
            "UPDATE penjualan SET subtotal = 99000 WHERE id = :id", {"id": jual.id}
        )
        # Perubahan SQL dilakukan melalui koneksi terpisah; kosongkan identity map agar ORM membaca nilai database terbaru.
        db.expire_all()
        draf_baru = rekap_bulanan.draf_bulan(db, "2026-11", date(2026, 12, 2))
        assert draf_baru["checksum"] != draf_awal["checksum"]
        hasil = pemeriksaan.cek_bulan_ditutup(db)
        assert hasil.status == "temuan"
        assert "2026-11" in hasil.detail


def test_bulan_tertutup_tidak_bisa_dibuka_kembali():
    with SessionLocal() as db:
        _buku(db, 93005)
        db.commit()
        draf = rekap_bulanan.draf_bulan(db, "2026-11", date(2026, 12, 2))
        rekap_bulanan.tutup_bulan(db, "2026-11", "pemilik", draf["checksum"], True, hari_ini=date(2026, 12, 2))
        # ORM menolak perubahan dan endpoint tidak menyediakan operasi reopen.
        rekap = db.get(RekapBulanan, "2026-11")
        rekap.bersih = 1
        with pytest.raises(RuntimeError, match="Rekap bulanan hanya bertambah"):
            db.flush()


def test_catch_up_mencakup_semua_bulan_yang_timer_nya_terlewat():
    with SessionLocal() as db:
        _buku(db, 93006, tanggal=date(2026, 9, 2))
        _buku(db, 93007, tanggal=date(2026, 11, 2))
        db.commit()
        assert rekap_bulanan.daftar_bulan_belum_ditutup(db, date(2026, 12, 2)) == [
            "2026-09", "2026-10", "2026-11",
        ]
        draf_oktober = rekap_bulanan.draf_bulan(db, "2026-10", date(2026, 12, 2))
        assert draf_oktober["jumlah_baris_buku"] == 0
        assert draf_oktober["checksum"] == rekap_bulanan.draf_bulan(db, "2026-10", date(2026, 12, 2))["checksum"]


def test_endpoint_tutup_bulan_hanya_pemilik_dan_bulan_berjalan_422(klien, admin, admin_biasa, monkeypatch):
    monkeypatch.setattr(waktu, "sekarang_utc", lambda: datetime(2026, 12, 2, 1, 0, 0))
    with SessionLocal() as db:
        _buku(db, 93008)
        db.commit()
        draf = rekap_bulanan.draf_bulan(db, "2026-11", date(2026, 12, 2))
    assert klien.get("/laporan/tutup-bulan/2026-11").status_code == 401
    respons = klien.get("/laporan/tutup-bulan/2026-11", headers=admin)
    assert respons.status_code == 200, respons.text
    payload = {"checksum": draf["checksum"], "konfirmasi_perkiraan": True}
    assert klien.post("/laporan/tutup-bulan/2026-11", json=payload, headers=admin_biasa).status_code == 403
    tertutup = klien.post("/laporan/tutup-bulan/2026-11", json=payload, headers=admin)
    assert tertutup.status_code == 200, tertutup.text
    berjalan = klien.post("/laporan/tutup-bulan/2026-12", json=payload, headers=admin)
    assert berjalan.status_code == 422


def test_laporan_tahunan_menampilkan_status_ditutup_dan_peringatan_checksum(klien, admin, monkeypatch):
    """Angka laporan tetap dihitung ulang; bukti hanya menentukan status dan peringatan."""
    monkeypatch.setattr(waktu, "sekarang_utc", lambda: datetime(2026, 11, 26, 5, 0, 0))
    with SessionLocal() as db:
        jual = _buku(
            db, 93009, tanggal=date(2026, 10, 10), subtotal=100000, ongkir=5000, jumlah=2, harga=50000
        )
        id_jual = int(jual.id)
        db.commit()
        draf = rekap_bulanan.draf_bulan(db, "2026-10", date(2026, 11, 26))
        rekap_bulanan.tutup_bulan(
            db, "2026-10", "pemilik", draf["checksum"], True, hari_ini=date(2026, 11, 26)
        )

    respons = klien.get("/laporan/penjualan-bulanan?tahun=2026", headers=admin)
    assert respons.status_code == 200, respons.text
    row = next(x for x in respons.json()["data"] if x["bulan"] == "2026-10")
    assert row["status"] == "ditutup"
    assert row["rekap_cocok"] is True
    assert row["rekap_peringatan"] is False
    assert row["bersih"] == 100000  # angka berasal dari buku yang dihitung ulang

    _ubah_buku_dengan_trigger_dilepas(
        "UPDATE penjualan SET subtotal = 99000 WHERE id = :id", {"id": id_jual}
    )
    respons_berubah = klien.get("/laporan/penjualan-bulanan?tahun=2026", headers=admin)
    assert respons_berubah.status_code == 200, respons_berubah.text
    row_berubah = next(x for x in respons_berubah.json()["data"] if x["bulan"] == "2026-10")
    assert row_berubah["status"] == "ditutup"
    assert row_berubah["rekap_cocok"] is False
    assert row_berubah["rekap_peringatan"] is True
    assert row_berubah["bersih"] == 99000


def test_post_menolak_checksum_draf_yang_sudah_kedaluwarsa(klien, admin, monkeypatch):
    monkeypatch.setattr(waktu, "sekarang_utc", lambda: datetime(2026, 11, 26, 5, 0, 0))
    with SessionLocal() as db:
        jual = _buku(db, 93010, tanggal=date(2026, 10, 10))
        id_jual = int(jual.id)
        db.commit()
        draf = rekap_bulanan.draf_bulan(db, "2026-10", date(2026, 11, 26))

    _ubah_buku_dengan_trigger_dilepas(
        "UPDATE penjualan SET subtotal = subtotal - 1000 WHERE id = :id", {"id": id_jual}
    )
    respons = klien.post(
        "/laporan/tutup-bulan/2026-10",
        json={"checksum": draf["checksum"], "konfirmasi_perkiraan": False},
        headers=admin,
    )
    assert respons.status_code == 409
    assert "Data buku berubah" in respons.json()["detail"]
    with SessionLocal() as db:
        assert db.get(RekapBulanan, "2026-10") is None
