"""P13: buku mutasi stok, penjaga arsitektur, alur pesanan, dan laporan rekonsiliasi."""
import ast
from pathlib import Path

import pytest

from app import cadangan, mutasi_stok
from app.database import SessionLocal
from app.models import MutasiStok, ProdukVarian


BACKEND = Path(__file__).resolve().parents[1]
APP = BACKEND / "app"


def _target_stok(node: ast.AST) -> bool:
    if isinstance(node, ast.Attribute):
        return node.attr == "stok"
    if isinstance(node, (ast.Tuple, ast.List)):
        return any(_target_stok(x) for x in node.elts)
    return False


class _CariPenulisanStok(ast.NodeVisitor):
    def __init__(self, sumber: Path):
        self.sumber = sumber
        self.tumpukan_fungsi: list[str] = []
        self.penulisan: list[tuple[int, str]] = []
        self.constructor_stok: list[int] = []
        self.setattr_stok: list[int] = []

    def visit_FunctionDef(self, node: ast.FunctionDef):
        self.tumpukan_fungsi.append(node.name)
        self.generic_visit(node)
        self.tumpukan_fungsi.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Assign(self, node: ast.Assign):
        if any(_target_stok(t) for t in node.targets):
            nama = ".".join(self.tumpukan_fungsi) or "<modul>"
            self.penulisan.append((node.lineno, nama))
        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign):
        if _target_stok(node.target):
            nama = ".".join(self.tumpukan_fungsi) or "<modul>"
            self.penulisan.append((node.lineno, nama))
        self.generic_visit(node)

    def visit_AugAssign(self, node: ast.AugAssign):
        if _target_stok(node.target):
            nama = ".".join(self.tumpukan_fungsi) or "<modul>"
            self.penulisan.append((node.lineno, nama))
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call):
        nama_fungsi = node.func.id if isinstance(node.func, ast.Name) else None
        if nama_fungsi == "ProdukVarian" and any(k.arg == "stok" for k in node.keywords):
            self.constructor_stok.append(node.lineno)
        if nama_fungsi == "setattr" and len(node.args) >= 2:
            arg = node.args[1]
            if isinstance(arg, ast.Constant) and arg.value == "stok":
                self.setattr_stok.append(node.lineno)
        self.generic_visit(node)


def test_tidak_ada_penulisan_stok_di_luar_ubah_stok():
    """Satu-satunya pengecualian yang sah adalah assignment dalam helper mutasi_stok. Seed juga wajib memakai helper."""
    pelanggaran = []
    jumlah_helper = 0
    for path in sorted(APP.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        cari = _CariPenulisanStok(path)
        cari.visit(tree)
        if path.name == "mutasi_stok.py":
            for baris, fungsi in cari.penulisan:
                if fungsi != "ubah_stok":
                    pelanggaran.append(f"{path.relative_to(APP)}:{baris}: assignment berada di {fungsi}, bukan ubah_stok")
                else:
                    jumlah_helper += 1
        else:
            pelanggaran.extend(f"{path.relative_to(APP)}:{baris}: penulisan di {fungsi}" for baris, fungsi in cari.penulisan)
        pelanggaran.extend(f"{path.relative_to(APP)}:{baris}: ProdukVarian(..., stok=...) melewati helper" for baris in cari.constructor_stok)
        pelanggaran.extend(f"{path.relative_to(APP)}:{baris}: setattr(..., 'stok', ...) melewati helper" for baris in cari.setattr_stok)
    assert jumlah_helper == 1, f"Diharapkan tepat satu assignment di ubah_stok; ditemukan {jumlah_helper}."
    assert not pelanggaran, "Penulisan stok harus dipusatkan di ubah_stok():\n" + "\n".join(pelanggaran)


def test_ubah_stok_menulis_mutasi_di_semua_titik_dan_jumlahnya_cocok_dengan_stok(varian):
    """Memastikan seluruh jenis kejadian punya delta yang konsisten dan total buku = saldo varian."""
    delta_kejadian = [
        ("pesanan_dibuat", -2),
        ("pesanan_ditolak", 2),
        ("pesanan_kedaluwarsa", 1),
        ("pesanan_dibatalkan_pembeli", 1),
        ("penjualan_dibatalkan_stok_kembali", 1),
        ("pesanan_dihapus", 1),
        ("pengemasan", 4),
        ("pengemasan_dihapus", -4),
        ("penyesuaian", -3),
        ("penyesuaian", 3),
    ]
    with SessionLocal() as db:
        for indeks, (jenis, delta) in enumerate(delta_kejadian, start=1):
            mutasi_stok.ubah_stok(
                db, varian["id"], delta, jenis,
                rujukan_jenis="uji", rujukan_id=indeks, oleh="tes-p13",
            )
        # Ketika varian hendak dihapus, seluruh sisa saldo ditarik dan sejarah tetap tinggal tanpa FK.
        saldo = db.get(ProdukVarian, varian["id"]).stok
        mutasi_stok.ubah_stok(
            db, varian["id"], -saldo, "varian_dihapus",
            rujukan_jenis="uji", rujukan_id=varian["id"], oleh="tes-p13",
        )
        db.commit()

    with SessionLocal() as db:
        saldo_varian = db.get(ProdukVarian, varian["id"]).stok
        baris = db.query(MutasiStok).filter_by(produk_varian_id=varian["id"]).order_by(MutasiStok.id).all()
        assert saldo_varian == 0
        assert sum(m.jumlah for m in baris) == saldo_varian
        assert baris[0].jenis == "saldo_awal" and baris[0].jumlah == 50
        assert {m.jenis for m in baris} == set(mutasi_stok.JENIS_SAH)
        saldo_berjalan = 0
        for m in baris:
            saldo_berjalan += m.jumlah
            assert m.stok_sesudah == saldo_berjalan
        assert baris[-1].stok_sesudah == saldo_varian


def test_ubah_stok_dan_bukunya_ikut_rollback_bersama(varian):
    with SessionLocal() as db:
        hasil = mutasi_stok.ubah_stok(
            db, varian["id"], -3, "pesanan_dibuat", rujukan_jenis="order", rujukan_id=77, oleh="pembeli",
        )
        assert hasil.stok_sesudah == 47
        db.rollback()
    with SessionLocal() as db:
        assert db.get(ProdukVarian, varian["id"]).stok == 50
        assert db.query(MutasiStok).filter_by(produk_varian_id=varian["id"]).count() == 1


def test_buku_mutasi_stok_menolak_update_dan_delete(varian):
    with SessionLocal() as db:
        baris = db.query(MutasiStok).filter_by(produk_varian_id=varian["id"]).one()
        baris.oleh = "diubah"
        with pytest.raises(RuntimeError, match="mutasi_stok hanya bertambah"):
            db.flush()
        db.rollback()
    with SessionLocal() as db:
        baris = db.query(MutasiStok).filter_by(produk_varian_id=varian["id"]).one()
        db.delete(baris)
        with pytest.raises(RuntimeError, match="mutasi_stok hanya bertambah"):
            db.flush()
        db.rollback()


def _badan_order(varian_id: int, jumlah: int = 2) -> dict:
    return {
        "nama_pembeli": "Pembeli Uji",
        "no_telepon": "081234567890",
        "metode": "kirim",
        "items": [{"produk_varian_id": varian_id, "jumlah": jumlah}],
        "provinsi": "Jawa Timur",
        "kota": "Situbondo",
        "kecamatan": "Panji",
        "kode_pos": "68323",
        "nama_jalan": "Jl. Raya Sumberejo No. 10",
    }


def test_rute_order_mencatat_stok_ditahan_dan_pembatalan_pembeli(klien, varian):
    respons = klien.post("/order", json=_badan_order(varian["id"], 3))
    assert respons.status_code == 200, respons.text
    order = respons.json()
    assert order["id"] and order["token_lacak"]

    with SessionLocal() as db:
        assert db.get(ProdukVarian, varian["id"]).stok == 47
        kejadian = db.query(MutasiStok).filter_by(produk_varian_id=varian["id"]).order_by(MutasiStok.id).all()
        assert [(m.jenis, m.jumlah, m.stok_sesudah) for m in kejadian[-1:]] == [("pesanan_dibuat", -3, 47)]

    batal = klien.post(
        f"/order/lacak/{order['id']}/batal",
        headers={"X-Token-Lacak": order["token_lacak"]},
    )
    assert batal.status_code == 200, batal.text
    with SessionLocal() as db:
        assert db.get(ProdukVarian, varian["id"]).stok == 50
        akhir = db.query(MutasiStok).filter_by(produk_varian_id=varian["id"]).order_by(MutasiStok.id.desc()).first()
        assert (akhir.jenis, akhir.jumlah, akhir.stok_sesudah) == ("pesanan_dibatalkan_pembeli", 3, 50)
        semua = db.query(MutasiStok).filter_by(produk_varian_id=varian["id"]).all()
        assert sum(m.jumlah for m in semua) == 50


def test_rute_penolakan_admin_mencatat_pengembalian_stok(klien, varian, admin):
    respons = klien.post("/order", json=_badan_order(varian["id"], 2))
    assert respons.status_code == 200, respons.text
    oid = respons.json()["id"]
    ditolak = klien.patch(
        f"/order/{oid}/konfirmasi",
        json={"status_konfirmasi": "ditolak", "ongkir": 0},
        headers=admin,
    )
    assert ditolak.status_code == 200, ditolak.text
    with SessionLocal() as db:
        rows = db.query(MutasiStok).filter_by(produk_varian_id=varian["id"]).order_by(MutasiStok.id).all()
        assert [(m.jenis, m.jumlah) for m in rows[-2:]] == [("pesanan_dibuat", -2), ("pesanan_ditolak", 2)]
        assert db.get(ProdukVarian, varian["id"]).stok == sum(m.jumlah for m in rows)


def test_laporan_mutasi_stok_dan_saldo_akhir_bulan(klien, varian, admin):
    with SessionLocal() as db:
        mutasi_stok.ubah_stok(
            db, varian["id"], -4, "penyesuaian", rujukan_jenis="uji", rujukan_id=1, oleh="admin-uji",
        )
        db.commit()
    bulanan = klien.get("/laporan/stok-akhir-bulan?bulan=2100-12", headers=admin)
    assert bulanan.status_code == 200, bulanan.text
    assert bulanan.json()["jumlah_varian"] == 1
    assert bulanan.json()["daftar"][0]["stok_akhir"] == 46
    mutasi = klien.get("/laporan/mutasi-stok?varian={}&dari=2000-01-01&sampai=2100-12-31".format(varian["id"]), headers=admin)
    assert mutasi.status_code == 200, mutasi.text
    assert mutasi.json()["total"] == 2
    assert mutasi.json()["daftar"][0]["jenis"] == "penyesuaian"


def test_laporan_mutasi_stok_validasi_rentang(klien, admin):
    assert klien.get("/laporan/mutasi-stok?dari=2026-11-20", headers=admin).status_code == 422
    assert klien.get("/laporan/mutasi-stok?dari=2026-11-21&sampai=2026-11-20", headers=admin).status_code == 422


def test_buku_mutasi_stok_masuk_daftar_cadangan_append_only():
    assert "mutasi_stok" in cadangan.TABEL_HANYA_BERTAMBAH
    assert "mutasi_stok" in cadangan.TABEL_KUNCI
    assert "rekap_bulanan" in cadangan.TABEL_HANYA_BERTAMBAH
    assert "rekap_bulanan" in cadangan.TABEL_KUNCI


def test_hapus_varian_mengembalikan_stok_pesanan_menunggu_pembayaran_sebelum_varian_dihapus(klien, varian, admin):
    respons = klien.post("/order", json=_badan_order(varian["id"], 3))
    assert respons.status_code == 200, respons.text
    oid = respons.json()["id"]
    setujui = klien.patch(
        f"/order/{oid}/konfirmasi",
        json={"status_konfirmasi": "dikonfirmasi", "ongkir": 0},
        headers=admin,
    )
    assert setujui.status_code == 200, setujui.text

    hapus = klien.post(
        "/produk-varian/hapus-massal",
        json={"ids": [varian["id"]], "hapus_pesanan": True, "termasuk_dikonfirmasi": True},
        headers=admin,
    )
    assert hapus.status_code == 200, hapus.text
    with SessionLocal() as db:
        assert db.get(ProdukVarian, varian["id"]) is None
        rows = db.query(MutasiStok).filter_by(produk_varian_id=varian["id"]).order_by(MutasiStok.id).all()
        # -3 saat dibuat, +3 karena pesanan menunggu pembayaran dihapus, saldo 0 saat varian dikeluarkan dari katalog.
        assert [(m.jenis, m.jumlah, m.stok_sesudah) for m in rows[-2:]] == [
            ("pesanan_dihapus", 3, 50), ("varian_dihapus", -50, 0),
        ]
        assert sum(m.jumlah for m in rows) == 0


def test_hapus_varian_satu_per_satu_menulis_mutasi_varian_dihapus(klien, varian, admin):
    respons = klien.delete(f"/produk-varian/{varian['id']}", headers=admin)
    assert respons.status_code == 200, respons.text
    assert respons.json()["stok_ditarik"] == 50
    with SessionLocal() as db:
        assert db.get(ProdukVarian, varian["id"]) is None
        rows = db.query(MutasiStok).filter_by(produk_varian_id=varian["id"]).order_by(MutasiStok.id).all()
        assert [(m.jenis, m.jumlah, m.stok_sesudah) for m in rows] == [
            ("saldo_awal", 50, 50), ("varian_dihapus", -50, 0),
        ]
        assert sum(m.jumlah for m in rows) == 0
