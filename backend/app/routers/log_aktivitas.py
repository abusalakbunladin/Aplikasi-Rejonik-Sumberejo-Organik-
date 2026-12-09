from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import log_aktivitas, waktu
from app.deps import butuh_pemilik, get_db
from app.models import LogAktivitas
from app.schemas import LogAktivitasHalaman

router = APIRouter(prefix="/log-aktivitas", tags=["Keamanan - Log aktivitas"])


@router.get("", response_model=LogAktivitasHalaman)
def baca_log_aktivitas(
    aksi: str | None = Query(None, description="Salah satu aksi: " + ", ".join(log_aktivitas.AKSI_SAH)),
    oleh: str | None = Query(None, max_length=50, description="Username pelaku (persis)"),
    dari: date | None = Query(None, description="Tanggal WIB (YYYY-MM-DD), inklusif"),
    sampai: date | None = Query(None, description="Tanggal WIB (YYYY-MM-DD), inklusif"),
    halaman: int = Query(1, ge=1),
    per_halaman: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    # Dependensi ini diperiksa lebih dulu daripada parameter di atas: admin biasa selalu 403, tanpa login selalu 401.
    pemilik: str = Depends(butuh_pemilik),
):
    """PEMILIK: baca log aktivitas, terbaru lebih dulu. Hanya membaca. Filter `aksi`, `oleh`, dan rentang tanggal WIB (`dari` dan/atau
    `sampai`, inklusif; batas dihitung `>= awal hari dari` dan `< awal hari sesudah sampai`). Log tidak memuat data pribadi."""
    if aksi is not None and aksi not in log_aktivitas.AKSI_SAH:
        raise HTTPException(status_code=422, detail=f"Aksi tidak dikenal. Pilihan: {', '.join(log_aktivitas.AKSI_SAH)}.")
    for nama, tanggal in (("dari", dari), ("sampai", sampai)):
        if tanggal is not None and not (waktu.TANGGAL_TERAWAL <= tanggal <= waktu.TANGGAL_TERAKHIR):
            raise HTTPException(status_code=422, detail=f"`{nama}` harus antara {waktu.TANGGAL_TERAWAL.isoformat()} dan {waktu.TANGGAL_TERAKHIR.isoformat()}.")
    if dari is not None and sampai is not None and dari > sampai:
        raise HTTPException(status_code=422, detail="Tanggal `dari` tidak boleh setelah `sampai`.")

    q = db.query(LogAktivitas)
    if aksi is not None:
        q = q.filter(LogAktivitas.aksi == aksi)
    if oleh is not None:
        q = q.filter(LogAktivitas.oleh == oleh)
    if dari is not None:
        q = q.filter(LogAktivitas.waktu >= waktu.awal_hari_wib_ke_utc(dari))
    if sampai is not None:
        q = q.filter(LogAktivitas.waktu < waktu.awal_hari_wib_ke_utc(sampai + timedelta(days=1)))

    total = q.count()
    baris = q.order_by(LogAktivitas.id.desc()).offset((halaman - 1) * per_halaman).limit(per_halaman).all()
    return {
        "total": total,
        "halaman": halaman,
        "per_halaman": per_halaman,
        "item": [
            {"id": b.id, "waktu": waktu.iso_wib(b.waktu), "oleh": b.oleh, "aksi": b.aksi, "objek": b.objek, "ringkasan": b.ringkasan}
            for b in baris
        ],
    }
