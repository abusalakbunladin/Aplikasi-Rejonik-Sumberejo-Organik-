from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import func

from app.deps import get_db, get_current_user
from app.models import Produk, Kategori, ProdukVarian, PenerimaanBahanBaku, Order, OrderItem, Penjualan, PenjualanItem, Pemasok
from app.buku_penjualan import JENIS_PENJUALAN, JENIS_PEMBATALAN
from app.schemas import ProdukCreate, ProdukResponse
from app.routers.media import pastikan_media_ada

router = APIRouter(prefix="/produk", tags=["Katalog - Produk"])

@router.get("", response_model=list[ProdukResponse])
def list_produk(kategori_id: int | None = None, db: Session = Depends(get_db)):
    query = db.query(Produk).options(selectinload(Produk.varian), selectinload(Produk.gambar))
    if kategori_id is not None:
        query = query.filter(Produk.kategori_id == kategori_id)
    return query.order_by(Produk.id).all()

@router.get("/unggulan", response_model=list[ProdukResponse])
def produk_unggulan(db: Session = Depends(get_db)):
    """Tiga produk terlaris berdasarkan jumlah item pada pesanan yang pembayarannya telah dikonfirmasi."""
    terlaris = (
        db.query(Produk.id, func.sum(OrderItem.jumlah).label("jumlah_pesanan"))
        .join(ProdukVarian, ProdukVarian.produk_id == Produk.id)
        .join(OrderItem, OrderItem.produk_varian_id == ProdukVarian.id)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.status_konfirmasi == "dikonfirmasi", Order.status_pembayaran == "dikonfirmasi")
        .group_by(Produk.id)
        .order_by(func.sum(OrderItem.jumlah).desc(), Produk.id.asc())
        .limit(3)
        .all()
    )
    ids = [row.id for row in terlaris]
    if not ids:
        return []
    data = db.query(Produk).options(selectinload(Produk.varian), selectinload(Produk.gambar)).filter(Produk.id.in_(ids)).all()
    posisi = {produk_id: i for i, produk_id in enumerate(ids)}
    data = sorted(data, key=lambda produk: posisi[produk.id])

    # Hitung kemasan dari pesanan yang alamat dan pembayarannya sudah dikonfirmasi.
    # Pesanan menunggu, ditolak, kedaluwarsa, atau dibatalkan tidak ikut dihitung.
    semua_varian_id = [v.id for produk in data for v in produk.varian]
    jumlah_pesanan_per_varian = {}
    if semua_varian_id:
        statistik = (
            db.query(OrderItem.produk_varian_id, func.coalesce(func.sum(OrderItem.jumlah), 0).label("jumlah_terjual"))
            .join(Order, Order.id == OrderItem.order_id)
            .filter(
                OrderItem.produk_varian_id.in_(semua_varian_id),
                Order.status_konfirmasi == "dikonfirmasi",
                Order.status_pembayaran == "dikonfirmasi",
            )
            .group_by(OrderItem.produk_varian_id)
            .all()
        )
        jumlah_pesanan_per_varian = {int(row.produk_varian_id): max(0, int(row.jumlah_terjual or 0)) for row in statistik}

    hasil = []
    for produk in data:
        if not produk.varian:
            varian_pilihan = None
        else:
            # Relasi varian sudah diurutkan menurut berat lalu ID. Urutan itu menjadi pemecah seri yang stabil.
            varian_pilihan = sorted(
                produk.varian,
                key=lambda v: (-jumlah_pesanan_per_varian.get(v.id, 0), float(v.berat), v.id),
            )[0]
        jumlah_terjual = jumlah_pesanan_per_varian.get(varian_pilihan.id, 0) if varian_pilihan else 0
        berdasarkan_pesanan = jumlah_terjual > 0

        # Bila tidak ada pesanan terverifikasi untuk varian yang tersedia, gunakan kemasan terkecil sebagai pilihan awal.
        if varian_pilihan is not None and not berdasarkan_pesanan:
            varian_pilihan = min(produk.varian, key=lambda v: (float(v.berat), v.id))

        item = {
            "id": produk.id,
            "nama": produk.nama,
            "kategori_id": produk.kategori_id,
            "deskripsi": produk.deskripsi,
            "gambar_id": produk.gambar_id,
            "gambar_url": produk.gambar_url,
            "gambar_alt": produk.gambar_alt,
            "varian": produk.varian,
            "varian_terlaris": ({
                "id": varian_pilihan.id,
                "berat": varian_pilihan.berat,
                "harga": varian_pilihan.harga,
                "jumlah_terjual": jumlah_terjual if berdasarkan_pesanan else 0,
                "berdasarkan_pesanan": berdasarkan_pesanan,
            } if varian_pilihan else None),
        }
        hasil.append(item)
    return hasil


@router.get("/statistik-beranda")
def statistik_beranda(db: Session = Depends(get_db)):
    """Statistik publik beranda dari buku penjualan, seluruh stok varian, dan daftar pemasok."""
    # Pembatalan disimpan sebagai jumlah negatif, sehingga hasilnya adalah penjualan bersih.
    karung_terjual = (
        db.query(func.coalesce(func.sum(PenjualanItem.jumlah), 0))
        .join(Penjualan, Penjualan.id == PenjualanItem.penjualan_id)
        .filter(Penjualan.jenis.in_((JENIS_PENJUALAN, JENIS_PEMBATALAN)))
        .scalar()
    )

    # Stok pada setiap varian menyatakan jumlah kemasan yang masih tersedia.
    stok_beras = db.query(func.coalesce(func.sum(ProdukVarian.stok), 0)).scalar()

    # Setiap pemasok terdaftar dihitung sebagai petani mitra.
    petani_mitra = db.query(func.count(Pemasok.id)).scalar()

    return {
        "karung_terjual": max(0, int(karung_terjual or 0)),
        "stok_beras": max(0, int(stok_beras or 0)),
        "petani_mitra": int(petani_mitra or 0),
    }


@router.get("/{produk_id}", response_model=ProdukResponse)
def get_produk(produk_id: int, db: Session = Depends(get_db)):
    produk = db.query(Produk).filter(Produk.id == produk_id).first()
    if not produk:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")
    return produk

@router.post("", response_model=ProdukResponse)
def create_produk(data: ProdukCreate, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    if data.kategori_id is not None:
        kategori = db.query(Kategori).filter(Kategori.id == data.kategori_id).first()
        if not kategori:
            raise HTTPException(status_code=404, detail=f"Kategori id {data.kategori_id} tidak ditemukan")
    pastikan_media_ada(db, data.gambar_id)
    if db.query(Produk).filter(Produk.nama == data.nama).first():
        raise HTTPException(status_code=400, detail=f"Produk dengan nama '{data.nama}' sudah ada")
    produk = Produk(**data.model_dump())
    db.add(produk)
    db.commit()
    db.refresh(produk)
    return produk

@router.put("/{produk_id}", response_model=ProdukResponse)
def update_produk(produk_id: int, data: ProdukCreate, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    produk = db.query(Produk).filter(Produk.id == produk_id).first()
    if not produk:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")
    if data.kategori_id is not None:
        kategori = db.query(Kategori).filter(Kategori.id == data.kategori_id).first()
        if not kategori:
            raise HTTPException(status_code=404, detail=f"Kategori id {data.kategori_id} tidak ditemukan")
    pastikan_media_ada(db, data.gambar_id)
    if db.query(Produk).filter(Produk.nama == data.nama, Produk.id != produk_id).first():
        raise HTTPException(status_code=400, detail=f"Produk dengan nama '{data.nama}' sudah ada")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(produk, field, value)
    db.commit()
    db.refresh(produk)
    return produk

@router.delete("/{produk_id}")
def delete_produk(produk_id: int, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    produk = db.query(Produk).filter(Produk.id == produk_id).first()
    if not produk:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")

    jumlah_varian = db.query(ProdukVarian).filter(ProdukVarian.produk_id == produk_id).count()
    if jumlah_varian > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Produk masih punya {jumlah_varian} varian, hapus variannya dulu sebelum hapus produk",
        )

    jumlah_penerimaan = db.query(PenerimaanBahanBaku).filter(PenerimaanBahanBaku.produk_id == produk_id).count()
    if jumlah_penerimaan > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Produk masih punya {jumlah_penerimaan} catatan penerimaan bahan baku, tidak bisa dihapus",
        )

    db.delete(produk)
    db.commit()
    return {"pesan": "Produk berhasil dihapus"}
