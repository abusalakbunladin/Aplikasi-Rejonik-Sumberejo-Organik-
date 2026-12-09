import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.deps import get_db, get_current_user
from app import mutasi_stok
from app.models import ProdukVarian, PenyesuaianStok
from app.schemas import PenyesuaianStokCreate, PenyesuaianStokResponse

router = APIRouter(prefix="/penyesuaian-stok", tags=["Penyesuaian Stok"])

logger = logging.getLogger(__name__)

@router.get("", response_model=list[PenyesuaianStokResponse])
def list_penyesuaian(db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    return db.query(PenyesuaianStok).order_by(PenyesuaianStok.tanggal.desc(), PenyesuaianStok.id.desc()).all()

@router.post("", response_model=PenyesuaianStokResponse)
def create_penyesuaian(data: PenyesuaianStokCreate, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    varian = db.query(ProdukVarian).filter(ProdukVarian.id == data.produk_varian_id).with_for_update().first()
    if not varian:
        raise HTTPException(status_code=404, detail="Varian produk tidak ditemukan")
    penyesuaian = PenyesuaianStok(**data.model_dump())
    db.add(penyesuaian)
    db.flush()
    try:
        mutasi_stok.ubah_stok(
            db, varian.id, -int(data.jumlah), "penyesuaian",
            rujukan_jenis="penyesuaian", rujukan_id=penyesuaian.id, oleh=current_user,
        )
    except mutasi_stok.MutasiStokError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e)) from e
    db.commit()
    db.refresh(penyesuaian)
    return penyesuaian


@router.delete("/{penyesuaian_id}")
def delete_penyesuaian(penyesuaian_id: int, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    """Admin: hapus satu catatan penyesuaian stok. Catatan ini adalah PENGURANGAN stok, jadi menghapusnya membatalkan
    pengurangan itu: stok varian dikembalikan sebesar `jumlah` (supaya riwayat dan stok tetap cocok)."""
    # Urutan kunci sama dengan pengemasan dan order: varian dulu, baru catatannya. Id varian dibaca di luar kunci;
    # rollback sesudahnya membuang snapshot transaksi (MySQL REPEATABLE READ) supaya pembacaan berikutnya terbaru.
    varian_id = db.query(PenyesuaianStok.produk_varian_id).filter(PenyesuaianStok.id == penyesuaian_id).scalar()
    db.rollback()
    if varian_id is None:
        raise HTTPException(status_code=404, detail="Catatan penyesuaian stok tidak ditemukan")

    varian = db.query(ProdukVarian).filter(ProdukVarian.id == varian_id).with_for_update().first()
    penyesuaian = db.query(PenyesuaianStok).filter(PenyesuaianStok.id == penyesuaian_id).with_for_update().first()
    if not penyesuaian or not varian:
        raise HTTPException(status_code=404, detail="Catatan penyesuaian stok tidak ditemukan")

    stok_sebelumnya = int(varian.stok or 0)
    jumlah = int(penyesuaian.jumlah)
    try:
        hasil_mutasi = mutasi_stok.ubah_stok(
            db, varian_id, jumlah, "penyesuaian",
            rujukan_jenis="penyesuaian_dihapus", rujukan_id=penyesuaian.id, oleh=current_user,
        )
    except mutasi_stok.MutasiStokError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e)) from e
    stok_baru = hasil_mutasi.stok_sesudah
    db.delete(penyesuaian)
    db.commit()
    logger.info(
        "Admin %s menghapus penyesuaian stok #%s (varian #%s, -%s pcs): stok %s -> %s",
        current_user, penyesuaian_id, varian_id, jumlah, stok_sebelumnya, stok_baru,
    )
    return {
        "pesan": f"Catatan penyesuaian stok #{penyesuaian_id} dihapus, stok dikembalikan {jumlah} pcs",
        "produk_varian_id": varian_id,
        "stok_dikembalikan": jumlah,
        "stok_sekarang": stok_baru,
    }
