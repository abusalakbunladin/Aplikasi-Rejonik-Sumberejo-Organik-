"""GET /api/order dengan filter tab (`tahap`), pencarian (`cari`) dan halaman (`limit`/`offset`) + header X-Total-Count.

Kontrak ini dipakai halaman Pesanan admin (Frontend/src/admin/pages/order.jsx lewat `getOrdersPage`):
  - `tahap` mengikuti TAB di halaman itu: "dibatalkan" juga memuat pesanan yang ditolak (seperti `tabOrder` di frontend);
  - `cari` memakai aturan pencarian yang sama dengan yang dulu dijalankan di browser: nomor pesanan (boleh diawali #) harus
    persis sama, nama memuat kata itu (huruf besar/kecil tidak dibedakan), dan nomor telepon dibandingkan angkanya saja;
  - tanpa parameter apa pun, hasilnya tetap seluruh pesanan seperti sebelumnya.

Seperti test_order_ringkasan.py, tes ini tidak memakai login CAPTCHA / login pelanggan: token admin dibuat langsung dan
pesanan ditulis lewat ORM, jadi yang diuji hanya endpoint daftarnya.
"""
import itertools

import pytest

from app.database import SessionLocal
from app.main import origins
from app.models import Order, OrderItem, PERAN_PEMILIK, User
from app.security import create_access_token, get_password_hash

STATUS_KONFIRMASI = ["menunggu", "dikonfirmasi", "ditolak", "dibatalkan", "kedaluwarsa", "aneh"]  # "aneh" = nilai tak dikenal
STATUS_PEMBAYARAN = ["menunggu", "dikonfirmasi", "ditolak", "aneh"]
TAB = ["menunggu_alamat", "menunggu_pembayaran", "dikonfirmasi", "dibatalkan", "kedaluwarsa"]


def tab_frontend(tahap):
    """Sama dengan `tabOrder` di Frontend/src/admin/utils.js: yang ditolak ikut tab Dibatalkan."""
    return "dibatalkan" if tahap == "ditolak" else tahap


@pytest.fixture()
def header_admin():
    with SessionLocal() as db:
        db.add(User(username="admin", hashed_password=get_password_hash("Rahasia#123"), peran=PERAN_PEMILIK))
        db.commit()
    return {"Authorization": f"Bearer {create_access_token({'sub': 'admin'})}"}


def _buat_pesanan(banyak=1, *, nama="Pembeli Uji", telepon="082222222222", konfirmasi="menunggu", pembayaran="menunggu",
                  jumlah_item=0, varian_id=None, nomor=None):
    """Buat `banyak` pesanan; kembalikan daftar id-nya (urut dibuat). `nomor` (opsional) menentukan id pesanan tunggal."""
    ids = []
    with SessionLocal() as db:
        for _ in range(banyak):
            o = Order(nama_pembeli=nama, no_telepon=telepon, metode="ambil", total=35000,
                      status_konfirmasi=konfirmasi, status_pembayaran=pembayaran)
            if nomor is not None:
                o.id = nomor
            for _ in range(jumlah_item):
                o.items.append(OrderItem(produk_varian_id=varian_id, jumlah=1, harga_saat_itu=35000))
            db.add(o)
            db.flush()
            ids.append(o.id)
        db.commit()
    return ids


def _ambil(klien, header, **param):
    r = klien.get("/order", headers=header, params=param)
    assert r.status_code == 200, r.text
    return r


def _id(r):
    return [o["id"] for o in r.json()]


def test_daftar_butuh_login(klien):
    assert klien.get("/order", params={"limit": 5}).status_code == 401


def test_tanpa_parameter_perilaku_lama_semua_pesanan_terbaru_dulu(klien, header_admin):
    ids = _buat_pesanan(7)
    r = _ambil(klien, header_admin)
    assert _id(r) == sorted(ids, reverse=True)
    assert r.headers["X-Total-Count"] == "7"


def test_tab_memberi_pesanan_yang_sama_dengan_aturan_frontend(klien, header_admin):
    # Semua kombinasi status (termasuk nilai tak dikenal) sehingga SQL-nya terbukti sejalan dengan `tahap_order`.
    for konfirmasi, pembayaran in itertools.product(STATUS_KONFIRMASI, STATUS_PEMBAYARAN):
        _buat_pesanan(konfirmasi=konfirmasi, pembayaran=pembayaran)
    semua = _ambil(klien, header_admin).json()
    assert len(semua) == len(STATUS_KONFIRMASI) * len(STATUS_PEMBAYARAN)

    for tab in TAB:
        diharapkan = sorted((o["id"] for o in semua if tab_frontend(o["tahap"]) == tab), reverse=True)
        assert diharapkan, f"data uji harus memuat tab {tab}"
        r = _ambil(klien, header_admin, tahap=tab)
        assert _id(r) == diharapkan, tab
        assert r.headers["X-Total-Count"] == str(len(diharapkan)), tab

    # `ditolak` sendiri (tanpa digabung ke Dibatalkan) juga bisa diminta.
    ditolak = sorted((o["id"] for o in semua if o["tahap"] == "ditolak"), reverse=True)
    assert ditolak and _id(_ambil(klien, header_admin, tahap="ditolak")) == ditolak


def test_beberapa_tahap_digabung_dan_tahap_tak_dikenal_ditolak(klien, header_admin):
    _buat_pesanan(2, konfirmasi="menunggu")
    _buat_pesanan(3, konfirmasi="kedaluwarsa")
    _buat_pesanan(4, konfirmasi="dikonfirmasi", pembayaran="dikonfirmasi")
    r = klien.get("/order", headers=header_admin, params=[("tahap", "menunggu_alamat"), ("tahap", "kedaluwarsa")])
    assert r.status_code == 200
    assert len(r.json()) == 5 and r.headers["X-Total-Count"] == "5"
    assert klien.get("/order", headers=header_admin, params={"tahap": "semua"}).status_code == 422
    assert klien.get("/order", headers=header_admin, params={"tahap": "ngawur"}).status_code == 422


def test_hitungan_tab_di_ringkasan_sama_dengan_total_daftar(klien, header_admin):
    for konfirmasi, pembayaran in itertools.product(STATUS_KONFIRMASI, STATUS_PEMBAYARAN):
        _buat_pesanan(konfirmasi=konfirmasi, pembayaran=pembayaran)
    per_tahap = klien.get("/order/ringkasan", headers=header_admin).json()["per_tahap"]
    for tab in TAB:
        hitung_tab = per_tahap[tab] + (per_tahap["ditolak"] if tab == "dibatalkan" else 0)  # persis `jumlah(k)` di frontend
        assert int(_ambil(klien, header_admin, tahap=tab).headers["X-Total-Count"]) == hitung_tab, tab


def test_halaman_tidak_tumpang_tindih_dan_total_tetap(klien, header_admin):
    _buat_pesanan(25)
    semua = _id(_ambil(klien, header_admin))
    potongan = []
    for offset, panjang_diharapkan in ((0, 10), (10, 10), (20, 5)):
        r = _ambil(klien, header_admin, limit=10, offset=offset)
        assert len(r.json()) == panjang_diharapkan
        assert r.headers["X-Total-Count"] == "25"
        potongan += _id(r)
    assert potongan == semua
    kosong = _ambil(klien, header_admin, limit=10, offset=100)
    assert kosong.json() == [] and kosong.headers["X-Total-Count"] == "25"


def test_batas_nilai_limit_dan_offset(klien, header_admin):
    for param in ({"limit": 0}, {"limit": 201}, {"limit": "abc"}, {"offset": -1}):
        assert klien.get("/order", headers=header_admin, params=param).status_code == 422, param
    assert klien.get("/order", headers=header_admin, params={"limit": 200}).status_code == 200


def test_isi_item_tetap_lengkap_saat_dibatasi(klien, header_admin, varian):
    _buat_pesanan(5, jumlah_item=3, varian_id=varian["id"])
    r = _ambil(klien, header_admin, limit=2)
    assert len(r.json()) == 2
    assert all(len(o["items"]) == 3 for o in r.json())
    r = _ambil(klien, header_admin, limit=2, offset=4)
    assert len(r.json()) == 1 and len(r.json()[0]["items"]) == 3


def test_cari_nama_tanpa_membedakan_huruf_dan_wildcard_dianggap_biasa(klien, header_admin):
    a, = _buat_pesanan(nama="Budi Santoso")
    b, = _buat_pesanan(nama="Siti 100% Organik")
    c, = _buat_pesanan(nama="Tono_Wibowo")
    assert _id(_ambil(klien, header_admin, cari="bUDI")) == [a]
    assert _id(_ambil(klien, header_admin, cari="  santoso  ")) == [a]   # spasi di tepi diabaikan
    assert _id(_ambil(klien, header_admin, cari="100%")) == [b]          # % bukan wildcard
    assert _id(_ambil(klien, header_admin, cari="%")) == [b]
    assert _id(_ambil(klien, header_admin, cari="_")) == [c]             # _ bukan wildcard
    assert _id(_ambil(klien, header_admin, cari="###")) == []            # tanpa angka dan tanpa nama yang cocok
    assert len(_id(_ambil(klien, header_admin, cari="   "))) == 3         # hanya spasi = tanpa pencarian


def test_cari_nomor_pesanan_harus_persis_dengan_atau_tanpa_tanda_pagar(klien, header_admin):
    # Telepon bawaan hanya berisi angka 0, 2, 8 supaya pencarian angka lain tidak ikut cocok lewat nomor telepon.
    for nomor in (1, 7, 11):
        _buat_pesanan(nomor=nomor)
    assert _id(_ambil(klien, header_admin, cari="1")) == [1]             # persis: 11 tidak ikut
    assert _id(_ambil(klien, header_admin, cari="#11")) == [11]
    assert _id(_ambil(klien, header_admin, cari="7")) == [7]
    assert _id(_ambil(klien, header_admin, cari="#007")) == []           # "007" bukan nomor pesanan 7
    assert _id(_ambil(klien, header_admin, cari="#99999999999999")) == []  # angka sangat panjang tidak membuat galat


def test_cari_nomor_telepon_dibandingkan_angkanya_saja(klien, header_admin):
    a, = _buat_pesanan(nama="Satu", telepon="+6281234567890")
    b, = _buat_pesanan(nama="Dua", telepon="081355555555")
    assert _id(_ambil(klien, header_admin, cari="2345")) == [a]
    assert _id(_ambil(klien, header_admin, cari="0813-5555")) == [b]     # tanda hubung di pencarian diabaikan
    assert _id(_ambil(klien, header_admin, cari="+62 812")) == [a]


def test_gabungan_tahap_cari_dan_halaman_total_mengikuti_filter(klien, header_admin):
    _buat_pesanan(6, nama="Rina A", konfirmasi="menunggu")
    _buat_pesanan(4, nama="Rina B", konfirmasi="dikonfirmasi", pembayaran="dikonfirmasi")
    _buat_pesanan(5, nama="Joko", konfirmasi="menunggu")
    r = _ambil(klien, header_admin, tahap="menunggu_alamat", cari="rina", limit=4)
    assert len(r.json()) == 4
    assert all(o["nama_pembeli"] == "Rina A" for o in r.json())
    assert r.headers["X-Total-Count"] == "6"
    r = _ambil(klien, header_admin, tahap="menunggu_alamat", cari="rina", limit=4, offset=4)
    assert len(r.json()) == 2 and r.headers["X-Total-Count"] == "6"


def test_header_total_terbaca_browser_lintas_origin(klien, header_admin):
    _buat_pesanan(2)
    r = klien.get("/order", headers={**header_admin, "Origin": origins[0]}, params={"limit": 1})
    assert r.status_code == 200
    assert "x-total-count" in r.headers.get("access-control-expose-headers", "").lower()
