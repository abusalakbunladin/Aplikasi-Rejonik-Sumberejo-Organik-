"""GET /api/order/ringkasan: jumlah pesanan per tahap tanpa menarik seluruh daftar pesanan.

Tes ini sengaja tidak memakai fixture `admin` (login lewat CAPTCHA) dan tidak membuat pesanan lewat API (wajib login
pelanggan): token admin dibuat langsung dan pesanan ditulis lewat ORM, jadi yang diuji hanya endpoint ringkasannya.
"""
from collections import Counter

import pytest

from app.database import SessionLocal
from app.models import Order, PERAN_PEMILIK, User
from app.security import create_access_token, get_password_hash

TAHAP = {"menunggu_alamat", "menunggu_pembayaran", "dikonfirmasi", "ditolak", "dibatalkan", "kedaluwarsa"}


@pytest.fixture()
def header_admin():
    with SessionLocal() as db:
        db.add(User(username="admin", hashed_password=get_password_hash("Rahasia#123"), peran=PERAN_PEMILIK))
        db.commit()
    return {"Authorization": f"Bearer {create_access_token({'sub': 'admin'})}"}


def _buat_pesanan(pasangan_status):
    """Satu pesanan per pasangan (status_konfirmasi, status_pembayaran)."""
    with SessionLocal() as db:
        for konfirmasi, pembayaran in pasangan_status:
            db.add(Order(
                nama_pembeli="Pembeli Uji", no_telepon="081234567890", metode="ambil", total=35000,
                status_konfirmasi=konfirmasi, status_pembayaran=pembayaran,
            ))
        db.commit()


def test_ringkasan_butuh_login(klien):
    assert klien.get("/order/ringkasan").status_code == 401


def test_ringkasan_kosong_semua_tahap_nol(klien, header_admin):
    r = klien.get("/order/ringkasan", headers=header_admin)
    assert r.status_code == 200, r.text
    assert r.json() == {"total": 0, "per_tahap": {t: 0 for t in TAHAP}}


def test_ringkasan_menghitung_setiap_tahap_dari_dua_kolom_status(klien, header_admin):
    _buat_pesanan([
        ("menunggu", "menunggu"), ("menunggu", "menunggu"), ("menunggu", "menunggu"),  # menunggu_alamat x3
        ("dikonfirmasi", "menunggu"), ("dikonfirmasi", "menunggu"),                      # menunggu_pembayaran x2
        ("dikonfirmasi", "dikonfirmasi"),                                                # dikonfirmasi x1
        ("ditolak", "ditolak"), ("dikonfirmasi", "ditolak"),                             # ditolak x2 (alamat / pembayaran)
        ("dibatalkan", "menunggu"),                                                      # dibatalkan x1
        ("kedaluwarsa", "menunggu"), ("kedaluwarsa", "menunggu"),                        # kedaluwarsa x2
    ])
    r = klien.get("/order/ringkasan", headers=header_admin)
    assert r.status_code == 200, r.text
    assert r.json() == {
        "total": 11,
        "per_tahap": {
            "menunggu_alamat": 3, "menunggu_pembayaran": 2, "dikonfirmasi": 1,
            "ditolak": 2, "dibatalkan": 1, "kedaluwarsa": 2,
        },
    }


def test_ringkasan_sama_dengan_hitungan_dari_daftar_pesanan(klien, header_admin):
    """Hitungan ringkasan harus identik dengan menghitung `tahap` dari GET /order (yang dipakai tampilan admin)."""
    _buat_pesanan([
        ("menunggu", "menunggu"), ("dikonfirmasi", "menunggu"), ("dikonfirmasi", "dikonfirmasi"),
        ("dikonfirmasi", "ditolak"), ("ditolak", "menunggu"), ("dibatalkan", "menunggu"), ("kedaluwarsa", "menunggu"),
        ("menunggu", "menunggu"), ("dikonfirmasi", "dikonfirmasi"),
    ])
    daftar = klien.get("/order", headers=header_admin).json()
    hitung_daftar = Counter(o["tahap"] for o in daftar)
    ringkasan = klien.get("/order/ringkasan", headers=header_admin).json()
    assert ringkasan["total"] == len(daftar)
    assert ringkasan["per_tahap"] == {t: hitung_daftar.get(t, 0) for t in TAHAP}


def test_status_tidak_dikenal_dihitung_menunggu_alamat_seperti_tahap_order(klien, header_admin):
    _buat_pesanan([("aneh", "menunggu"), ("menunggu", "menunggu")])
    ringkasan = klien.get("/order/ringkasan", headers=header_admin).json()
    assert ringkasan["per_tahap"]["menunggu_alamat"] == 2
    assert ringkasan["total"] == 2


def test_ringkasan_tidak_bentrok_dengan_rute_lain_dan_tidak_di_cache(klien, header_admin):
    r = klien.get("/order/ringkasan", headers=header_admin)
    assert r.status_code == 200
    assert r.headers.get("cache-control") == "no-store"
    # Rute lama tetap bekerja seperti sebelumnya.
    assert klien.get("/order", headers=header_admin).status_code == 200
    assert klien.get("/order/perlu-diingatkan", headers=header_admin).status_code == 200