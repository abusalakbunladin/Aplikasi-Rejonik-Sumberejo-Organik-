"""Endpoint admin untuk anonimisasi data pembeli (P17). Nomor telepon dikirim melalui body POST, bukan query string."""
import hashlib
import re
import secrets
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.deps import butuh_pemilik, get_current_user, get_db
from app import log_aktivitas, waktu
from app.models import Order, Pelanggan, PermintaanResetKataSandi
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


class PembaruanAkunPelanggan(BaseModel):
    nama: str = Field(..., min_length=1, max_length=60)
    no_telepon: str = Field(..., min_length=10, max_length=25)
    provinsi: str | None = Field(None, max_length=100)
    kota: str | None = Field(None, max_length=100)
    kecamatan: str | None = Field(None, max_length=100)
    kode_pos: str | None = Field(None, max_length=10)
    nama_jalan: str | None = Field(None, max_length=255)
    detail_lainnya: str | None = Field(None, max_length=255)
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validasi_data(self):
        self.nama = self.nama.strip()
        if not self.nama:
            raise ValueError("Nama tidak boleh kosong.")
        kanonis = normalkan_telepon(self.no_telepon)
        if not kanonis:
            raise ValueError("Masukkan nomor HP Indonesia yang valid.")
        self.no_telepon = "0" + kanonis[2:]
        for nama in ("provinsi", "kota", "kecamatan", "kode_pos", "nama_jalan", "detail_lainnya"):
            nilai = getattr(self, nama)
            if isinstance(nilai, str):
                setattr(self, nama, nilai.strip() or None)
        bagian = (self.provinsi, self.kota, self.kecamatan, self.kode_pos, self.nama_jalan, self.detail_lainnya)
        if any(bagian) and not all((self.provinsi, self.kota, self.kecamatan, self.kode_pos, self.nama_jalan)):
            raise ValueError("Alamat harus lengkap atau dikosongkan seluruhnya.")
        if self.kode_pos and not re.fullmatch(r"\d{5}", self.kode_pos):
            raise ValueError("Kode pos harus 5 digit angka.")
        return self


class StatusAkunPelanggan(BaseModel):
    aktif: bool
    model_config = ConfigDict(extra="forbid")


class HapusAkunPelanggan(BaseModel):
    alasan: Literal["permintaan_subjek", "retensi_berakhir", "koreksi_data", "pengamanan_insiden", "lainnya"]
    nomor_order_terkonfirmasi: list[int] = Field(default_factory=list, max_length=500)
    pesan_kontak_terkonfirmasi: list[int] = Field(default_factory=list, max_length=500)
    model_config = ConfigDict(extra="forbid")


def _data_akun(pelanggan: Pelanggan, jumlah_pesanan: int = 0) -> dict:
    return {
        "id": pelanggan.id,
        "nama": pelanggan.nama,
        "no_telepon": pelanggan.no_telepon,
        "aktif": pelanggan.aktif,
        "jumlah_pesanan": jumlah_pesanan,
        "provinsi": pelanggan.provinsi,
        "kota": pelanggan.kota,
        "kecamatan": pelanggan.kecamatan,
        "kode_pos": pelanggan.kode_pos,
        "nama_jalan": pelanggan.nama_jalan,
        "detail_lainnya": pelanggan.detail_lainnya,
    }


@router.get("/permintaan-reset-password")
def daftar_permintaan_reset_password(
    status: Literal["semua", "menunggu", "disetujui", "ditolak", "selesai", "kedaluwarsa"] = "menunggu",
    db: Session = Depends(get_db),
    admin: str = Depends(get_current_user),
):
    """Daftar permintaan reset sandi. Dapat dibaca admin atau pemilik; tidak pernah memuat hash kode reset."""
    query = db.query(PermintaanResetKataSandi, Pelanggan).join(
        Pelanggan, Pelanggan.id == PermintaanResetKataSandi.pelanggan_id,
    )
    if status != "semua":
        query = query.filter(PermintaanResetKataSandi.status == status)
    baris = query.order_by(PermintaanResetKataSandi.diminta_pada.desc(), PermintaanResetKataSandi.id.desc()).limit(100).all()
    return {
        "items": [
            {
                "id": permintaan.id,
                "status": permintaan.status,
                "diminta_pada": waktu.iso_wib(permintaan.diminta_pada),
                "ditinjau_pada": waktu.iso_wib(permintaan.ditinjau_pada) if permintaan.ditinjau_pada else None,
                "ditinjau_oleh": permintaan.ditinjau_oleh,
                "kode_kedaluwarsa": waktu.iso_wib(permintaan.kode_kedaluwarsa) if permintaan.kode_kedaluwarsa else None,
                "pelanggan": {"id": pelanggan.id, "nama": pelanggan.nama, "no_telepon": pelanggan.no_telepon, "aktif": pelanggan.aktif},
            }
            for permintaan, pelanggan in baris
        ]
    }


@router.post("/permintaan-reset-password/{permintaan_id}/terbitkan-kode")
def terbitkan_kode_reset_password(
    permintaan_id: int,
    db: Session = Depends(get_db),
    admin: str = Depends(get_current_user),
):
    """Setujui setelah admin memverifikasi pembeli secara manual dan terbitkan kode satu kali 30 menit."""
    permintaan = db.query(PermintaanResetKataSandi).filter(
        PermintaanResetKataSandi.id == permintaan_id,
    ).with_for_update().first()
    if permintaan is None:
        raise HTTPException(status_code=404, detail="Permintaan reset tidak ditemukan")
    if permintaan.status not in ("menunggu", "disetujui"):
        raise HTTPException(status_code=409, detail="Permintaan ini sudah selesai atau ditolak")

    pelanggan = db.query(Pelanggan).filter(Pelanggan.id == permintaan.pelanggan_id).with_for_update().first()
    if pelanggan is None or not pelanggan.aktif:
        raise HTTPException(status_code=409, detail="Akun pembeli tidak tersedia atau sedang nonaktif")

    sekarang = waktu.sekarang_utc()
    kode = secrets.token_urlsafe(24)
    kedaluwarsa = sekarang + timedelta(minutes=30)
    permintaan.status = "disetujui"
    permintaan.ditinjau_pada = sekarang
    permintaan.ditinjau_oleh = admin
    permintaan.kode_hash = hashlib.sha256(kode.encode("utf-8")).hexdigest()
    permintaan.kode_kedaluwarsa = kedaluwarsa
    log_aktivitas.catat(
        db, admin, log_aktivitas.AKSI_RESET_PASSWORD_PELANGGAN, f"permintaan-reset:{permintaan.id}",
        f"Kode reset sandi diterbitkan untuk akun pembeli #{pelanggan.id}; berlaku 30 menit.", saat=sekarang,
    )
    db.commit()
    return {
        "id": permintaan.id,
        "kode_reset": kode,
        "kode_kedaluwarsa": waktu.iso_wib(kedaluwarsa),
        "pelanggan": {"id": pelanggan.id, "nama": pelanggan.nama, "no_telepon": pelanggan.no_telepon},
    }


@router.post("/permintaan-reset-password/{permintaan_id}/tolak")
def tolak_permintaan_reset_password(
    permintaan_id: int,
    db: Session = Depends(get_db),
    admin: str = Depends(get_current_user),
):
    permintaan = db.query(PermintaanResetKataSandi).filter(
        PermintaanResetKataSandi.id == permintaan_id,
    ).with_for_update().first()
    if permintaan is None:
        raise HTTPException(status_code=404, detail="Permintaan reset tidak ditemukan")
    if permintaan.status not in ("menunggu", "disetujui"):
        raise HTTPException(status_code=409, detail="Permintaan ini sudah selesai atau ditolak")

    sekarang = waktu.sekarang_utc()
    pelanggan_id = permintaan.pelanggan_id
    permintaan.status = "ditolak"
    permintaan.ditinjau_pada = sekarang
    permintaan.ditinjau_oleh = admin
    permintaan.kode_hash = None
    permintaan.kode_kedaluwarsa = None
    log_aktivitas.catat(
        db, admin, log_aktivitas.AKSI_RESET_PASSWORD_PELANGGAN, f"permintaan-reset:{permintaan.id}",
        f"Permintaan reset sandi akun pembeli #{pelanggan_id} ditolak.", saat=sekarang,
    )
    db.commit()
    return {"pesan": "Permintaan reset kata sandi ditolak."}


@router.get("/pelanggan")
def daftar_akun_pelanggan(
    q: str = "",
    halaman: int = 1,
    batas: int = 50,
    status: Literal["semua", "aktif", "nonaktif"] = "semua",
    db: Session = Depends(get_db),
    pemilik: str = Depends(butuh_pemilik),
):
    """Daftar akun pembeli untuk pencarian dan pengaturan, hanya pemilik."""
    halaman = max(1, halaman)
    batas = min(100, max(1, batas))
    istilah = q.strip()[:100]
    query = db.query(Pelanggan)
    if istilah:
        cocok = f"%{istilah}%"
        filter_cari = [Pelanggan.nama.ilike(cocok), Pelanggan.no_telepon.ilike(cocok)]
        if istilah.isdecimal():
            filter_cari.append(Pelanggan.id == int(istilah))
        query = query.filter(or_(*filter_cari))
    if status == "aktif":
        query = query.filter(Pelanggan.aktif.is_(True))
    elif status == "nonaktif":
        query = query.filter(Pelanggan.aktif.is_(False))
    total = query.count()
    akun = query.order_by(Pelanggan.id.desc()).offset((halaman - 1) * batas).limit(batas).all()
    ids = [item.id for item in akun]
    jumlah = dict(
        db.query(Order.customer_id, func.count(Order.id))
        .filter(Order.customer_id.in_(ids))
        .group_by(Order.customer_id)
        .all()
    ) if ids else {}
    jumlah_status = dict(
        db.query(Pelanggan.aktif, func.count(Pelanggan.id))
        .group_by(Pelanggan.aktif)
        .all()
    )
    return {
        "items": [_data_akun(item, jumlah.get(item.id, 0)) for item in akun],
        "total": total,
        "halaman": halaman,
        "batas": batas,
        "ringkasan": {
            "aktif": int(jumlah_status.get(True, 0)),
            "nonaktif": int(jumlah_status.get(False, 0)),
        },
    }


@router.put("/pelanggan/{pelanggan_id}")
def perbarui_akun_pelanggan(
    pelanggan_id: int,
    data: PembaruanAkunPelanggan,
    db: Session = Depends(get_db),
    pemilik: str = Depends(butuh_pemilik),
):
    pelanggan = db.query(Pelanggan).filter(Pelanggan.id == pelanggan_id).with_for_update().first()
    if pelanggan is None:
        raise HTTPException(status_code=404, detail="Akun pembeli tidak ditemukan.")
    berubah = []
    for field in ("nama", "no_telepon", "provinsi", "kota", "kecamatan", "kode_pos", "nama_jalan", "detail_lainnya"):
        nilai = getattr(data, field)
        if getattr(pelanggan, field) != nilai:
            setattr(pelanggan, field, nilai)
            berubah.append(field)
    if berubah:
        log_aktivitas.catat(
            db, pemilik, log_aktivitas.AKSI_ATUR_AKUN_PELANGGAN,
            f"pelanggan:{pelanggan.id}",
            f"Profil akun pelanggan #{pelanggan.id} diperbarui ({', '.join(berubah)}).",
        )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Nomor WhatsApp sudah digunakan akun lain.") from None
    db.refresh(pelanggan)
    jumlah = db.query(func.count(Order.id)).filter(Order.customer_id == pelanggan.id).scalar() or 0
    return _data_akun(pelanggan, jumlah)


@router.patch("/pelanggan/{pelanggan_id}/status")
def ubah_status_akun_pelanggan(
    pelanggan_id: int,
    data: StatusAkunPelanggan,
    db: Session = Depends(get_db),
    pemilik: str = Depends(butuh_pemilik),
):
    pelanggan = db.query(Pelanggan).filter(Pelanggan.id == pelanggan_id).with_for_update().first()
    if pelanggan is None:
        raise HTTPException(status_code=404, detail="Akun pembeli tidak ditemukan.")
    if pelanggan.aktif != data.aktif:
        pelanggan.aktif = data.aktif
        status = "diaktifkan" if data.aktif else "dinonaktifkan"
        log_aktivitas.catat(
            db, pemilik, log_aktivitas.AKSI_ATUR_AKUN_PELANGGAN,
            f"pelanggan:{pelanggan.id}", f"Akun pelanggan #{pelanggan.id} {status}.",
        )
    db.commit()
    return {"id": pelanggan.id, "aktif": pelanggan.aktif}


@router.post("/pelanggan/{pelanggan_id}/pratinjau-hapus")
def pratinjau_hapus_akun_pelanggan(
    pelanggan_id: int,
    db: Session = Depends(get_db),
    pemilik: str = Depends(butuh_pemilik),
):
    pelanggan = db.query(Pelanggan).filter(Pelanggan.id == pelanggan_id).first()
    if pelanggan is None:
        raise HTTPException(status_code=404, detail="Akun pembeli tidak ditemukan.")
    hasil = buat_pratinjau(db, telepon=pelanggan.no_telepon, customer_id=pelanggan.id)
    if hasil.jumlah_pesanan > 500:
        raise HTTPException(status_code=422, detail="Lebih dari 500 pesanan cocok. Hapus data dengan nomor pesanan satu per satu.")
    return {
        "akun": _data_akun(pelanggan),
        "jumlah_pesanan": hasil.jumlah_pesanan,
        "jumlah_pesan_kontak": hasil.jumlah_pesan_kontak,
        "nomor_order_terdampak": hasil.nomor_order,
        "pesan_kontak_terdampak": hasil.pesan_kontak,
    }


@router.delete("/pelanggan/{pelanggan_id}")
def hapus_akun_pelanggan(
    pelanggan_id: int,
    data: HapusAkunPelanggan,
    db: Session = Depends(get_db),
    pemilik: str = Depends(butuh_pemilik),
):
    pelanggan = db.query(Pelanggan).filter(Pelanggan.id == pelanggan_id).with_for_update().first()
    if pelanggan is None:
        raise HTTPException(status_code=404, detail="Akun pembeli tidak ditemukan.")
    try:
        hasil = anonimisasi(
            db,
            oleh=pemilik,
            alasan=data.alasan,
            telepon=pelanggan.no_telepon,
            customer_id=pelanggan.id,
            target_order_ids=data.nomor_order_terkonfirmasi,
            target_pesan_ids=data.pesan_kontak_terkonfirmasi,
            commit=False,
        )
        # Lepaskan referensi akun, tetapi simpan nomor/tanggal/nilai/item pesanan untuk rekonsiliasi.
        db.query(Order).filter(Order.customer_id == pelanggan.id).update(
            {Order.customer_id: None}, synchronize_session=False,
        )
        id_akun = pelanggan.id
        db.delete(pelanggan)
        log_aktivitas.catat(
            db, pemilik, log_aktivitas.AKSI_ATUR_AKUN_PELANGGAN,
            f"pelanggan:{id_akun}",
            f"Akun pelanggan #{id_akun} dihapus; {hasil['jumlah_pesanan']} pesanan dan {hasil['jumlah_pesan_kontak']} pesan kontak dianonimkan.",
        )
        db.commit()
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(e)) from e
    except LookupError as e:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(e)) from e
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Akun tidak dapat dihapus karena masih dipakai data lain.") from None
    return {**hasil, "akun_dihapus": True}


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
