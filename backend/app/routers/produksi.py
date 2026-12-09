import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from app.deps import get_db, get_current_user
from app import mutasi_stok
from app.models import (
    Pemasok,
    Produk,
    ProdukVarian,
    PenerimaanBahanBaku,
    Penggilingan,
    Pengemasan,
    Order,
    OrderItem,
    PenyesuaianStok,
)
from app.schemas import (
    PenerimaanCreate,
    PenerimaanMutuUpdate,
    PenerimaanResponse,
    PenggilinganCreate,
    PenggilinganResponse,
    PengemasanCreate,
    PengemasanResponse,
    HasilGilingResponse,
    PengemasanHapusMassal,
)

logger = logging.getLogger(__name__)

TOLERANSI = 1e-6
RENDEMEN_MIN = 0.45
RENDEMEN_MAX = 0.80
# Selisih pembulatan float pada pembagian (mis. 1.12 / 1.4 = 0.8000000000000002): batas 45% dan 80% bersifat inklusif.
TOLERANSI_RENDEMEN = 1e-9


def fmt_kg(nilai: float) -> str:
    """Angka kg untuk pesan galat tanpa ekor float: 1099.9999999999 -> '1100', 12345.67 -> '12345.67'."""
    return f"{round(nilai, 6):.6f}".rstrip("0").rstrip(".") or "0"

def get_sisa_hasil_giling(db: Session, produk_id: int) -> float:
    total_hasil = (
        db.query(func.sum(Penggilingan.berat_hasil_kg))
        .join(PenerimaanBahanBaku, Penggilingan.penerimaan_id == PenerimaanBahanBaku.id)
        .filter(PenerimaanBahanBaku.produk_id == produk_id)
        .scalar()
    ) or 0.0
    total_kemas = (
        db.query(func.sum(Pengemasan.jumlah_pcs * ProdukVarian.berat))
        .join(ProdukVarian, Pengemasan.produk_varian_id == ProdukVarian.id)
        .filter(ProdukVarian.produk_id == produk_id)
        .scalar()
    ) or 0.0
    return round(total_hasil - total_kemas, 6)


penerimaan_router = APIRouter(prefix="/penerimaan", tags=["Produksi - Penerimaan bahan baku"])

@penerimaan_router.get("", response_model=list[PenerimaanResponse])
def list_penerimaan(db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    return (
    db.query(PenerimaanBahanBaku)
    .options(selectinload(PenerimaanBahanBaku.penggilingan))
    .order_by(PenerimaanBahanBaku.tanggal.desc(), PenerimaanBahanBaku.id.desc())
    .all()
)

@penerimaan_router.post("", response_model=PenerimaanResponse)
def create_penerimaan(
    data: PenerimaanCreate,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    if not db.query(Pemasok).filter(Pemasok.id == data.pemasok_id).first():
        raise HTTPException(status_code=404, detail=f"Pemasok id {data.pemasok_id} tidak ditemukan")
    if not db.query(Produk).filter(Produk.id == data.produk_id).first():
        raise HTTPException(status_code=404, detail=f"Produk id {data.produk_id} tidak ditemukan")

    penerimaan = PenerimaanBahanBaku(**data.model_dump())
    db.add(penerimaan)
    db.commit()
    db.refresh(penerimaan)
    return penerimaan


@penerimaan_router.patch("/{penerimaan_id}/mutu", response_model=PenerimaanResponse)
def update_mutu(
    penerimaan_id: int,
    data: PenerimaanMutuUpdate,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    penerimaan = db.query(PenerimaanBahanBaku).filter(PenerimaanBahanBaku.id == penerimaan_id).with_for_update().first()
    if not penerimaan:
        raise HTTPException(status_code=404, detail="Penerimaan tidak ditemukan")
    if penerimaan.penggilingan:
        raise HTTPException(
            status_code=400,
            detail="Status mutu tidak bisa diubah karena bahan baku ini sudah mulai digiling",
        )

    penerimaan.status_mutu = data.status_mutu
    if data.catatan is not None:
        penerimaan.catatan = data.catatan
    db.commit()
    db.refresh(penerimaan)
    return penerimaan


@penerimaan_router.delete("/{penerimaan_id}")
def delete_penerimaan(
    penerimaan_id: int,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Admin: hapus satu catatan penerimaan bahan baku beserta catatan penggilingannya. Ditolak bila hasil gilingnya
    sudah (sebagian) dikemas, sebab beras yang sudah masuk kemasan tidak boleh kehilangan asal-usulnya: hapus dulu
    data pengemasannya. Stok kemasan tidak berubah di sini (stok hanya berubah lewat pengemasan, order, dan penyesuaian)."""
    # Semua kunci diambil sebelum pembacaan biasa pertama (snapshot MySQL baru terbentuk di sana), urutannya penerimaan
    # lalu produk, sama dengan jalur penggilingan. Pengemasan yang sedang berjalan menunggu di kunci produk.
    penerimaan = db.query(PenerimaanBahanBaku).filter(PenerimaanBahanBaku.id == penerimaan_id).with_for_update().first()
    if not penerimaan:
        raise HTTPException(status_code=404, detail="Penerimaan tidak ditemukan")
    db.query(Produk).filter(Produk.id == penerimaan.produk_id).with_for_update().first()

    hasil_kg = sum(g.berat_hasil_kg for g in penerimaan.penggilingan)
    jumlah_giling = len(penerimaan.penggilingan)
    if hasil_kg > 0:
        sisa = get_sisa_hasil_giling(db, penerimaan.produk_id)
        if hasil_kg > sisa + TOLERANSI:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Penerimaan ini sudah digiling menjadi {fmt_kg(hasil_kg)} kg beras, tetapi hasil giling produk ini "
                    f"yang belum dikemas tinggal {fmt_kg(sisa)} kg: sebagian sudah dikemas. Hapus data pengemasan "
                    f"produk ini dulu."
                ),
            )

    berat_kg = penerimaan.berat_kg
    db.delete(penerimaan)
    db.commit()
    logger.info(
        "Admin %s menghapus penerimaan #%s (%s kg, %s catatan penggilingan ikut terhapus)",
        current_user, penerimaan_id, fmt_kg(berat_kg), jumlah_giling,
    )
    return {
        "pesan": f"Penerimaan #{penerimaan_id} berhasil dihapus",
        "penggilingan_ikut_terhapus": jumlah_giling,
    }


penggilingan_router = APIRouter(prefix="/penggilingan", tags=["Produksi - Penggilingan"])


@penggilingan_router.get("", response_model=list[PenggilinganResponse])
def list_penggilingan(db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    return db.query(Penggilingan).order_by(Penggilingan.tanggal.desc(), Penggilingan.id.desc()).all()


@penggilingan_router.post("", response_model=PenggilinganResponse)
def create_penggilingan(
    data: PenggilinganCreate,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    penerimaan = db.query(PenerimaanBahanBaku).filter(PenerimaanBahanBaku.id == data.penerimaan_id).with_for_update().first()
    if not penerimaan:
        raise HTTPException(status_code=404, detail=f"Penerimaan id {data.penerimaan_id} tidak ditemukan")

    if penerimaan.status_mutu != "lolos":
        raise HTTPException(
            status_code=400,
            detail=f"Bahan baku belum lolos pemeriksaan mutu (status sekarang: {penerimaan.status_mutu})",
        )

    if data.berat_hasil_kg > data.berat_masuk_kg + TOLERANSI:
        raise HTTPException(
            status_code=400,
            detail="Berat hasil giling tidak mungkin lebih besar dari berat bahan baku yang masuk",
        )

    if data.berat_masuk_kg > penerimaan.berat_sisa_kg + TOLERANSI:
        raise HTTPException(
            status_code=400,
            detail=f"Bahan baku yang tersisa tinggal {fmt_kg(penerimaan.berat_sisa_kg)} kg",
        )

    rendemen = data.berat_hasil_kg / data.berat_masuk_kg if data.berat_masuk_kg else 0
    if rendemen > RENDEMEN_MAX + TOLERANSI_RENDEMEN:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Rendemen {rendemen:.0%} kelihatannya kurang wajar (maksimal sekitar "
                f"{RENDEMEN_MAX:.0%}) — gabah pasti kehilangan sekam & dedak saat digiling. "
                f"Cek lagi berat masuk/hasilnya, siapa tahu salah ketik."
            ),
        )
    if rendemen < RENDEMEN_MIN - TOLERANSI_RENDEMEN:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Rendemen cuma {rendemen:.0%}, kelihatannya terlalu rendah (biasanya "
                f"minimal sekitar {RENDEMEN_MIN:.0%}). Cek lagi berat masuk/hasilnya, "
                f"siapa tahu salah ketik."
            ),
        )

    giling = Penggilingan(**data.model_dump())
    db.add(giling)
    db.commit()
    db.refresh(giling)
    return giling


@penggilingan_router.delete("/{penggilingan_id}")
def delete_penggilingan(
    penggilingan_id: int,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Admin: hapus satu catatan penggilingan. Bahan baku yang digiling kembali menjadi belum digiling di
    penerimaannya, dan hasil giling produk berkurang. Ditolak bila hasil itu sudah (sebagian) dikemas: hapus dulu
    data pengemasannya."""
    # Id penerimaan dibaca dulu di luar kunci, lalu rollback membuang snapshot transaksi (MySQL REPEATABLE READ) supaya
    # hitungan sisa di bawah membaca data terbaru. Urutan kunci: penerimaan, produk, baru baris penggilingan.
    penerimaan_id = db.query(Penggilingan.penerimaan_id).filter(Penggilingan.id == penggilingan_id).scalar()
    db.rollback()
    if penerimaan_id is None:
        raise HTTPException(status_code=404, detail="Catatan penggilingan tidak ditemukan")

    penerimaan = db.query(PenerimaanBahanBaku).filter(PenerimaanBahanBaku.id == penerimaan_id).with_for_update().first()
    if not penerimaan:
        raise HTTPException(status_code=404, detail="Catatan penggilingan tidak ditemukan")
    db.query(Produk).filter(Produk.id == penerimaan.produk_id).with_for_update().first()
    giling = db.query(Penggilingan).filter(Penggilingan.id == penggilingan_id).with_for_update().first()
    if not giling:
        raise HTTPException(status_code=404, detail="Catatan penggilingan tidak ditemukan")

    sisa = get_sisa_hasil_giling(db, penerimaan.produk_id)
    if giling.berat_hasil_kg > sisa + TOLERANSI:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Penggilingan ini menghasilkan {fmt_kg(giling.berat_hasil_kg)} kg beras, tetapi hasil giling produk ini "
                f"yang belum dikemas tinggal {fmt_kg(sisa)} kg: sebagian sudah dikemas. Hapus data pengemasan "
                f"produk ini dulu."
            ),
        )

    masuk_kg, hasil_kg = giling.berat_masuk_kg, giling.berat_hasil_kg
    db.delete(giling)
    db.commit()
    logger.info(
        "Admin %s menghapus penggilingan #%s (penerimaan #%s, masuk %s kg, hasil %s kg)",
        current_user, penggilingan_id, penerimaan_id, fmt_kg(masuk_kg), fmt_kg(hasil_kg),
    )
    return {
        "pesan": f"Catatan penggilingan #{penggilingan_id} berhasil dihapus",
        "penerimaan_id": penerimaan_id,
    }


hasil_giling_router = APIRouter(prefix="/hasil-giling", tags=["Produksi - Hasil giling"])


@hasil_giling_router.get("", response_model=list[HasilGilingResponse])
def list_hasil_giling(db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    hasil_per_produk = dict(
        db.query(PenerimaanBahanBaku.produk_id, func.sum(Penggilingan.berat_hasil_kg))
        .join(Penggilingan, Penggilingan.penerimaan_id == PenerimaanBahanBaku.id)
        .group_by(PenerimaanBahanBaku.produk_id)
        .all()
    )
    if not hasil_per_produk:
        return []

    kemas_per_produk = dict(
        db.query(ProdukVarian.produk_id, func.sum(Pengemasan.jumlah_pcs * ProdukVarian.berat))
        .join(Pengemasan, Pengemasan.produk_varian_id == ProdukVarian.id)
        .filter(ProdukVarian.produk_id.in_(hasil_per_produk.keys()))
        .group_by(ProdukVarian.produk_id)
        .all()
    )

    nama_produk = dict(
        db.query(Produk.id, Produk.nama).filter(Produk.id.in_(hasil_per_produk.keys())).all()
    )

    return [
        HasilGilingResponse(
            produk_id=pid,
            nama_produk=nama_produk[pid],
            total_digiling_kg=total,
            sudah_dikemas_kg=kemas_per_produk.get(pid, 0.0),
            sisa_kg=total - kemas_per_produk.get(pid, 0.0),
        )
        for pid, total in sorted(hasil_per_produk.items())
    ]


pengemasan_router = APIRouter(prefix="/pengemasan", tags=["Produksi - Pengemasan"])


@pengemasan_router.get("", response_model=list[PengemasanResponse])
def list_pengemasan(db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    return db.query(Pengemasan).options(selectinload(Pengemasan.varian)).order_by(Pengemasan.tanggal.desc(), Pengemasan.id.desc()).all()


@pengemasan_router.post("", response_model=PengemasanResponse)
def create_pengemasan(
    data: PengemasanCreate,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    varian = db.query(ProdukVarian).filter(ProdukVarian.id == data.produk_varian_id).with_for_update().first()
    if not varian:
        raise HTTPException(status_code=404, detail="Varian produk tidak ditemukan")

    db.query(Produk).filter(Produk.id == varian.produk_id).with_for_update().first()

    berat_dibutuhkan = data.jumlah_pcs * varian.berat
    sisa = get_sisa_hasil_giling(db, varian.produk_id)
    if berat_dibutuhkan > sisa + TOLERANSI:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Butuh {fmt_kg(berat_dibutuhkan)} kg, tapi hasil giling produk ini yang belum "
                f"dikemas cuma {fmt_kg(sisa)} kg"
            ),
        )

    kemasan = Pengemasan(produk_varian_id=data.produk_varian_id, jumlah_pcs=data.jumlah_pcs)
    db.add(kemasan)
    db.flush()  # id pengemasan menjadi rujukan mutasi stok
    mutasi_stok.ubah_stok(
        db, varian.id, int(data.jumlah_pcs), "pengemasan",
        rujukan_jenis="pengemasan", rujukan_id=kemasan.id, oleh=current_user,
    )
    db.commit()
    db.refresh(kemasan)
    return kemasan


def _analisis_pengemasan_terpilih(db: Session, ids: list[int]):
    rows = db.query(Pengemasan).filter(Pengemasan.id.in_(ids)).order_by(Pengemasan.id).all()
    if len(rows) != len(set(ids)):
        raise HTTPException(status_code=404, detail="Sebagian catatan pengemasan tidak ditemukan atau sudah dihapus")
    per_varian = {}
    for row in rows:
        item = per_varian.setdefault(row.produk_varian_id, {"jumlah_data": 0, "jumlah_pcs": 0, "ids": []})
        item["jumlah_data"] += 1
        item["jumlah_pcs"] += row.jumlah_pcs
        item["ids"].append(row.id)
    return rows, per_varian


def _hapus_pengemasan_massal(db: Session, ids: list[int], paksa_selisih_stok: bool, current_user: str):
    ids = sorted(set(ids))
    # Baca relasi awal, lalu buang snapshot MySQL sebelum mengunci varian agar hitungan yang dipakai terbaru.
    awal = db.query(Pengemasan.id, Pengemasan.produk_varian_id).filter(Pengemasan.id.in_(ids)).all()
    db.rollback()
    if len(awal) != len(ids):
        raise HTTPException(status_code=404, detail="Sebagian catatan pengemasan tidak ditemukan atau sudah dihapus")
    varian_ids = sorted({r.produk_varian_id for r in awal})
    varian_map = {
        v.id: v for v in db.query(ProdukVarian).filter(ProdukVarian.id.in_(varian_ids))
        .order_by(ProdukVarian.id).with_for_update().all()
    }
    rows, per_varian = _analisis_pengemasan_terpilih(db, ids)
    if len(varian_map) != len(varian_ids):
        raise HTTPException(status_code=404, detail="Varian untuk sebagian catatan pengemasan tidak ditemukan")

    # Pcs di pesanan MENUNGGU sudah ditahan dari stok tersedia. Jika stok tidak cukup, admin harus menyelesaikan
    # pesanan itu dahulu; mode selisih tidak boleh mengambil stok yang sedang ditahan.
    pending = dict(
        db.query(OrderItem.produk_varian_id, func.coalesce(func.sum(OrderItem.jumlah), 0))
        .join(Order, Order.id == OrderItem.order_id)
        .filter(OrderItem.produk_varian_id.in_(varian_ids), Order.status_konfirmasi == "menunggu")
        .group_by(OrderItem.produk_varian_id).all()
    )
    hasil = []
    for varian_id, info in per_varian.items():
        varian = varian_map[varian_id]
        stok = int(varian.stok or 0)
        jumlah = int(info["jumlah_pcs"])
        ditahan = int(pending.get(varian_id, 0))
        kurang = max(jumlah - stok, 0)
        if kurang and ditahan:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Varian #{varian_id}: catatan terpilih menambah {jumlah} pcs, stok tersedia {stok} pcs, "
                    f"selisih {kurang} pcs. Ada {ditahan} pcs yang masih ditahan pesanan berstatus Menunggu. "
                    "Selesaikan/tolak/hapus pesanan tersebut lebih dahulu; mode selisih tidak akan mengambil stok pesanan."
                ),
            )
        if kurang and not paksa_selisih_stok:
            penyesuaian = int(db.query(func.coalesce(func.sum(PenyesuaianStok.jumlah), 0))
                              .filter(PenyesuaianStok.produk_varian_id == varian_id).scalar() or 0)
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Stok varian #{varian_id} hanya {stok} pcs, sedangkan catatan pengemasan terpilih menambah "
                    f"{jumlah} pcs. Ada selisih {kurang} pcs. Pesanan Menunggu yang menahan stok: {ditahan} pcs; "
                    f"total catatan pengurangan stok saat ini: {penyesuaian} pcs. "
                    "Periksa penyebab selisih, atau pilih 'Izinkan selisih stok' untuk menarik stok yang benar-benar tersedia saja."
                ),
            )
        ditarik = min(stok, jumlah)
        sisa_ditarik = ditarik
        for row in (r for r in rows if r.produk_varian_id == varian_id):
            jumlah_baris_ditarik = min(sisa_ditarik, int(row.jumlah_pcs))
            if jumlah_baris_ditarik:
                mutasi_stok.ubah_stok(
                    db, varian_id, -jumlah_baris_ditarik, "pengemasan_dihapus",
                    rujukan_jenis="pengemasan", rujukan_id=row.id, oleh=current_user,
                )
                sisa_ditarik -= jumlah_baris_ditarik
        stok_sekarang = int(varian_map[varian_id].stok or 0)
        hasil.append({
            "produk_varian_id": varian_id,
            "jumlah_data": info["jumlah_data"],
            "jumlah_pcs_dihapus": jumlah,
            "stok_ditarik": ditarik,
            "selisih_tidak_tersedia": jumlah - ditarik,
            "stok_sekarang": stok_sekarang,
        })
    for row in rows:
        db.delete(row)
    db.commit()
    total_data = len(rows)
    total_selisih = sum(x["selisih_tidak_tersedia"] for x in hasil)
    logger.warning(
        "Admin %s menghapus %s catatan pengemasan (massal, paksa_selisih=%s, selisih=%s): %s",
        current_user, total_data, paksa_selisih_stok, total_selisih, hasil,
    )
    return {
        "pesan": f"{total_data} catatan pengemasan dihapus",
        "terhapus": total_data,
        "total_selisih_tidak_tersedia": total_selisih,
        "per_varian": hasil,
    }


@pengemasan_router.post("/hapus-massal")
def delete_pengemasan_massal(
    data: PengemasanHapusMassal,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Hapus catatan pengemasan terpilih dalam satu transaksi; stok tidak pernah dibuat negatif."""
    return _hapus_pengemasan_massal(db, data.ids, data.paksa_selisih_stok, current_user)


@pengemasan_router.delete("/{pengemasan_id}")
def delete_pengemasan(
    pengemasan_id: int,
    paksa_selisih_stok: bool = False,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Hapus satu catatan. Jika stok kurang, default ditolak; mode paksa hanya menarik stok yang masih tersedia."""
    return _hapus_pengemasan_massal(db, [pengemasan_id], paksa_selisih_stok, current_user)
