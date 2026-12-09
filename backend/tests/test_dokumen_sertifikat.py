import pytest

from app.storage import UPLOAD_DIR, simpan_dokumen

PDF = b"%PDF-1.4\n% dokumen uji\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"gambar-uji"


def unggah_pdf(klien, admin, nama="Sertifikat Organik.pdf", isi=PDF):
    return klien.post("/dokumen", headers=admin, files={"file": (nama, isi, "application/pdf")})


def buat_konten_sertifikat(klien, admin, dokumen_id, aktif=True):
    return klien.post("/konten", headers=admin, json={
        "halaman": "sertifikasi", "bagian": "sertifikat", "judul": "Sertifikat Organik",
        "deskripsi": "Dokumen uji", "dokumen_id": dokumen_id, "aktif": aktif, "data": {},
    })


def test_pdf_valid_terunggah_dan_file_ada(klien, admin):
    r = unggah_pdf(klien, admin)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["mime"] == "application/pdf"
    assert data["ukuran_byte"] == len(PDF)
    assert data["url_unduh"] == f"/api/dokumen/{data['id']}/unduh"
    from app.database import SessionLocal
    from app.models import Dokumen
    with SessionLocal() as db:
        nama_file = db.query(Dokumen.nama_file).filter(Dokumen.id == data["id"]).scalar()
    path = UPLOAD_DIR / "dokumen" / nama_file
    assert path.is_file()
    assert path.read_bytes() == PDF


@pytest.mark.parametrize("nama,isi", [
    ("palsu.pdf", b"bukan pdf"),
    ("program.exe.pdf", b"MZ executable"),
    ("halaman.html.pdf", b"<html><script>alert(1)</script></html>"),
    ("vektor.svg", b"<svg xmlns='http://www.w3.org/2000/svg'><rect width='2' height='2'/></svg>"),
])
def test_format_bukan_pdf_foto_ditolak(klien, admin, nama, isi):
    r = unggah_pdf(klien, admin, nama, isi)
    assert r.status_code == 400
    assert "Format dokumen tidak didukung" in r.json()["detail"]


def test_dokumen_melebihi_batas_ditolak_413(klien, admin, monkeypatch):
    monkeypatch.setenv("UPLOAD_DOKUMEN_MAKS_MB", "0")
    r = unggah_pdf(klien, admin, isi=PDF)
    assert r.status_code == 413


def test_unggah_tanpa_login_401(klien):
    r = klien.post("/dokumen", files={"file": ("uji.pdf", PDF, "application/pdf")})
    assert r.status_code == 401


def test_unggah_cookie_tanpa_header_x_requested_with_403(klien, admin):
    login = klien.post("/login", data={"username": "admin", "password": "Rahasia#123"})
    assert login.status_code == 200, login.text
    r = klien.post("/dokumen", files={"file": ("uji.pdf", PDF, "application/pdf")})
    assert r.status_code == 403


def test_dokumen_yatim_tidak_bisa_diunduh(klien, admin):
    data = unggah_pdf(klien, admin).json()
    r = klien.get(f"/dokumen/{data['id']}/unduh")
    assert r.status_code == 404


def test_dokumen_aktif_bisa_diunduh_dengan_header_aman(klien, admin):
    data = unggah_pdf(klien, admin, "Sertifikat Organik ä.pdf").json()
    konten = buat_konten_sertifikat(klien, admin, data["id"])
    assert konten.status_code == 200, konten.text
    r = klien.get(f"/dokumen/{data['id']}/unduh")
    assert r.status_code == 200
    assert r.content == PDF
    assert r.headers["content-type"].startswith("application/pdf")
    assert "attachment" in r.headers["content-disposition"].lower()
    assert "filename*=" in r.headers["content-disposition"].lower()
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["content-security-policy"] == "default-src 'none'; sandbox"
    assert r.headers["cache-control"] == "public, max-age=86400"


def test_item_tidak_aktif_tidak_bisa_diunduh(klien, admin):
    data = unggah_pdf(klien, admin).json()
    konten = buat_konten_sertifikat(klien, admin, data["id"], aktif=False)
    assert konten.status_code == 200, konten.text
    r = klien.get(f"/dokumen/{data['id']}/unduh")
    assert r.status_code == 404


def test_dokumen_tidak_bisa_diakses_melalui_uploads(klien, admin, situs):
    data = unggah_pdf(klien, admin).json()
    with __import__("app.database", fromlist=["SessionLocal"]).SessionLocal() as db:
        from app.models import Dokumen
        dok = db.query(Dokumen).filter(Dokumen.id == data["id"]).one()
        nama = dok.nama_file
    assert situs.get(f"/api/uploads/dokumen/{nama}").status_code == 404


def test_konten_menolak_dokumen_hilang_dan_bagian_tanpa_kolom_dokumen(klien, admin):
    payload = {"halaman": "sertifikasi", "bagian": "sertifikat", "judul": "Sertifikat", "dokumen_id": 987654321}
    assert klien.post("/konten", headers=admin, json=payload).status_code == 404
    payload = {"halaman": "home", "bagian": "hero", "judul": "Hero", "dokumen_id": 987654321}
    assert klien.post("/konten", headers=admin, json=payload).status_code == 422


def test_delete_dokumen_dipakai_menolak_dan_dokumen_yatim_menghapus_file(klien, admin):
    dipakai = unggah_pdf(klien, admin).json()
    assert buat_konten_sertifikat(klien, admin, dipakai["id"]).status_code == 200
    assert klien.delete(f"/dokumen/{dipakai['id']}", headers=admin).status_code == 400

    yatim = unggah_pdf(klien, admin, "hapus.pdf").json()
    from app.database import SessionLocal
    from app.models import Dokumen
    with SessionLocal() as db:
        nama = db.query(Dokumen.nama_file).filter(Dokumen.id == yatim["id"]).scalar()
    path = UPLOAD_DIR / "dokumen" / nama
    assert path.exists()
    r = klien.delete(f"/dokumen/{yatim['id']}", headers=admin)
    assert r.status_code == 200, r.text
    assert not path.exists()


def test_mengganti_dan_mengosongkan_konten_membersihkan_dokumen_lama(klien, admin):
    pertama = unggah_pdf(klien, admin, "pertama.pdf").json()
    konten = buat_konten_sertifikat(klien, admin, pertama["id"]).json()
    kedua = unggah_pdf(klien, admin, "kedua.pdf").json()
    from app.database import SessionLocal
    from app.models import Dokumen
    with SessionLocal() as db:
        nama_pertama = db.query(Dokumen.nama_file).filter(Dokumen.id == pertama["id"]).scalar()
    path_pertama = UPLOAD_DIR / "dokumen" / nama_pertama

    payload = {"halaman": "sertifikasi", "bagian": "sertifikat", "judul": "Sertifikat Organik", "deskripsi": "Dokumen uji", "dokumen_id": kedua["id"], "aktif": True, "data": {}}
    update = klien.put(f"/konten/{konten['id']}", headers=admin, json=payload)
    assert update.status_code == 200, update.text
    assert not path_pertama.exists()

    with SessionLocal() as db:
        nama_kedua = db.query(Dokumen.nama_file).filter(Dokumen.id == kedua["id"]).scalar()
    path_kedua = UPLOAD_DIR / "dokumen" / nama_kedua
    payload["dokumen_id"] = None
    update = klien.put(f"/konten/{konten['id']}", headers=admin, json=payload)
    assert update.status_code == 200, update.text
    assert not path_kedua.exists()


def test_konten_publik_dan_admin_membawa_metadata_dokumen(klien, admin):
    data = unggah_pdf(klien, admin).json()
    assert buat_konten_sertifikat(klien, admin, data["id"]).status_code == 200
    publik = klien.get("/konten?halaman=sertifikasi&bagian=sertifikat")
    assert publik.status_code == 200
    cocok = next(k for k in publik.json() if k["dokumen_id"] == data["id"])
    assert cocok["dokumen_url"] == data["url_unduh"]
    assert cocok["dokumen_nama"] == data["nama_asli"]
    admin_list = klien.get("/konten/semua?halaman=sertifikasi", headers=admin)
    assert any(k["dokumen_mime"] == "application/pdf" for k in admin_list.json())


def test_konten_dihapus_membersihkan_dokumen(klien, admin):
    data = unggah_pdf(klien, admin).json()
    konten = buat_konten_sertifikat(klien, admin, data["id"]).json()
    from app.database import SessionLocal
    from app.models import Dokumen
    with SessionLocal() as db:
        nama = db.query(Dokumen.nama_file).filter(Dokumen.id == data["id"]).scalar()
    path = UPLOAD_DIR / "dokumen" / nama
    assert klien.delete(f"/konten/{konten['id']}", headers=admin).status_code == 200
    assert not path.exists()


def test_simpan_dokumen_memeriksa_isi_bukan_nama_atau_mime():
    from io import BytesIO
    from starlette.datastructures import UploadFile
    file = UploadFile(filename="gambar.jpg", file=BytesIO(PDF), headers={"content-type": "image/jpeg"})
    nama, mime, ukuran = simpan_dokumen(file)
    assert nama.endswith(".pdf")
    assert mime == "application/pdf"
    assert ukuran == len(PDF)
    (UPLOAD_DIR / "dokumen" / nama).unlink(missing_ok=True)


def test_foto_png_valid_dapat_diunggah(klien, admin):
    r = klien.post("/dokumen", headers=admin, files={"file": ("scan.png", PNG, "application/octet-stream")})
    assert r.status_code == 200, r.text
    assert r.json()["mime"] == "image/png"
    assert r.json()["nama_asli"] == "scan.png"


def test_file_hilang_di_disk_menghasilkan_404_bukan_500(klien, admin):
    data = unggah_pdf(klien, admin).json()
    assert buat_konten_sertifikat(klien, admin, data["id"]).status_code == 200
    from app.database import SessionLocal
    from app.models import Dokumen
    with SessionLocal() as db:
        nama = db.query(Dokumen.nama_file).filter(Dokumen.id == data["id"]).scalar()
    (UPLOAD_DIR / "dokumen" / nama).unlink()
    r = klien.get(f"/dokumen/{data['id']}/unduh")
    assert r.status_code == 404
    assert "tidak ditemukan" in r.json()["detail"].lower()


def test_update_klien_lama_tanpa_dokumen_id_tidak_mengosongkan_relasi(klien, admin):
    data = unggah_pdf(klien, admin).json()
    konten = buat_konten_sertifikat(klien, admin, data["id"]).json()
    payload_lama = {
        "halaman": "sertifikasi", "bagian": "sertifikat", "judul": "Sertifikat Organik revisi",
        "deskripsi": "Update dari klien versi lama", "gambar_id": None, "gambar2_id": None,
        "data": {}, "aktif": True,
    }
    update = klien.put(f"/konten/{konten['id']}", headers=admin, json=payload_lama)
    assert update.status_code == 200, update.text
    assert update.json()["dokumen_id"] == data["id"]


def test_unggah_membersihkan_dokumen_yatim_lebih_dari_24_jam(klien, admin):
    from datetime import timedelta
    from uuid import uuid4
    from app import waktu
    from app.database import SessionLocal
    from app.models import Dokumen

    nama_yatim = f"{uuid4().hex}.pdf"
    nama_dipakai = f"{uuid4().hex}.pdf"
    folder = UPLOAD_DIR / "dokumen"
    folder.mkdir(parents=True, exist_ok=True)
    path_yatim = folder / nama_yatim
    path_dipakai = folder / nama_dipakai
    path_yatim.write_bytes(PDF)
    path_dipakai.write_bytes(PDF)
    sudah_lama = waktu.sekarang_utc() - timedelta(days=2)
    with SessionLocal() as db:
        yatim = Dokumen(nama_file=nama_yatim, nama_asli="yatim.pdf", mime="application/pdf", ukuran_byte=len(PDF), tanggal=sudah_lama)
        dipakai = Dokumen(nama_file=nama_dipakai, nama_asli="dipakai.pdf", mime="application/pdf", ukuran_byte=len(PDF), tanggal=sudah_lama)
        db.add_all([yatim, dipakai])
        db.commit()
        db.refresh(yatim)
        db.refresh(dipakai)
        id_dipakai = dipakai.id

    assert buat_konten_sertifikat(klien, admin, id_dipakai).status_code == 200
    assert unggah_pdf(klien, admin, "pemicu-pembersihan.pdf").status_code == 200

    with SessionLocal() as db:
        assert db.query(Dokumen.id).filter(Dokumen.nama_file == nama_yatim).first() is None
        assert db.query(Dokumen.id).filter(Dokumen.nama_file == nama_dipakai).first() is not None
    assert not path_yatim.exists()
    assert path_dipakai.exists()
