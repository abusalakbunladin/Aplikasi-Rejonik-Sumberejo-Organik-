"""Endpoint admin untuk anonimisasi data pembeli (P17). Nomor telepon dikirim melalui body POST, bukan query string."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from app.deps import butuh_pemilik, get_db
from app.penghapusan_data import anonimisasi, buat_pratinjau, normalkan_telepon

router = APIRouter(prefix="/privasi", tags=["Privasi"])

ALASAN_SAH = (
    "permintaan_subjek",
    "retensi_berakhir",
    "koreksi_data",
    "pengamanan_insiden",
    "lainnya",
)


class KriteriaHapus(BaseModel):
    nomor_order: int | None = Field(None, ge=1)
    telepon: str | None = Field(None, min_length=8, max_length=25)

    @model_validator(mode="after")
    def satu_kriteria(self):
        if (self.nomor_order is None) == (self.telepon is None):
            raise ValueError("Isi tepat satu: nomor pesanan atau nomor telepon.")
        if self.telepon is not None and normalkan_telepon(self.telepon) is None:
            raise ValueError("Nomor telepon Indonesia tidak valid.")
        return self


class HapusDataPembeli(KriteriaHapus):
    alasan: Literal["permintaan_subjek", "retensi_berakhir", "koreksi_data", "pengamanan_insiden", "lainnya"]
    nomor_order_terkonfirmasi: list[int] = Field(default_factory=list, max_length=500)
    pesan_kontak_terkonfirmasi: list[int] = Field(default_factory=list, max_length=500)
    model_config = ConfigDict(extra="forbid")


@router.post("/hapus-data-pembeli/pratinjau")
def pratinjau_hapus_data_pembeli(
    data: KriteriaHapus,
    db: Session = Depends(get_db),
    pemilik: str = Depends(butuh_pemilik),
):
    hasil = buat_pratinjau(db, nomor_order=data.nomor_order, telepon=data.telepon)
    if data.nomor_order is not None and not hasil.nomor_order:
        raise HTTPException(status_code=404, detail="Nomor pesanan tidak ditemukan.")
    if hasil.jumlah_pesanan > 500:
        raise HTTPException(status_code=422, detail="Lebih dari 500 pesanan cocok. Gunakan pencarian nomor pesanan satu per satu.")
    return {
        "jumlah_pesanan": hasil.jumlah_pesanan,
        "jumlah_pesan_kontak": hasil.jumlah_pesan_kontak,
        "nomor_order_terdampak": hasil.nomor_order,
        "pesan_kontak_terdampak": hasil.pesan_kontak,
    }


@router.post("/hapus-data-pembeli")
def hapus_data_pembeli(
    data: HapusDataPembeli,
    db: Session = Depends(get_db),
    pemilik: str = Depends(butuh_pemilik),
):
    try:
        hasil = anonimisasi(
            db,
            oleh=pemilik,
            alasan=data.alasan,
            nomor_order=data.nomor_order,
            telepon=data.telepon,
            target_order_ids=data.nomor_order_terkonfirmasi,
            target_pesan_ids=data.pesan_kontak_terkonfirmasi,
        )
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(e)) from e
    except LookupError as e:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(e)) from e
    return hasil
