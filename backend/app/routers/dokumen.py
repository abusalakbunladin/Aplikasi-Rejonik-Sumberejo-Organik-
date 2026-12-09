import logging
from datetime import timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app import waktu
from app.deps import get_current_user, get_db
from app.models import Dokumen, KontenSitus
from app.schemas import DokumenResponse
from app.storage import UPLOAD_DIR, bersihkan_nama_dokumen, hapus_dokumen, simpan_dokumen

router = APIRouter(prefix="/dokumen", tags=["Dokumen"])
logger = logging.getLogger(__name__)


def pastikan_dokumen_ada(db: Session, dokumen_id: int | None) -> None:
    if dokumen_id is not None and not db.query(Dokumen.id).filter(Dokumen.id == dokumen_id).first():
        raise HTTPException(status_code=404, detail=f"Dokumen id {dokumen_id} tidak ditemukan")


def hapus_dokumen_bila_yatim(db: Session, dokumen_id: int | None) -> None:
    """Hapus metadata dan berkas setelah konten melepasnya; kegagalan bersih-bersih tidak menggagalkan simpan konten."""
    if dokumen_id is None:
        return
    try:
        dokumen = db.query(Dokumen).filter(Dokumen.id == dokumen_id).first()
        if dokumen is None:
            return
        dipakai = db.query(KontenSitus.id).filter(KontenSitus.dokumen_id == dokumen_id).first()
        if dipakai:
            return
        nama_file = dokumen.nama_file
        db.delete(dokumen)
        db.commit()
        hapus_dokumen(nama_file)
    except Exception:
        db.rollback()
        logger.exception("Gagal membersihkan dokumen yatim id=%s; akan dibersihkan saat unggah dokumen berikutnya", dokumen_id)


def bersihkan_dokumen_yatim_lama(db: Session) -> None:
    """Bersihkan unggahan yang tidak pernah disimpan ke konten dan telah berumur lebih dari 24 jam."""
    try:
        batas = waktu.sekarang_utc() - timedelta(days=1)
        kandidat = db.query(Dokumen).filter(Dokumen.tanggal < batas).all()
        for dokumen in kandidat:
            dipakai = db.query(KontenSitus.id).filter(KontenSitus.dokumen_id == dokumen.id).first()
            if dipakai:
                continue
            nama_file = dokumen.nama_file
            db.delete(dokumen)
            db.commit()
            hapus_dokumen(nama_file)
    except Exception:
        db.rollback()
        logger.exception("Gagal membersihkan sebagian dokumen yatim lama")


@router.post("", response_model=DokumenResponse)
def upload_dokumen(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    nama_file, mime, ukuran = simpan_dokumen(file)
    nama_asli = bersihkan_nama_dokumen(file.filename, Path(nama_file).suffix)
    try:
        dokumen = Dokumen(nama_file=nama_file, nama_asli=nama_asli, mime=mime, ukuran_byte=ukuran)
        db.add(dokumen)
        db.commit()
        db.refresh(dokumen)
    except Exception:
        db.rollback()
        hapus_dokumen(nama_file)
        logger.exception("Gagal menyimpan metadata dokumen unggahan oleh %s", current_user)
        raise
    bersihkan_dokumen_yatim_lama(db)
    return {
        "id": dokumen.id,
        "nama_asli": dokumen.nama_asli,
        "mime": dokumen.mime,
        "ukuran_byte": dokumen.ukuran_byte,
        "tanggal": dokumen.tanggal,
        "url_unduh": f"/api/dokumen/{dokumen.id}/unduh",
    }


@router.get("/{dokumen_id}/unduh", include_in_schema=True)
def unduh_dokumen(dokumen_id: int, db: Session = Depends(get_db)):
    dokumen = db.query(Dokumen).filter(Dokumen.id == dokumen_id).first()
    if dokumen is None:
        raise HTTPException(status_code=404, detail="Dokumen tidak ditemukan")

    aktif = db.query(KontenSitus.id).filter(
        KontenSitus.dokumen_id == dokumen_id,
        KontenSitus.aktif.is_(True),
    ).first()
    if aktif is None:
        raise HTTPException(status_code=404, detail="Dokumen tidak tersedia untuk diunduh")

    path = (UPLOAD_DIR / "dokumen" / dokumen.nama_file).resolve()
    folder = (UPLOAD_DIR / "dokumen").resolve()
    if path.parent != folder or not path.is_file():
        raise HTTPException(status_code=404, detail="Berkas dokumen tidak ditemukan di penyimpanan")

    return FileResponse(
        path,
        media_type=dokumen.mime,
        filename=dokumen.nama_asli,
        content_disposition_type="attachment",
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Cache-Control": "public, max-age=86400",
        },
    )


@router.delete("/{dokumen_id}")
def delete_dokumen(
    dokumen_id: int,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    dokumen = db.query(Dokumen).filter(Dokumen.id == dokumen_id).first()
    if dokumen is None:
        raise HTTPException(status_code=404, detail="Dokumen tidak ditemukan")
    jumlah = db.query(KontenSitus.id).filter(KontenSitus.dokumen_id == dokumen_id).count()
    if jumlah:
        raise HTTPException(status_code=400, detail=f"Dokumen ini masih dipakai oleh {jumlah} konten situs; kosongkan atau ganti dokumennya dulu")

    nama_file = dokumen.nama_file
    db.delete(dokumen)
    db.commit()
    hapus_dokumen(nama_file)
    return {"pesan": "Dokumen berhasil dihapus"}
