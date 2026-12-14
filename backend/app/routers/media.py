import logging
import os
import re
from collections import defaultdict

from sqlalchemy import or_

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.deps import get_db, get_current_user
from app.models import Media, Produk, KontenSitus
from app.schemas import MediaNamaUpdate, MediaResponse
from app.storage import simpan_gambar, hapus_file, maks_batch_mb

router = APIRouter(prefix="/media", tags=["Media"])
logger = logging.getLogger(__name__)
MAKS_FILE_BATCH = 20
EKSTENSI_MIME = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/svg+xml": ".svg",
}


def _nama_asli_unik(db: Session, nama: str | None, mime: str, kecuali_id: int | None = None) -> str:
    """Bersihkan nama tampilan dan tambahkan (1), (2), dst. tanpa mengubah ekstensi format."""
    ekstensi = EKSTENSI_MIME.get(mime, ".img")
    nama = str(nama or "").replace("\\", "/").rsplit("/", 1)[-1]
    nama = re.sub(r"[\x00-\x1f\x7f]", "", nama).strip(" .")
    dasar = os.path.splitext(nama)[0].strip(" .") or "gambar"
    dasar = dasar[: 255 - len(ekstensi)].rstrip(" .") or "gambar"

    sudah_dipakai = {
        str(nama_ada).casefold()
        for media_id, nama_ada in db.query(Media.id, Media.nama_asli).filter(Media.nama_asli.isnot(None)).all()
        if media_id != kecuali_id and nama_ada
    }
    kandidat = f"{dasar}{ekstensi}"
    urutan = 1
    while kandidat.casefold() in sudah_dipakai:
        akhiran = f" ({urutan}){ekstensi}"
        kandidat = f"{dasar[: 255 - len(akhiran)].rstrip(' .') or 'gambar'}{akhiran}"
        urutan += 1
    return kandidat


def pastikan_media_ada(db: Session, media_id: int | None):
    if media_id is not None and not db.query(Media.id).filter(Media.id == media_id).first():
        raise HTTPException(status_code=404, detail=f"Media id {media_id} tidak ditemukan")


def _simpan_metadata(db: Session, file: UploadFile, alt_text: str | None):
    nama_file, mime, ukuran = simpan_gambar(file)
    try:
        media = Media(
            nama_file=nama_file,
            nama_asli=_nama_asli_unik(db, file.filename, mime),
            mime=mime,
            ukuran_byte=ukuran,
            alt_text=alt_text,
        )
        db.add(media)
        db.commit()
    except Exception:
        db.rollback()
        hapus_file(nama_file)
        raise
    db.refresh(media)
    return media


@router.get("", response_model=list[MediaResponse])
def list_media(db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    """Daftar media beserta lokasi pemakaian, dihitung dengan dua query relasi (tanpa N+1)."""
    daftar = db.query(Media).order_by(Media.tanggal.desc(), Media.id.desc()).all()
    pemakaian: dict[int, set[str]] = defaultdict(set)

    # Satu query untuk seluruh produk yang memiliki gambar. Satu produk dihitung satu kali.
    produk_bergambar = db.query(Produk.id, Produk.gambar_id, Produk.nama).filter(Produk.gambar_id.isnot(None)).all()
    for produk_id, gambar_id, nama in produk_bergambar:
        pemakaian[gambar_id].add(f"Produk: {nama} (#{produk_id})")

    # Satu query untuk seluruh konten yang memakai salah satu dari dua kolom gambar.
    konten_bergambar = (
        db.query(KontenSitus.id, KontenSitus.gambar_id, KontenSitus.gambar2_id, KontenSitus.halaman, KontenSitus.bagian, KontenSitus.judul)
        .filter(or_(KontenSitus.gambar_id.isnot(None), KontenSitus.gambar2_id.isnot(None)))
        .all()
    )
    for konten_id, gambar_id, gambar2_id, halaman, bagian, judul in konten_bergambar:
        label = f"Konten: {halaman}/{bagian}" + (f" — {judul}" if judul else "") + f" (#{konten_id})"
        if gambar_id is not None:
            pemakaian[gambar_id].add(label)
        if gambar2_id is not None:
            pemakaian[gambar2_id].add(label)

    hasil = []
    for media in daftar:
        data = MediaResponse.model_validate(media).model_dump(mode="json")
        data["dipakai_di"] = sorted(pemakaian.get(media.id, set()))
        data["jumlah_dipakai"] = len(data["dipakai_di"])
        hasil.append(data)
    return hasil


@router.post("", response_model=MediaResponse)
def upload_media(
    file: UploadFile = File(...),
    alt_text: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    alt_text = (alt_text or "").strip() or None
    if alt_text and len(alt_text) > 250:
        raise HTTPException(status_code=422, detail="alt_text maksimal 250 karakter")
    return _simpan_metadata(db, file, alt_text)


@router.put("/{media_id}/gambar", response_model=MediaResponse)
def ganti_gambar_media(
    media_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Ganti isi file pada identitas media yang sama agar semua relasi produk/konten tetap tertaut."""
    media = db.query(Media).filter(Media.id == media_id).first()
    if not media:
        raise HTTPException(status_code=404, detail="Media tidak ditemukan")

    nama_file_baru, mime_baru, ukuran_baru = simpan_gambar(file)
    nama_file_lama = media.nama_file
    try:
        media.nama_file = nama_file_baru
        media.mime = mime_baru
        media.ukuran_byte = ukuran_baru
        # ID, nama tampilan, teks alternatif, dan seluruh referensi produk/konten dipertahankan.
        db.commit()
    except Exception:
        db.rollback()
        hapus_file(nama_file_baru)
        raise

    db.refresh(media)
    hapus_file(nama_file_lama)
    return media


@router.patch("/{media_id}/nama", response_model=MediaResponse)
def ubah_nama_media(
    media_id: int,
    data: MediaNamaUpdate,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    media = db.query(Media).filter(Media.id == media_id).first()
    if not media:
        raise HTTPException(status_code=404, detail="Media tidak ditemukan")

    media.nama_asli = _nama_asli_unik(db, data.nama_asli, media.mime, kecuali_id=media.id)
    db.commit()
    db.refresh(media)
    return media


@router.post("/batch")
def upload_media_batch(
    files: list[UploadFile] = File(...),
    alt_text: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Unggah beberapa gambar dalam satu permintaan; kegagalan satu file tidak membatalkan file lainnya."""
    alt_text = (alt_text or "").strip() or None
    if alt_text and len(alt_text) > 250:
        raise HTTPException(status_code=422, detail="alt_text maksimal 250 karakter")
    if not files:
        raise HTTPException(status_code=422, detail="Pilih minimal satu file gambar.")
    if len(files) > MAKS_FILE_BATCH:
        raise HTTPException(status_code=422, detail=f"Maksimal {MAKS_FILE_BATCH} file dalam satu kali unggah.")

    maks_total_bytes = int(maks_batch_mb() * 1024 * 1024)

    hasil = []
    total_tersimpan = 0
    for nomor_file, file in enumerate(files, start=1):
        nama_asli = (file.filename or "tanpa nama")[:255]
        try:
            media = _simpan_metadata(db, file, alt_text)
            if total_tersimpan + media.ukuran_byte > maks_total_bytes:
                # Gambar tidak boleh tertinggal di database/disk bila batas total batch terlampaui.
                nama_file_kelebihan = media.nama_file
                db.delete(media)
                db.commit()
                hapus_file(nama_file_kelebihan)
                raise HTTPException(
                    status_code=413,
                    detail=f"Total unggahan massal maksimal {maks_total_bytes / 1048576:g} MB.",
                )
            total_tersimpan += media.ukuran_byte
            hasil.append({"nama_asli": media.nama_asli, "status": "berhasil", "media": MediaResponse.model_validate(media).model_dump(mode="json")})
        except HTTPException as err:
            hasil.append({"nama_asli": nama_asli, "status": "gagal", "pesan": err.detail})
        except Exception:
            db.rollback()
            logger.exception("Gagal mengunggah media batch (file ke-%s)", nomor_file)
            hasil.append({"nama_asli": nama_asli, "status": "gagal", "pesan": "Terjadi kesalahan saat menyimpan file."})
        finally:
            file.file.close()

    berhasil = sum(1 for item in hasil if item["status"] == "berhasil")
    return {"total": len(hasil), "berhasil": berhasil, "gagal": len(hasil) - berhasil, "hasil": hasil}


@router.delete("/{media_id}")
def delete_media(media_id: int, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    media = db.query(Media).filter(Media.id == media_id).first()
    if not media:
        raise HTTPException(status_code=404, detail="Media tidak ditemukan")

    jumlah_produk = db.query(Produk).filter(Produk.gambar_id == media_id).count()
    if jumlah_produk > 0:
        raise HTTPException(status_code=400, detail=f"Gambar ini masih dipakai oleh {jumlah_produk} produk, ganti gambar produknya dulu")

    jumlah_konten = db.query(KontenSitus).filter((KontenSitus.gambar_id == media_id) | (KontenSitus.gambar2_id == media_id)).count()
    if jumlah_konten > 0:
        raise HTTPException(status_code=400, detail=f"Gambar ini masih dipakai oleh {jumlah_konten} konten situs, ganti atau hapus kontennya dulu")

    nama_file = media.nama_file
    db.delete(media)
    db.commit()
    hapus_file(nama_file)
    return {"pesan": "Gambar berhasil dihapus"}
