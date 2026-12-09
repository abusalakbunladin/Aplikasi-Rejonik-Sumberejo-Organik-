"""P17: kebijakan privasi dan anonimisasi data pembeli tanpa menyentuh buku transaksi.

Semua tes API/integrasi memakai MySQL khusus uji melalui conftest.py.
"""
import json

from app.database import SessionLocal, engine
from app.models import LogAktivitas, Order, PesanKontak, PenghapusanData
from sqlalchemy import text
from app.penghapusan_data import terapkan_penghapusan_tercatat
from tests.test_buku_penjualan import ALAMAT, buku, bayar, pesan, setujui_alamat


TELP_PRIVASI = "081298765432"
NAMA_PRIVASI = "Budi Santoso"
JALAN_PRIVASI = "Jl. Mawar No. 7 RT 03"
DETAIL_PRIVASI = "Rumah cat hijau dekat masjid"


def _pesan_kontak(kontak=TELP_PRIVASI):
    with SessionLocal() as db:
        item = PesanKontak(
            nama=NAMA_PRIVASI,
            kontak=kontak,
            subjek="Pertanyaan pesanan",
            pesan=f"Mohon hubungi saya di {kontak}; alamat {JALAN_PRIVASI}",
        )
        db.add(item)
        db.commit()
        return item.id


def test_401_tanpa_login_dan_admin_biasa_tidak_boleh_menggunakan_alat(klien, admin_biasa):
    body = {"nomor_order": 1}
    assert klien.post("/privasi/hapus-data-pembeli/pratinjau", json=body).status_code == 401
    assert klien.post("/privasi/hapus-data-pembeli", json={**body, "alasan": "lainnya"}).status_code == 401
    assert klien.post("/privasi/hapus-data-pembeli/pratinjau", json=body, headers=admin_biasa).status_code == 403


def test_pencarian_berdasarkan_nomor_pesanan(klien, varian, admin):
    order = pesan(klien, varian["id"], 2)
    r = klien.post(
        "/privasi/hapus-data-pembeli/pratinjau",
        json={"nomor_order": order["id"]}, headers=admin,
    )
    assert r.status_code == 200, r.text
    assert r.json()["jumlah_pesanan"] == 1
    assert r.json()["nomor_order_terdampak"] == [order["id"]]


def test_anonimisasi_dengan_nomor_order_juga_membersihkan_pesan_kontak(klien, varian, admin):
    order = pesan(klien, varian["id"], 1, no_telepon=TELP_PRIVASI)
    id_kontak = _pesan_kontak()
    preview = klien.post(
        "/privasi/hapus-data-pembeli/pratinjau",
        json={"nomor_order": order["id"]}, headers=admin,
    )
    assert preview.status_code == 200, preview.text
    hasil = klien.post(
        "/privasi/hapus-data-pembeli",
        json={
            "nomor_order": order["id"],
            "alasan": "koreksi_data",
            "nomor_order_terkonfirmasi": preview.json()["nomor_order_terdampak"],
            "pesan_kontak_terkonfirmasi": preview.json()["pesan_kontak_terdampak"],
        },
        headers=admin,
    )
    assert hasil.status_code == 200, hasil.text
    assert hasil.json()["jumlah_pesanan"] == 1 and hasil.json()["jumlah_pesan_kontak"] == 1
    with SessionLocal() as db:
        assert db.get(Order, order["id"]).no_telepon is None
        assert db.get(PesanKontak, id_kontak).kontak == "Dihapus"


def test_alat_hapus_data_pembeli_tidak_mengubah_angka_buku(klien, varian, admin):
    order = pesan(
        klien, varian["id"], 3,
        nama_pembeli=NAMA_PRIVASI,
        no_telepon=TELP_PRIVASI,
        **{**ALAMAT, "nama_jalan": JALAN_PRIVASI, "detail_lainnya": DETAIL_PRIVASI},
    )
    setujui_alamat(klien, admin, order["id"], ongkir=12500)
    assert bayar(klien, admin, order["id"]).status_code == 200
    id_kontak = _pesan_kontak()
    buku_sebelum = buku()
    with SessionLocal() as db:
        sebelum = db.get(Order, order["id"])
        snapshot = (sebelum.id, sebelum.tanggal, sebelum.total, sebelum.ongkir, sebelum.kota, sebelum.provinsi)

    pratinjau = klien.post(
        "/privasi/hapus-data-pembeli/pratinjau",
        json={"telepon": TELP_PRIVASI}, headers=admin,
    )
    assert pratinjau.status_code == 200, pratinjau.text
    assert pratinjau.json() == {
        "jumlah_pesanan": 1,
        "jumlah_pesan_kontak": 1,
        "nomor_order_terdampak": [order["id"]],
        "pesan_kontak_terdampak": [id_kontak],
    }
    hasil = klien.post(
        "/privasi/hapus-data-pembeli",
        json={
            "telepon": TELP_PRIVASI,
            "alasan": "permintaan_subjek",
            "nomor_order_terkonfirmasi": [order["id"]],
            "pesan_kontak_terkonfirmasi": pratinjau.json()["pesan_kontak_terdampak"],
        },
        headers=admin,
    )
    assert hasil.status_code == 200, hasil.text
    assert hasil.json()["jumlah_pesanan"] == 1
    assert hasil.json()["jumlah_pesan_kontak"] == 1

    with SessionLocal() as db:
        sesudah = db.get(Order, order["id"])
        assert sesudah.nama_pembeli == "Pembeli (anonim)"
        assert sesudah.no_telepon is None
        assert sesudah.kecamatan is None
        assert sesudah.kode_pos is None
        assert sesudah.nama_jalan is None
        assert sesudah.detail_lainnya is None
        assert (sesudah.id, sesudah.tanggal, sesudah.total, sesudah.ongkir, sesudah.kota, sesudah.provinsi) == snapshot
        kontak = db.get(PesanKontak, id_kontak)
        assert kontak.nama == "Dianonimkan"
        assert kontak.kontak == "Dihapus"
        assert kontak.subjek is None
        assert kontak.pesan == "Isi pesan dihapus untuk privasi."
        audit = db.query(PenghapusanData).one()
        assert audit.alasan == "permintaan_subjek"
        assert json.loads(audit.nomor_order_yang_terdampak) == [order["id"]]
        assert json.loads(audit.pesan_kontak_yang_terdampak) == [id_kontak]
        log = db.query(LogAktivitas).filter(LogAktivitas.aksi == "hapus_data_pembeli").one()
        isi_log = " ".join((log.oleh, log.aksi, log.objek or "", log.ringkasan))
        for rahasia in (NAMA_PRIVASI, TELP_PRIVASI, JALAN_PRIVASI, DETAIL_PRIVASI):
            assert rahasia not in isi_log
        # Kolom audit hanya berisi ID/kode, bukan nilai identitas.
        isi_audit = " ".join((audit.oleh, audit.alasan, audit.nomor_order_yang_terdampak, audit.pesan_kontak_yang_terdampak))
        for rahasia in (NAMA_PRIVASI, TELP_PRIVASI, JALAN_PRIVASI, DETAIL_PRIVASI):
            assert rahasia not in isi_audit

    assert buku() == buku_sebelum


def test_pencarian_telepon_juga_membersihkan_pesan_kontak_tanpa_order(klien, admin):
    pesan_id = _pesan_kontak("+62 812-9876-5432")
    preview = klien.post(
        "/privasi/hapus-data-pembeli/pratinjau",
        json={"telepon": TELP_PRIVASI}, headers=admin,
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["jumlah_pesanan"] == 0
    assert preview.json()["jumlah_pesan_kontak"] == 1
    assert preview.json()["pesan_kontak_terdampak"] == [pesan_id]
    hasil = klien.post(
        "/privasi/hapus-data-pembeli",
        json={"telepon": TELP_PRIVASI, "alasan": "lainnya", "nomor_order_terkonfirmasi": [], "pesan_kontak_terkonfirmasi": [pesan_id]},
        headers=admin,
    )
    assert hasil.status_code == 200, hasil.text
    assert hasil.json()["jumlah_pesan_kontak"] == 1
    with SessionLocal() as db:
        kontak = db.get(PesanKontak, pesan_id)
        assert kontak.kontak == "Dihapus" and kontak.pesan == "Isi pesan dihapus untuk privasi."
        audit = db.query(PenghapusanData).one()
        assert json.loads(audit.nomor_order_yang_terdampak) == []
        assert json.loads(audit.pesan_kontak_yang_terdampak) == [pesan_id]


def test_replay_audit_membersihkan_pesan_kontak_setelah_restore(klien, admin):
    pesan_id = _pesan_kontak()
    hasil = klien.post(
        "/privasi/hapus-data-pembeli",
        json={"telepon": TELP_PRIVASI, "alasan": "permintaan_subjek", "nomor_order_terkonfirmasi": [], "pesan_kontak_terkonfirmasi": [pesan_id]},
        headers=admin,
    )
    assert hasil.status_code == 200, hasil.text
    # Simulasikan restore cadangan lama untuk isi pesan, sementara tabel audit yang lebih baru dipertahankan.
    with SessionLocal() as db:
        kontak = db.get(PesanKontak, pesan_id)
        kontak.nama = NAMA_PRIVASI
        kontak.kontak = TELP_PRIVASI
        kontak.subjek = "Identitas dipulihkan"
        kontak.pesan = f"Data lama {TELP_PRIVASI} {JALAN_PRIVASI}"
        db.commit()
        hasil_replay = terapkan_penghapusan_tercatat(db)
        assert hasil_replay["pesan_kontak_dianonimkan"] == 1
        kontak = db.get(PesanKontak, pesan_id)
        assert kontak.nama == "Dianonimkan" and kontak.kontak == "Dihapus"
        assert kontak.pesan == "Isi pesan dihapus untuk privasi."
        assert db.query(PenghapusanData).count() == 1


def test_konfirmasi_pratinjau_kedaluwarsa_ditolak(klien, varian, admin):
    order = pesan(klien, varian["id"], 1)
    hasil = klien.post(
        "/privasi/hapus-data-pembeli",
        json={"nomor_order": order["id"], "alasan": "lainnya", "nomor_order_terkonfirmasi": []},
        headers=admin,
    )
    assert hasil.status_code == 409
    assert "pratinjau" in hasil.json()["detail"].lower()
    with SessionLocal() as db:
        assert db.query(PenghapusanData).count() == 0


def test_tabel_nonce_captcha_ikut_dump_umum_tetapi_bukan_data_bisnis_append_only():
    from app.cadangan import TABEL_HANYA_BERTAMBAH, TABEL_KUNCI

    # cadangan.py mengambil seluruh BASE TABLE dari information_schema; nonce ikut dump/pulih,
    # tetapi tidak dibandingkan sebagai buku bisnis append-only atau tabel prioritas pemulihan.
    assert "captcha_terpakai" not in TABEL_HANYA_BERTAMBAH
    assert "captcha_terpakai" not in TABEL_KUNCI


def test_audit_penghapusan_append_only_dan_ikut_daftar_cadangan():
    from app.cadangan import TABEL_HANYA_BERTAMBAH, TABEL_KUNCI

    assert "penghapusan_data" in TABEL_HANYA_BERTAMBAH
    assert "penghapusan_data" in TABEL_KUNCI
    with SessionLocal() as db:
        audit = PenghapusanData(
            oleh="pemilik",
            alasan="lainnya",
            nomor_order_yang_terdampak="[]",
            pesan_kontak_yang_terdampak="[]",
        )
        db.add(audit)
        db.commit()
        audit_id = audit.id
        audit.alasan = "koreksi_data"
        try:
            db.commit()
        except RuntimeError as exc:
            assert "hanya bertambah" in str(exc)
            db.rollback()
        else:
            raise AssertionError("UPDATE audit anonimisasi harus ditolak oleh event ORM")
        audit = db.get(PenghapusanData, audit_id)
        try:
            db.delete(audit)
            db.commit()
        except RuntimeError as exc:
            assert "hanya bertambah" in str(exc)
            db.rollback()
        else:
            raise AssertionError("DELETE audit anonimisasi harus ditolak oleh event ORM")
    # Jalur SQL langsung juga dilindungi trigger MySQL, bukan hanya event ORM.
    from sqlalchemy.exc import DBAPIError
    with engine.begin() as koneksi:
        for sql in (
            "UPDATE penghapusan_data SET alasan = 'koreksi_data' WHERE id = :id",
            "DELETE FROM penghapusan_data WHERE id = :id",
        ):
            try:
                koneksi.execute(text(sql), {"id": audit_id})
            except DBAPIError as exc:
                assert "Audit anonimisasi hanya bertambah" in str(exc)
            else:
                raise AssertionError("SQL langsung harus ditolak trigger penghapusan_data")


def test_replay_audit_membersihkan_order_setelah_restore(klien, varian, admin):
    order = pesan(
        klien, varian["id"], 1,
        nama_pembeli=NAMA_PRIVASI,
        no_telepon=TELP_PRIVASI,
        **{**ALAMAT, "nama_jalan": JALAN_PRIVASI, "detail_lainnya": DETAIL_PRIVASI},
    )
    preview = klien.post(
        "/privasi/hapus-data-pembeli/pratinjau",
        json={"nomor_order": order["id"]}, headers=admin,
    )
    assert preview.status_code == 200, preview.text
    hasil = klien.post(
        "/privasi/hapus-data-pembeli",
        json={
            "nomor_order": order["id"],
            "alasan": "permintaan_subjek",
            "nomor_order_terkonfirmasi": [order["id"]],
            "pesan_kontak_terkonfirmasi": [],
        },
        headers=admin,
    )
    assert hasil.status_code == 200, hasil.text
    # Simulasikan pemulihan nilai identitas dari dump lama; audit terbaru tetap dipertahankan.
    with SessionLocal() as db:
        target = db.get(Order, order["id"])
        target.nama_pembeli = NAMA_PRIVASI
        target.no_telepon = TELP_PRIVASI
        target.kecamatan = ALAMAT["kecamatan"]
        target.kode_pos = ALAMAT["kode_pos"]
        target.nama_jalan = JALAN_PRIVASI
        target.detail_lainnya = DETAIL_PRIVASI
        db.commit()
        hasil_replay = terapkan_penghapusan_tercatat(db)
        assert hasil_replay["pesanan_dianonimkan"] == 1
        target = db.get(Order, order["id"])
        assert target.nama_pembeli == "Pembeli (anonim)"
        assert target.no_telepon is None and target.nama_jalan is None
        assert target.kecamatan is None and target.kode_pos is None and target.detail_lainnya is None
        assert db.query(PenghapusanData).count() == 1


def test_pratinjau_nomor_pesanan_tidak_ditemukan(klien, admin):
    hasil = klien.post(
        "/privasi/hapus-data-pembeli/pratinjau",
        json={"nomor_order": 999999}, headers=admin,
    )
    assert hasil.status_code == 404
    assert hasil.json()["detail"] == "Nomor pesanan tidak ditemukan."
