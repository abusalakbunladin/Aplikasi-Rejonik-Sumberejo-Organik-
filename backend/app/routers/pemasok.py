import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.deps import get_db, get_current_user
from app.models import Pemasok, PenerimaanBahanBaku
from app.schemas import PemasokCreate, PemasokResponse

router = APIRouter(prefix="/pemasok", tags=["Katalog - Pemasok"])

logger = logging.getLogger(__name__)

@router.get("", response_model=list[PemasokResponse])
def list_pemasok(db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    return db.query(Pemasok).order_by(Pemasok.id).all()

@router.post("", response_model=PemasokResponse)
def create_pemasok(data: PemasokCreate, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    pemasok = Pemasok(**data.model_dump())
    db.add(pemasok)
    db.commit()
    db.refresh(pemasok)
    return pemasok


@router.delete("/{pemasok_id}")
def delete_pemasok(pemasok_id: int, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    """Admin: hapus pemasok. Ditolak bila masih punya catatan penerimaan bahan baku (riwayat pembelian tidak boleh
    kehilangan nama pemasoknya): hapus dulu penerimaannya."""
    # Kunci baris pemasok lebih dulu: penerimaan baru yang sedang disimpan (menahan kunci bersama pada pemasok ini)
    # selesai dulu, jadi hitungan di bawah tidak ketinggalan.
    pemasok = db.query(Pemasok).filter(Pemasok.id == pemasok_id).with_for_update().first()
    if not pemasok:
        raise HTTPException(status_code=404, detail="Pemasok tidak ditemukan")

    jumlah_penerimaan = db.query(PenerimaanBahanBaku).filter(PenerimaanBahanBaku.pemasok_id == pemasok_id).count()
    if jumlah_penerimaan > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Pemasok ini punya {jumlah_penerimaan} catatan penerimaan bahan baku, hapus catatan penerimaannya dulu",
        )

    nama = pemasok.nama
    db.delete(pemasok)
    db.commit()
    logger.info("Admin %s menghapus pemasok #%s (%s)", current_user, pemasok_id, nama)
    return {"pesan": f"Pemasok {nama} berhasil dihapus"}
