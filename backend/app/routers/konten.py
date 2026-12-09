import logging

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app import konten_skema
from app.deps import get_db, get_current_user
from app.models import KontenSitus
from app.routers.media import pastikan_media_ada
from app.routers.dokumen import hapus_dokumen_bila_yatim, pastikan_dokumen_ada
from app.schemas import HalamanSitus, KontenCreate, KontenResponse, KontenUrutanUpdate
from app.storage import url_media

router = APIRouter(prefix="/konten", tags=["Konten Situs"])
logger = logging.getLogger(__name__)
BAGIAN_STATISTIK_BERANDA = ("home", "pencapaian")


def _tolak_statistik_beranda(halaman: str, bagian: str) -> None:
    if (halaman, bagian) == BAGIAN_STATISTIK_BERANDA:
        raise HTTPException(
            status_code=400,
            detail="Statistik beranda dihitung otomatis dari buku penjualan, stok produk, dan pemasok; nilainya tidak dapat diubah melalui Konten Halaman.",
        )


def _konten_bawaan(halaman: str | None, bagian: str | None) -> list[dict]:
    """Isi bawaan (konten_bawaan.json) dalam bentuk yang sama dengan jawaban /konten. id negatif = bukan dari database."""
    media = konten_skema.muat().get("media", {})
    hasil: list[dict] = []
    for b in konten_skema.daftar_bagian():
        if (halaman and b["halaman"] != halaman) or (bagian and b["nama"] != bagian):
            continue
        for urutan, item in enumerate(b["item"]):
            g, g2 = item.get("gambar"), item.get("gambar2")
            hasil.append({
                "id": -(len(hasil) + 1), "halaman": b["halaman"], "bagian": b["nama"], "urutan": urutan,
                "judul": item.get("judul"), "subjudul": item.get("subjudul"), "deskripsi": item.get("deskripsi"),
                "gambar_id": None, "gambar_url": url_media(g) if g else None, "gambar_alt": (media.get(g) or {}).get("alt") if g else None,
                "gambar2_id": None, "gambar2_url": url_media(g2) if g2 else None, "gambar2_alt": (media.get(g2) or {}).get("alt") if g2 else None,
                "dokumen_id": None, "dokumen_url": None, "dokumen_nama": None, "dokumen_mime": None, "dokumen_ukuran": None,
                "data": item.get("data") or {}, "aktif": True,
            })
    return hasil


def _query_urut(db: Session):
    return (
        db.query(KontenSitus)
        .options(selectinload(KontenSitus.gambar), selectinload(KontenSitus.gambar2), selectinload(KontenSitus.dokumen))
        .order_by(KontenSitus.halaman, KontenSitus.bagian, KontenSitus.urutan, KontenSitus.id)
    )


def _periksa_bagian(data: KontenCreate) -> dict:
    """Bagian harus terdaftar di konten_bawaan.json dan kolom `data`-nya harus dikenal."""
    _tolak_statistik_beranda(data.halaman, data.bagian)
    bagian = konten_skema.cari_bagian(data.halaman, data.bagian)
    if bagian is None:
        raise HTTPException(
            status_code=422,
            detail=f"Bagian '{data.bagian}' tidak dikenal pada halaman '{data.halaman}'. Daftar bagian yang sah: GET /konten/skema",
        )
    for kolom in bagian["kolom"]:
        maks_panjang = konten_skema.maks_panjang_kolom(bagian, kolom)
        if maks_panjang is None:
            continue
        nama = kolom["nama"]
        nilai = data.data.get(nama.split(".", 1)[1]) if nama.startswith("data.") else getattr(data, nama, None)
        if isinstance(nilai, str) and len(nilai) > maks_panjang:
            raise HTTPException(status_code=422, detail=f"{kolom['label']} maksimal {maks_panjang} karakter")
    asing = set(data.data) - konten_skema.kunci_data_sah(bagian)
    if asing:
        raise HTTPException(status_code=422, detail=f"Kolom tambahan tidak dikenal untuk bagian ini: {', '.join(sorted(asing))}")
    boleh_dokumen = any(k.get("nama") == "dokumen" and k.get("jenis") == "dokumen" for k in bagian["kolom"])
    if data.dokumen_id is not None and not boleh_dokumen:
        raise HTTPException(status_code=422, detail="Kolom dokumen tidak tersedia pada bagian konten ini")
    for kolom in bagian["kolom"]:
        if not kolom.get("wajib"):
            continue
        nama = kolom["nama"]
        if nama == "gambar":
            nilai = data.gambar_id
        elif nama == "gambar2":
            nilai = data.gambar2_id
        elif nama == "dokumen":
            nilai = data.dokumen_id
        elif nama.startswith("data."):
            nilai = data.data.get(nama.split(".", 1)[1])
        else:
            nilai = getattr(data, nama, None)
        if nilai is None or (isinstance(nilai, str) and not nilai.strip()):
            raise HTTPException(status_code=422, detail=f"Kolom '{kolom['label']}' wajib diisi")
    return bagian


@router.get("", response_model=list[KontenResponse])
def list_konten(response: Response, halaman: HalamanSitus | None = None, bagian: str | None = None, db: Session = Depends(get_db)):
    """Publik. Hanya konten yang aktif; dibaca situs publik untuk menampilkan semua teks dan gambar.

    Bila database tidak bisa dibaca (mati/terputus), situs tetap tampil dengan isi bawaan (konten_bawaan.json) dan
    jawaban membawa header `X-Konten-Sumber: bawaan`, bukan halaman galat. Perubahan admin muncul lagi begitu
    database pulih."""
    try:
        query = _query_urut(db).filter(KontenSitus.aktif.is_(True))
        if halaman is not None:
            query = query.filter(KontenSitus.halaman == halaman)
        if bagian is not None:
            query = query.filter(KontenSitus.bagian == bagian)
        return query.all()
    except SQLAlchemyError:
        logger.exception("Database tidak bisa dibaca; /konten memakai isi bawaan (konten_bawaan.json)")
        response.headers["X-Konten-Sumber"] = "bawaan"
        return _konten_bawaan(getattr(halaman, "value", halaman), bagian)


@router.get("/semua", response_model=list[KontenResponse])
def list_semua_konten(
    halaman: HalamanSitus | None = None,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Admin. Termasuk konten yang dinonaktifkan."""
    query = _query_urut(db)
    if halaman is not None:
        query = query.filter(KontenSitus.halaman == halaman)
    return query.all()


@router.get("/skema")
def skema_konten(current_user: str = Depends(get_current_user)):
    """Admin. Daftar halaman dan bagian beserta kolom yang dipakai, untuk membentuk formulir pengeditan."""
    return konten_skema.skema_publik()


@router.put("/urutan")
def atur_urutan(data: KontenUrutanUpdate, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    """Admin. Menyusun ulang urutan beberapa item sekaligus (hanya untuk bagian berupa daftar)."""
    ids = [i.id for i in data.urutan]
    if len(set(ids)) != len(ids):
        raise HTTPException(status_code=422, detail="ID konten tidak boleh dobel")
    baris = {k.id: k for k in db.query(KontenSitus).filter(KontenSitus.id.in_(ids)).all()}
    hilang = [i for i in ids if i not in baris]
    if hilang:
        raise HTTPException(status_code=404, detail=f"Konten id {hilang[0]} tidak ditemukan")
    for k in baris.values():
        _tolak_statistik_beranda(k.halaman, k.bagian)
        bagian = konten_skema.cari_bagian(k.halaman, k.bagian)
        if bagian is not None and not bagian["daftar"]:
            raise HTTPException(status_code=400, detail=f"Bagian '{bagian['label']}' bersifat tetap, urutannya tidak bisa diubah")
    for item in data.urutan:
        baris[item.id].urutan = item.urutan
    db.commit()
    return {"pesan": "Urutan disimpan"}


@router.post("", response_model=KontenResponse)
def create_konten(data: KontenCreate, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    bagian = _periksa_bagian(data)
    pastikan_media_ada(db, data.gambar_id)
    pastikan_media_ada(db, data.gambar2_id)
    pastikan_dokumen_ada(db, data.dokumen_id)

    isi = data.model_dump()
    sudah = db.query(KontenSitus).filter(KontenSitus.halaman == data.halaman, KontenSitus.bagian == data.bagian).count()
    maks = konten_skema.maks_item(bagian)
    if maks is not None and sudah >= maks:
        if bagian["daftar"]:
            detail = f"Bagian '{bagian['label']}' maksimal {maks} item"
        else:
            detail = f"Bagian '{bagian['label']}' hanya punya {maks} tempat dan semuanya sudah terisi; ubah isi yang ada"
        raise HTTPException(status_code=400, detail=detail)
    if not bagian["daftar"]:
        # Bagian tetap: letak tiap item sudah dipatok di desain halaman, jadi jumlahnya dibatasi dan urutannya otomatis.
        isi["urutan"] = sudah
        isi["aktif"] = True
    konten = KontenSitus(**isi)
    db.add(konten)
    db.commit()
    db.refresh(konten)
    return konten


@router.put("/{konten_id}", response_model=KontenResponse)
def update_konten(konten_id: int, data: KontenCreate, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    konten = db.query(KontenSitus).filter(KontenSitus.id == konten_id).first()
    if not konten:
        raise HTTPException(status_code=404, detail="Konten tidak ditemukan")
    _tolak_statistik_beranda(konten.halaman, konten.bagian)
    bagian = _periksa_bagian(data)
    if bagian["daftar"] and (data.halaman, data.bagian) != (konten.halaman, konten.bagian):
        maks = konten_skema.maks_item(bagian)
        if maks is not None:
            sudah = db.query(KontenSitus).filter(KontenSitus.halaman == data.halaman, KontenSitus.bagian == data.bagian).count()
            if sudah >= maks:
                raise HTTPException(status_code=400, detail=f"Bagian '{bagian['label']}' maksimal {maks} item")
    pastikan_media_ada(db, data.gambar_id)
    pastikan_media_ada(db, data.gambar2_id)
    pastikan_dokumen_ada(db, data.dokumen_id)
    dokumen_lama_id = konten.dokumen_id

    isi = data.model_dump()
    # Klien lama belum mengirim dokumen_id. Pada PUT penuh, ketiadaan field berarti pertahankan
    # relasi dokumen yang sudah ada; null eksplisit tetap berarti kosongkan.
    if "dokumen_id" not in data.model_fields_set:
        isi["dokumen_id"] = konten.dokumen_id
    if not bagian["daftar"]:
        if (data.halaman, data.bagian) != (konten.halaman, konten.bagian):
            raise HTTPException(status_code=400, detail="Item pada bagian tetap tidak bisa dipindahkan ke bagian lain")
        isi["urutan"] = konten.urutan
        isi["aktif"] = True
    for field, value in isi.items():
        setattr(konten, field, value)
    db.commit()
    db.refresh(konten)
    if dokumen_lama_id != konten.dokumen_id:
        hapus_dokumen_bila_yatim(db, dokumen_lama_id)
    return konten


@router.delete("/{konten_id}")
def delete_konten(konten_id: int, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    konten = db.query(KontenSitus).filter(KontenSitus.id == konten_id).first()
    if not konten:
        raise HTTPException(status_code=404, detail="Konten tidak ditemukan")
    _tolak_statistik_beranda(konten.halaman, konten.bagian)
    bagian = konten_skema.cari_bagian(konten.halaman, konten.bagian)
    if bagian is not None and not bagian["daftar"]:
        raise HTTPException(status_code=400, detail=f"Bagian '{bagian['label']}' bersifat tetap sehingga itemnya tidak bisa dihapus; kosongkan isinya bila tidak dipakai")
    dokumen_lama_id = konten.dokumen_id
    db.delete(konten)
    db.commit()
    hapus_dokumen_bila_yatim(db, dokumen_lama_id)
    return {"pesan": "Konten berhasil dihapus"}
