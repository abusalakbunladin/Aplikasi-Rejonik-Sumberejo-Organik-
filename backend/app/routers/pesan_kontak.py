from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.captcha import wajib_captcha
from app.deps import get_db, get_current_user
from app.models import PesanKontak
from app.rate_limit import batasi_kontak
from app.schemas import PesanKontakBaca, PesanKontakCreate, PesanKontakResponse

router = APIRouter(prefix="/pesan-kontak", tags=["Pesan Kontak"])


@router.post("", dependencies=[Depends(batasi_kontak), Depends(wajib_captcha)])
def kirim_pesan(data: PesanKontakCreate, db: Session = Depends(get_db)):
    """Publik. Dipakai formulir di halaman Kontak. CAPTCHA mengikuti pengaturan CAPTCHA_AKTIF seperti pemesanan."""
    if data.situs_web:
        # Kolom jebakan terisi = hampir pasti bot. Pura-pura berhasil supaya bot tidak mencoba cara lain.
        return {"pesan": "Terima kasih, pesan Anda sudah kami terima."}
    db.add(PesanKontak(nama=data.nama, kontak=data.kontak, subjek=data.subjek, pesan=data.pesan))
    db.commit()
    return {"pesan": "Terima kasih, pesan Anda sudah kami terima."}


@router.get("", response_model=list[PesanKontakResponse])
def daftar_pesan(belum_dibaca: bool = False, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    query = db.query(PesanKontak)
    if belum_dibaca:
        query = query.filter(PesanKontak.sudah_dibaca.is_(False))
    return query.order_by(PesanKontak.tanggal.desc(), PesanKontak.id.desc()).all()


@router.get("/ringkasan")
def ringkasan(db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    total = db.query(func.count(PesanKontak.id)).scalar() or 0
    baru = db.query(func.count(PesanKontak.id)).filter(PesanKontak.sudah_dibaca.is_(False)).scalar() or 0
    return {"total": total, "belum_dibaca": baru}


@router.patch("/{pesan_id}", response_model=PesanKontakResponse)
def tandai_dibaca(pesan_id: int, data: PesanKontakBaca, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    pesan = db.query(PesanKontak).filter(PesanKontak.id == pesan_id).first()
    if not pesan:
        raise HTTPException(status_code=404, detail="Pesan tidak ditemukan")
    pesan.sudah_dibaca = data.sudah_dibaca
    db.commit()
    db.refresh(pesan)
    return pesan


@router.delete("/{pesan_id}")
def hapus_pesan(pesan_id: int, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    pesan = db.query(PesanKontak).filter(PesanKontak.id == pesan_id).first()
    if not pesan:
        raise HTTPException(status_code=404, detail="Pesan tidak ditemukan")
    db.delete(pesan)
    db.commit()
    return {"pesan": "Pesan dihapus"}
