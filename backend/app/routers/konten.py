from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, selectinload

from app import konten_skema
from app.deps import get_db, get_current_user
from app.models import KontenSitus
from app.routers.media import pastikan_media_ada
from app.schemas import HalamanSitus, KontenCreate, KontenResponse, KontenUrutanUpdate

router = APIRouter(prefix="/konten", tags=["Konten Situs"])


def _query_urut(db: Session):
    return (
        db.query(KontenSitus)
        .options(selectinload(KontenSitus.gambar), selectinload(KontenSitus.gambar2))
        .order_by(KontenSitus.halaman, KontenSitus.bagian, KontenSitus.urutan, KontenSitus.id)
    )


def _periksa_bagian(data: KontenCreate) -> dict:
    bagian = konten_skema.cari_bagian(data.halaman, data.bagian)
    if bagian is None:
        raise HTTPException(
            status_code=422,
            detail=f"Bagian '{data.bagian}' tidak dikenal pada halaman '{data.halaman}'. Daftar bagian yang sah: GET /konten/skema",
        )
    asing = set(data.data) - konten_skema.kunci_data_sah(bagian)
    if asing:
        raise HTTPException(status_code=422, detail=f"Kolom tambahan tidak dikenal untuk bagian ini: {', '.join(sorted(asing))}")
    return bagian


@router.get("", response_model=list[KontenResponse])
def list_konten(halaman: HalamanSitus | None = None, bagian: str | None = None, db: Session = Depends(get_db)):
    query = _query_urut(db).filter(KontenSitus.aktif.is_(True))
    if halaman is not None:
        query = query.filter(KontenSitus.halaman == halaman)
    if bagian is not None:
        query = query.filter(KontenSitus.bagian == bagian)
    return query.all()


@router.get("/semua", response_model=list[KontenResponse])
def list_semua_konten(
    halaman: HalamanSitus | None = None,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    query = _query_urut(db)
    if halaman is not None:
        query = query.filter(KontenSitus.halaman == halaman)
    return query.all()


@router.get("/skema")
def skema_konten(current_user: str = Depends(get_current_user)):
    return konten_skema.skema_publik()


@router.put("/urutan")
def atur_urutan(data: KontenUrutanUpdate, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    ids = [i.id for i in data.urutan]
    if len(set(ids)) != len(ids):
        raise HTTPException(status_code=422, detail="ID konten tidak boleh dobel")
    baris = {k.id: k for k in db.query(KontenSitus).filter(KontenSitus.id.in_(ids)).all()}
    hilang = [i for i in ids if i not in baris]
    if hilang:
        raise HTTPException(status_code=404, detail=f"Konten id {hilang[0]} tidak ditemukan")
    for k in baris.values():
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

    isi = data.model_dump()
    if not bagian["daftar"]:
        sudah = db.query(KontenSitus).filter(KontenSitus.halaman == data.halaman, KontenSitus.bagian == data.bagian).count()
        maks = konten_skema.maks_item(bagian)
        if sudah >= maks:
            raise HTTPException(status_code=400, detail=f"Bagian '{bagian['label']}' hanya punya {maks} tempat dan semuanya sudah terisi; ubah isi yang ada")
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
    bagian = _periksa_bagian(data)
    pastikan_media_ada(db, data.gambar_id)
    pastikan_media_ada(db, data.gambar2_id)

    isi = data.model_dump()
    if not bagian["daftar"]:
        if (data.halaman, data.bagian) != (konten.halaman, konten.bagian):
            raise HTTPException(status_code=400, detail="Item pada bagian tetap tidak bisa dipindahkan ke bagian lain")
        isi["urutan"] = konten.urutan
        isi["aktif"] = True
    for field, value in isi.items():
        setattr(konten, field, value)
    db.commit()
    db.refresh(konten)
    return konten


@router.delete("/{konten_id}")
def delete_konten(konten_id: int, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    konten = db.query(KontenSitus).filter(KontenSitus.id == konten_id).first()
    if not konten:
        raise HTTPException(status_code=404, detail="Konten tidak ditemukan")
    bagian = konten_skema.cari_bagian(konten.halaman, konten.bagian)
    if bagian is not None and not bagian["daftar"]:
        raise HTTPException(status_code=400, detail=f"Bagian '{bagian['label']}' bersifat tetap sehingga itemnya tidak bisa dihapus; kosongkan isinya bila tidak dipakai")
    db.delete(konten)
    db.commit()
    return {"pesan": "Konten berhasil dihapus"}
