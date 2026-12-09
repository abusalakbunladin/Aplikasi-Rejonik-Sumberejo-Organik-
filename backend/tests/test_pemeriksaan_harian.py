"""P14: trigger MySQL, tujuh pemeriksaan harian, dan endpoint lencana.

Semua pengujian database memakai MySQL khusus tes dari conftest.py. Kerusakan uji dibuat lewat INSERT/UPDATE SQL langsung;
trigger buku hanya dilepas sementara pada tes yang memang harus menguji hilangnya trigger, lalu dipasang kembali di finally.
"""
from datetime import date, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app import pemeriksaan, waktu
from app.database import SessionLocal, engine
from app.models import (
    HasilPemeriksaan,
    Order,
    Penjualan,
    PenjualanItem,
    Pengaturan,
    RiwayatStatusOrder,
    SnapshotStok,
)


def _order(db, *, status_konfirmasi="dikonfirmasi", status_pembayaran="dikonfirmasi", dibayar_pada=None):
    baris = Order(
        nama_pembeli="Pembeli Uji",
        no_telepon="081234567890",
        status_konfirmasi=status_konfirmasi,
        status_pembayaran=status_pembayaran,
        dibayar_pada=dibayar_pada,
        total=100,
        ongkir=10,
        metode="kirim",
    )
    db.add(baris)
    db.flush()
    return baris


def _buku(db, nomor, *, jenis="penjualan", subtotal=100, ongkir=10, jumlah=2, harga=50, waktu_bayar=None, tanggal=None):
    saat = waktu_bayar or datetime(2026, 11, 20, 5, 0, 0)
    tanggal = tanggal if tanggal is not None else waktu.tanggal_wib(saat)
    baris = Penjualan(
        jenis=jenis,
        nomor_order=nomor,
        waktu=saat,
        tanggal_wib=tanggal,
        metode="kirim",
        subtotal=subtotal,
        ongkir=ongkir,
        provinsi="Jawa Timur",
        kota="Situbondo",
        dipesan_pada=datetime(2026, 11, 19, 5, 0, 0),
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


def test_trigger_menolak_update_dan_delete_langsung_tetapi_insert_berjalan():
    """Trigger DB harus menolak DML langsung, tanpa menghalangi INSERT; TRUNCATE tetap dapat dipakai fixture tes."""
    with engine.begin() as db:
        id_jual = db.execute(text(
            "INSERT INTO penjualan (jenis, nomor_order, waktu, tanggal_wib, metode, subtotal, ongkir) "
            "VALUES ('penjualan', 91001, '2026-11-20 05:00:00', '2026-11-20', 'kirim', 100, 10)"
        )).lastrowid
        id_item = db.execute(text(
            "INSERT INTO penjualan_item (penjualan_id, produk_varian_id, nama_produk, berat_kg, harga_satuan, jumlah) "
            "VALUES (:p, 1, 'Original', 1.0, 50, 2)"
        ), {"p": id_jual}).lastrowid

    perintah_terlarang = (
        "UPDATE penjualan SET subtotal = 99 WHERE id = :id",
        "DELETE FROM penjualan WHERE id = :id",
        "UPDATE penjualan_item SET jumlah = 1 WHERE id = :id",
        "DELETE FROM penjualan_item WHERE id = :id",
    )
    for sql in perintah_terlarang:
        with engine.connect() as db:
            with pytest.raises(DBAPIError, match="Buku penjualan hanya bertambah"):
                db.execute(text(sql), {"id": id_item if "penjualan_item" in sql else id_jual})

    # INSERT setelah uji penolakan masih berhasil.
    with engine.begin() as db:
        id_baru = db.execute(text(
            "INSERT INTO penjualan (jenis, nomor_order, waktu, tanggal_wib, metode, subtotal, ongkir) "
            "VALUES ('penjualan', 91002, '2026-11-20 05:00:00', '2026-11-20', 'kirim', 200, 0)"
        )).lastrowid
        db.execute(text(
            "INSERT INTO penjualan_item (penjualan_id, produk_varian_id, nama_produk, berat_kg, harga_satuan, jumlah) "
            "VALUES (:p, 1, 'Original', 1.0, 100, 2)"
        ), {"p": id_baru})

    # Seperti conftest.py: TRUNCATE bukan DELETE dan tidak menjalankan trigger.
    with engine.begin() as db:
        db.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        db.execute(text("TRUNCATE TABLE penjualan_item"))
        db.execute(text("TRUNCATE TABLE penjualan"))
        db.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
    with engine.connect() as db:
        assert db.execute(text(
            "SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE()"
        )).scalar_one() == 6


def test_pemeriksaan_harian_mendeteksi_pesanan_terverifikasi_tanpa_baris_buku():
    with SessionLocal() as db:
        _order(db, dibayar_pada=datetime(2026, 11, 20, 5, 0, 0))
        db.commit()
        hasil = pemeriksaan.cek_pesanan_terverifikasi(db)
        assert hasil.status == "temuan"
        assert "tidak memiliki tepat satu" in hasil.detail


def test_pemeriksaan_subtotal_dan_pembatalan_mendeteksi_invers_yang_tidak_persis():
    with SessionLocal() as db:
        asal = _buku(db, 92001, subtotal=100, ongkir=10, jumlah=2, harga=50)
        # Subtotal dan ongkir negatif benar, tetapi komposisi item tidak meniadakan item penjualan asal.
        db.add(Penjualan(
            jenis="pembatalan", nomor_order=92001, waktu=datetime(2026, 11, 21, 5),
            tanggal_wib=date(2026, 11, 21), metode="kirim", subtotal=-100, ongkir=-10,
            provinsi=asal.provinsi, kota=asal.kota, dipesan_pada=asal.dipesan_pada,
            items=[PenjualanItem(produk_varian_id=1, nama_produk="Original", berat_kg=1.0, harga_satuan=100, jumlah=-1, kategori="Beras")],
        ))
        db.commit()
        hasil = pemeriksaan.cek_subtotal_dan_pembatalan(db)
        assert hasil.status == "temuan"
        assert "tidak menjadi invers persis" in hasil.detail


def test_pemeriksaan_pembatalan_setelah_dibayar_mendeteksi_baris_hilang():
    with SessionLocal() as db:
        order = _order(db, status_konfirmasi="dibatalkan", dibayar_pada=datetime(2026, 11, 20, 5))
        db.add(RiwayatStatusOrder(
            nomor_order=order.id, dari_tahap="dikonfirmasi", ke_tahap="dibatalkan",
            waktu=datetime(2026, 11, 21, 5), oleh="pemilik",
        ))
        db.commit()
        hasil = pemeriksaan.cek_pembatalan_setelah_dibayar(db)
        assert hasil.status == "temuan"
        assert f"#{order.id}" in hasil.detail


def test_pemeriksaan_waktu_mendeteksi_dibayar_pada_kosong_dan_tanggal_wib_salah():
    with SessionLocal() as db:
        order = _order(db, dibayar_pada=None)
        _buku(
            db, order.id, subtotal=100, ongkir=0, jumlah=2, harga=50,
            waktu_bayar=datetime(2026, 11, 20, 5), tanggal=date(2026, 11, 21),
        )
        db.commit()
        hasil = pemeriksaan.cek_waktu_pembayaran_dan_wib(db)
        assert hasil.status == "temuan"
        assert "tanpa dibayar_pada" in hasil.detail
        assert "tanggal_wib bukan tanggal waktu +7 jam" in hasil.detail


def test_pemeriksaan_rekap_bulan_p15_lulus_bila_belum_ada_bulan_ditutup():
    with SessionLocal() as db:
        hasil = pemeriksaan.cek_bulan_ditutup(db)
        assert hasil.status == "lulus"
        assert "0 rekap bulan" in hasil.detail


def test_pemeriksaan_stok_mendeteksi_saldo_negatif_dan_selisih_mutasi(varian):
    with engine.begin() as db:
        db.execute(text("UPDATE produk_varian SET stok = -1 WHERE id = :id"), {"id": varian["id"]})
    with SessionLocal() as db:
        hasil = pemeriksaan.cek_stok_dan_mutasi(db)
        assert hasil.status == "temuan"
        assert "stok negatif" in hasil.detail

    with engine.begin() as db:
        db.execute(text("UPDATE produk_varian SET stok = 49 WHERE id = :id"), {"id": varian["id"]})
    with SessionLocal() as db:
        hasil = pemeriksaan.cek_stok_dan_mutasi(db)
        assert hasil.status == "temuan"
        assert "tidak sama dengan stok_sesudah" in hasil.detail


def test_pemeriksaan_stok_mendeteksi_varian_terhapus_dengan_saldo_tersisa(varian):
    # Simulasi kerusakan database: varian fisiknya hilang, tetapi baris mutasi terakhir bukan saldo nol.
    with engine.begin() as db:
        db.execute(text("DELETE FROM produk_varian WHERE id = :id"), {"id": varian["id"]})
    with SessionLocal() as db:
        hasil = pemeriksaan.cek_stok_dan_mutasi(db)
        assert hasil.status == "temuan"
        assert "varian yang sudah tidak ada" in hasil.detail


def test_pemeriksaan_snapshot_mendeteksi_celah_dan_trigger_yang_dilepas(varian):
    nama_trigger = "penjualan_tolak_hapus"
    with SessionLocal() as db:
        for hari in (date(2026, 11, 1), date(2026, 11, 3)):
            db.add(SnapshotStok(
                tanggal_wib=hari, produk_varian_id=varian["id"], nama_produk="Original", berat_kg=1.0,
                harga=35000, stok=50, diambil_pada=datetime(2026, 11, 4, 0), susulan=False,
            ))
        pengaturan = db.get(Pengaturan, "tutup_hari_terakhir")
        if pengaturan is None:
            db.add(Pengaturan(kunci="tutup_hari_terakhir", nilai="2026-11-03"))
        else:
            pengaturan.nilai = "2026-11-03"
        db.commit()

    with engine.begin() as db:
        db.execute(text(f"DROP TRIGGER `{nama_trigger}`"))
    try:
        with SessionLocal() as db:
            hasil = pemeriksaan.cek_snapshot_dan_trigger(db)
            assert hasil.status == "temuan"
            assert "2026-11-02" in hasil.detail
            assert nama_trigger in hasil.detail
    finally:
        with engine.begin() as db:
            db.execute(text(
                "CREATE TRIGGER `penjualan_tolak_hapus` BEFORE DELETE ON `penjualan` "
                "FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Buku penjualan hanya bertambah'"
            ))


def test_pemeriksaan_snapshot_mengabaikan_hari_katalog_kosong_di_antara_varian(varian):
    """Hari tanpa varian aktif tidak memerlukan baris snapshot, tetapi hari varian ada tetap harus difoto."""
    with engine.begin() as db:
        lama = int(varian["id"])
        produk_id = int(varian["produk_id"])
        # Varian lama aktif sampai 1 Nov, dihapus 2 Nov.
        db.execute(text(
            "UPDATE mutasi_stok SET waktu = '2026-11-01 12:00:00', tanggal_wib = '2026-11-01' "
            "WHERE produk_varian_id = :id AND jenis = 'saldo_awal'"
        ), {"id": lama})
        db.execute(text(
            "INSERT INTO mutasi_stok (waktu, tanggal_wib, produk_varian_id, jenis, jumlah, stok_sesudah, rujukan_jenis, rujukan_id, oleh) "
            "VALUES ('2026-11-02 12:00:00', '2026-11-02', :id, 'varian_dihapus', -50, 0, 'varian', :id, 'tes')"
        ), {"id": lama})
        db.execute(text("DELETE FROM produk_varian WHERE id = :id"), {"id": lama})
        db.execute(text(
            "INSERT INTO produk_varian (produk_id, berat, harga, stok) VALUES (:produk, 2, 40000, 5)"
        ), {"produk": produk_id})
        baru = int(db.execute(text("SELECT LAST_INSERT_ID()")).scalar_one())
        db.execute(text(
            "INSERT INTO mutasi_stok (waktu, tanggal_wib, produk_varian_id, jenis, jumlah, stok_sesudah, rujukan_jenis, rujukan_id, oleh) "
            "VALUES ('2026-11-04 12:00:00', '2026-11-04', :id, 'saldo_awal', 5, 5, 'varian', :id, 'tes')"
        ), {"id": baru})
        db.execute(text(
            "INSERT INTO snapshot_stok (tanggal_wib, produk_varian_id, nama_produk, berat_kg, harga, stok, diambil_pada, susulan) "
            "VALUES ('2026-11-01', :lama, 'Original', 1, 35000, 50, '2026-11-02 00:05:00', 0), "
            "('2026-11-04', :baru, 'Original baru', 2, 40000, 5, '2026-11-05 00:05:00', 0)"
        ), {"lama": lama, "baru": baru})
        db.execute(text(
            "INSERT INTO pengaturan (kunci, nilai) VALUES ('tutup_hari_terakhir', '2026-11-04') "
            "ON DUPLICATE KEY UPDATE nilai = VALUES(nilai)"
        ))

    with SessionLocal() as db:
        hasil = pemeriksaan.cek_snapshot_dan_trigger(db)
        assert hasil.status == "lulus"
        assert "Tidak ada celah snapshot" in hasil.detail


def test_pemeriksaan_trigger_mendeteksi_body_yang_diganti():
    nama_trigger = "penjualan_tolak_hapus"
    with engine.begin() as db:
        db.execute(text(f"DROP TRIGGER `{nama_trigger}`"))
        db.execute(text(
            "CREATE TRIGGER `penjualan_tolak_hapus` BEFORE DELETE ON `penjualan` "
            "FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'pesan pengaman tidak sesuai'"
        ))
    try:
        with SessionLocal() as db:
            hasil = pemeriksaan.cek_snapshot_dan_trigger(db)
            assert hasil.status == "temuan"
            assert nama_trigger in hasil.detail
            assert "definisinya tidak sesuai" in hasil.detail
    finally:
        with engine.begin() as db:
            db.execute(text(f"DROP TRIGGER IF EXISTS `{nama_trigger}`"))
            db.execute(text(
                "CREATE TRIGGER `penjualan_tolak_hapus` BEFORE DELETE ON `penjualan` "
                "FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Buku penjualan hanya bertambah'"
            ))


def test_pemeriksaan_harian_idempoten_dan_endpoint_lencana(klien, admin, monkeypatch, varian):
    monkeypatch.setattr(waktu, "sekarang_utc", lambda: datetime(2026, 11, 26, 2, 0, 0))
    hari = date(2026, 11, 26)
    with SessionLocal() as db:
        pertama = pemeriksaan.jalankan(db, datetime(2026, 11, 26, 2), hari)
        kedua = pemeriksaan.jalankan(db, datetime(2026, 11, 26, 2, 1), hari)
        assert len(pertama) == len(kedua) == 7
        assert db.query(HasilPemeriksaan).filter_by(tanggal_wib=hari).count() == 7

    tanpa_login = klien.get("/laporan/pemeriksaan")
    assert tanpa_login.status_code == 401
    r = klien.get("/laporan/pemeriksaan", headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["tanggal_wib"] == hari.isoformat()
    assert len(r.json()["pemeriksaan"]) == 7
    assert r.json()["diperiksa_pada"].endswith("+07:00")
