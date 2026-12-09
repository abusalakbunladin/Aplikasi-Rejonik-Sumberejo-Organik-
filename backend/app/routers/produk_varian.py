import logging
import math

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import riwayat, log_aktivitas, mutasi_stok
from app.deps import get_db, get_current_user
from app.models import Produk, ProdukVarian, Order, OrderItem, Pengemasan, PenyesuaianStok, PenerimaanBahanBaku
from app import stok_laporan
from app.schemas import BatasStokResponse, BatasStokUpdate, ProdukVarianCreate, ProdukVarianResponse, ProdukVarianHapusMassal
from app.status_order import DIKONFIRMASI, MENUNGGU_ALAMAT, MENUNGGU_PEMBAYARAN, tahap_order

router = APIRouter(prefix="/produk-varian", tags=["Katalog - Varian Produk"])

logger = logging.getLogger(__name__)


@router.get("/analisis-hapus")
def analisis_hapus_varian(
    ids: list[int] = Query(..., min_length=1, max_length=500),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Pratinjau relasi yang akan terdampak sebelum admin menghapus varian."""
    ids_unik = sorted(set(ids))
    variants = db.query(ProdukVarian).filter(ProdukVarian.id.in_(ids_unik)).order_by(ProdukVarian.id).all()
    if len(variants) != len(ids_unik):
        raise HTTPException(status_code=404, detail="Sebagian varian tidak ditemukan atau sudah dihapus")
    produk = {p.id: p.nama for p in db.query(Produk).filter(Produk.id.in_({v.produk_id for v in variants})).all()}
    kemas = db.query(Pengemasan.produk_varian_id, func.count(Pengemasan.id), func.coalesce(func.sum(Pengemasan.jumlah_pcs), 0))\
        .filter(Pengemasan.produk_varian_id.in_(ids_unik)).group_by(Pengemasan.produk_varian_id).all()
    order_rows = db.query(
        OrderItem.produk_varian_id, Order.status_konfirmasi, func.count(OrderItem.id), func.coalesce(func.sum(OrderItem.jumlah), 0)
    ).join(Order, Order.id == OrderItem.order_id).filter(OrderItem.produk_varian_id.in_(ids_unik))\
        .group_by(OrderItem.produk_varian_id, Order.status_konfirmasi).all()
    adjust = db.query(PenyesuaianStok.produk_varian_id, func.count(PenyesuaianStok.id), func.coalesce(func.sum(PenyesuaianStok.jumlah), 0))\
        .filter(PenyesuaianStok.produk_varian_id.in_(ids_unik)).group_by(PenyesuaianStok.produk_varian_id).all()
    kemas_map = {r[0]: {"jumlah_data": int(r[1]), "jumlah_pcs": int(r[2] or 0)} for r in kemas}
    order_map = {}
    for varian_id, status, jumlah_item, jumlah_pcs in order_rows:
        info = order_map.setdefault(varian_id, {"jumlah_item": 0, "jumlah_pcs": 0, "per_status": {}})
        info["jumlah_item"] += int(jumlah_item)
        info["jumlah_pcs"] += int(jumlah_pcs or 0)
        info["per_status"][status] = {"jumlah_item": int(jumlah_item), "jumlah_pcs": int(jumlah_pcs or 0)}
    adjust_map = {r[0]: {"jumlah_data": int(r[1]), "jumlah_pcs": int(r[2] or 0)} for r in adjust}
    result = []
    for v in variants:
        result.append({
            "id": v.id, "produk_id": v.produk_id, "nama_produk": produk.get(v.produk_id, "Produk"),
            "berat": v.berat, "stok": int(v.stok or 0),
            "pengemasan": kemas_map.get(v.id, {"jumlah_data": 0, "jumlah_pcs": 0}),
            "pesanan": order_map.get(v.id, {"jumlah_item": 0, "jumlah_pcs": 0, "per_status": {}}),
            "penyesuaian_stok": adjust_map.get(v.id, {"jumlah_data": 0, "jumlah_pcs": 0}),
        })
    return {"varian": result}


@router.post("/hapus-massal")
def hapus_varian_massal(
    data: ProdukVarianHapusMassal,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Hapus beberapa varian beserta relasi yang secara eksplisit dipilih admin. Satu transaksi, tidak parsial.

    Baris dari pesanan yang pembayarannya sudah terverifikasi (penjualan) TIDAK pernah ikut terhapus: apa pun opsinya
    jawabannya 409 dengan petunjuk memakai Batalkan penjualan lebih dulu. Opsi `termasuk_dikonfirmasi` kini hanya untuk
    pesanan yang alamatnya sudah dikonfirmasi tetapi belum dibayar, karena itu belum menjadi penjualan.
    """
    ids = sorted(set(data.ids))
    awal = db.query(ProdukVarian.id).filter(ProdukVarian.id.in_(ids)).all()
    if len(awal) != len(ids):
        raise HTTPException(status_code=404, detail="Sebagian varian tidak ditemukan atau sudah dihapus")

    # Urutan kunci mengikuti penghapusan pesanan biasa: pesanan lebih dahulu, baru varian (keduanya terurut).
    order_ids = [r[0] for r in db.query(OrderItem.order_id).filter(OrderItem.produk_varian_id.in_(ids)).distinct().all()]
    db.rollback()  # buang snapshot awal MySQL agar pembacaan setelah penguncian segar
    orders = db.query(Order).filter(Order.id.in_(order_ids)).order_by(Order.id).with_for_update().all() if order_ids else []
    order_map = {o.id: o for o in orders}
    variants = db.query(ProdukVarian).filter(ProdukVarian.id.in_(ids)).order_by(ProdukVarian.id).with_for_update().all()
    variant_map = {v.id: v for v in variants}
    if len(variants) != len(ids):
        raise HTTPException(status_code=404, detail="Sebagian varian tidak ditemukan atau sudah dihapus")

    order_items = db.query(OrderItem).filter(OrderItem.produk_varian_id.in_(ids)).order_by(OrderItem.order_id, OrderItem.id).all()
    # Pesanan baru bisa saja selesai dibuat sesaat sebelum kunci varian didapat. Jangan mengubah baris tanpa
    # mengunci induk pesanannya; minta admin mengulangi pratinjau bila terjadi balapan seperti itu.
    if any(item.order_id not in order_map for item in order_items):
        raise HTTPException(status_code=409, detail="Ada pesanan yang baru berubah saat penghapusan dimulai. Muat ulang data lalu coba lagi.")
    packaging = db.query(Pengemasan).filter(Pengemasan.produk_varian_id.in_(ids)).order_by(Pengemasan.id).all()
    adjustments = db.query(PenyesuaianStok).filter(PenyesuaianStok.produk_varian_id.in_(ids)).order_by(PenyesuaianStok.id).all()

    # Perlindungan penjualan: diperiksa lebih dulu dan tidak bisa dilewati dengan opsi apa pun. Status dibaca setelah
    # pesanannya terkunci, jadi tidak balapan dengan verifikasi pembayaran yang sedang berjalan.
    terverifikasi = sorted({
        item.order_id for item in order_items
        if tahap_order(order_map[item.order_id].status_konfirmasi, order_map[item.order_id].status_pembayaran) == DIKONFIRMASI
    })
    if terverifikasi:
        contoh = ", ".join(f"#{n}" for n in terverifikasi[:10]) + (f" dan {len(terverifikasi) - 10} lainnya" if len(terverifikasi) > 10 else "")
        raise HTTPException(
            status_code=409,
            detail=(
                f"Varian ini dipakai {len(terverifikasi)} pesanan yang pembayarannya sudah diverifikasi ({contoh}). "
                "Penjualan terverifikasi tidak boleh dihapus. Batalkan penjualannya lebih dulu di halaman Pesanan "
                "(tombol Batalkan penjualan), lalu ulangi penghapusan varian."
            ),
        )

    if order_items and not data.hapus_pesanan:
        status_count = {}
        for item in order_items:
            status = order_map[item.order_id].status_konfirmasi
            status_count[status] = status_count.get(status, 0) + 1
        rincian = ", ".join(f"{status}: {jumlah} item" for status, jumlah in sorted(status_count.items()))
        raise HTTPException(status_code=409, detail=f"Masih ada {len(order_items)} baris pesanan ({rincian}). Centang opsi hapus baris pesanan terkait untuk melanjutkan.")
    if packaging and not data.hapus_pengemasan:
        raise HTTPException(status_code=409, detail=f"Masih ada {len(packaging)} catatan pengemasan. Centang opsi hapus catatan pengemasan terkait untuk melanjutkan.")
    if adjustments and not data.hapus_penyesuaian_stok:
        raise HTTPException(status_code=409, detail=f"Masih ada {len(adjustments)} catatan penyesuaian stok. Centang opsi hapus catatan penyesuaian terkait untuk melanjutkan.")

    confirmed_items = [i for i in order_items if order_map[i.order_id].status_konfirmasi == "dikonfirmasi"]
    if confirmed_items and not data.termasuk_dikonfirmasi:
        raise HTTPException(
            status_code=409,
            detail=f"Ada {len(confirmed_items)} baris dari pesanan yang alamatnya sudah DIKONFIRMASI tetapi belum dibayar. Pesanan itu belum menjadi penjualan; centang 'Termasuk pesanan yang alamatnya sudah dikonfirmasi' bila memang boleh ikut dihapus.",
        )

    # Hitung pengembalian stok dari semua pesanan yang masih menahan stok: menunggu alamat maupun alamat disetujui
    # tetapi belum dibayar. Pesanan dengan pembayaran terverifikasi sudah ditolak di atas; status batal/kedaluwarsa
    # sebelumnya telah mengembalikan stok dan tidak boleh dikembalikan dua kali.
    kembali_pending = {vid: 0 for vid in ids}
    for item in order_items:
        order = order_map[item.order_id]
        tahap = tahap_order(order.status_konfirmasi, order.status_pembayaran)
        if tahap in (MENUNGGU_ALAMAT, MENUNGGU_PEMBAYARAN):
            kembali_pending[item.produk_varian_id] += item.jumlah
    total_kemas = {vid: 0 for vid in ids}
    for row in packaging:
        total_kemas[row.produk_varian_id] += row.jumlah_pcs
    ringkasan_stok = []
    for vid in ids:
        v = variant_map[vid]
        stok_setelah_order = int(v.stok or 0) + kembali_pending[vid]
        jumlah_kemas = total_kemas[vid]
        selisih = max(jumlah_kemas - stok_setelah_order, 0)
        if selisih and not data.paksa_selisih_stok:
            pending_items = sum(1 for i in order_items if i.produk_varian_id == vid and order_map[i.order_id].status_konfirmasi == "menunggu")
            raise HTTPException(
                status_code=409,
                detail=(
                    f"{v.produk.nama} {v.berat:g} kg: pengemasan terkait menambah {jumlah_kemas} pcs, "
                    f"stok tersedia {v.stok or 0} pcs dan {kembali_pending[vid]} pcs akan kembali dari {pending_items} item pesanan Menunggu. "
                    f"Setelah pesanan itu dihitung, masih ada selisih {selisih} pcs. Pilih 'Izinkan selisih stok' setelah memeriksa penyebabnya."
                ),
            )
        ringkasan_stok.append({
            "produk_varian_id": vid, "stok_awal": int(v.stok or 0),
            "stok_dikembalikan_dari_pesanan_menunggu": kembali_pending[vid],
            "jumlah_pcs_pengemasan_dihapus": jumlah_kemas,
            "stok_ditarik": min(stok_setelah_order, jumlah_kemas),
            "selisih_tidak_tersedia": selisih,
            "stok_sisa_yang_ikut_dihapus": max(stok_setelah_order - jumlah_kemas, 0),
        })

    # Terapkan perubahan pesanan item-per-item agar pesanan multi-produk tetap menyimpan baris yang tidak dipilih.
    item_dihapus = 0
    order_dihapus = 0
    for item in order_items:
        order = order_map[item.order_id]
        varian = variant_map[item.produk_varian_id]
        tahap = tahap_order(order.status_konfirmasi, order.status_pembayaran)
        if tahap in (MENUNGGU_ALAMAT, MENUNGGU_PEMBAYARAN):
            mutasi_stok.ubah_stok(
                db, item.produk_varian_id, int(item.jumlah), "pesanan_dihapus",
                rujukan_jenis="pesanan", rujukan_id=order.id, oleh=current_user,
            )
        order.total = max(0, int(order.total or 0) - item.harga_saat_itu * item.jumlah)
        db.delete(item)
        item_dihapus += 1
    # Selesaikan penghapusan seluruh baris terlebih dahulu, lalu periksa pesanan yang menjadi kosong.
    db.flush()
    for order in orders:
        if db.query(OrderItem.id).filter(OrderItem.order_id == order.id).first() is None:
            # Pesanan yang kosong ikut dihapus: jejak tahap terakhirnya ditulis di transaksi yang sama (satu commit di bawah).
            riwayat.catat_status(
                db, order.id, tahap_order(order.status_konfirmasi, order.status_pembayaran), riwayat.TAHAP_DIHAPUS, current_user
            )
            db.delete(order)
            order_dihapus += 1

    kemas_dihapus = len(packaging)
    for row in packaging:
        db.delete(row)
    penyesuaian_dihapus = len(adjustments)
    for row in adjustments:
        db.delete(row)

    # Penarikan stok pengemasan ditulis per catatan agar rujukan_id menunjuk baris asal yang dapat diperiksa.
    for data_stok in ringkasan_stok:
        varian_id = data_stok["produk_varian_id"]
        sisa_ditarik = int(data_stok["stok_ditarik"])
        for row in (r for r in packaging if r.produk_varian_id == varian_id):
            ditarik = min(sisa_ditarik, int(row.jumlah_pcs))
            if ditarik:
                mutasi_stok.ubah_stok(
                    db, varian_id, -ditarik, "pengemasan_dihapus",
                    rujukan_jenis="pengemasan", rujukan_id=row.id, oleh=current_user,
                )
                sisa_ditarik -= ditarik
        # Setelah pesanan yang ikut dihapus dikembalikan dan stok hasil kemasan ditarik, saldo sisanya
        # keluar dari katalog sebagai mutasi varian_dihapus. Mutasi terakhir selalu membuat saldo sesudah = 0.
        saldo_tersisa = int(variant_map[varian_id].stok or 0)
        mutasi_stok.ubah_stok(
            db, varian_id, -saldo_tersisa, "varian_dihapus",
            rujukan_jenis="varian", rujukan_id=varian_id, oleh=current_user,
        )
        data_stok["stok_sisa_yang_ikut_dihapus"] = saldo_tersisa

    produk_ids = sorted({v.produk_id for v in variants})
    for v in variants:
        db.delete(v)
    db.flush()

    produk_dihapus = 0
    if data.hapus_produk_kosong:
        for produk_id in produk_ids:
            masih_varian = db.query(ProdukVarian.id).filter(ProdukVarian.produk_id == produk_id).first()
            penerimaan_ada = db.query(PenerimaanBahanBaku.id).filter(PenerimaanBahanBaku.produk_id == produk_id).first()
            if not masih_varian and not penerimaan_ada:
                produk = db.query(Produk).filter(Produk.id == produk_id).first()
                if produk:
                    db.delete(produk)
                    produk_dihapus += 1

    db.commit()
    total_selisih = sum(x["selisih_tidak_tersedia"] for x in ringkasan_stok)
    logger.warning(
        "Admin %s hapus varian massal ids=%s kemasan=%s item_order=%s penyesuaian=%s selisih=%s",
        current_user, ids, kemas_dihapus, item_dihapus, penyesuaian_dihapus, total_selisih,
    )
    return {
        "pesan": f"{len(variants)} varian berhasil dihapus",
        "varian_terhapus": len(variants), "pengemasan_terhapus": kemas_dihapus,
        "baris_pesanan_terhapus": item_dihapus, "pesanan_kosong_terhapus": order_dihapus,
        "penyesuaian_stok_terhapus": penyesuaian_dihapus, "produk_kosong_terhapus": produk_dihapus,
        "total_selisih_tidak_tersedia": total_selisih, "per_varian": ringkasan_stok,
    }

def _cek_varian_kembar(db: Session, produk_id: int, berat: float, kecuali_id: int | None = None):
    for lain in db.query(ProdukVarian).filter(ProdukVarian.produk_id == produk_id).all():
        if lain.id != kecuali_id and math.isclose(lain.berat, berat, rel_tol=1e-6):
            raise HTTPException(status_code=400, detail=f"Produk ini sudah punya varian {berat} kg")
        
@router.get("", response_model=list[ProdukVarianResponse])
def list_varian(produk_id: int | None = None, db: Session = Depends(get_db)):
    query = db.query(ProdukVarian)
    if produk_id is not None:
        query = query.filter(ProdukVarian.produk_id == produk_id)
    return query.order_by(ProdukVarian.produk_id, ProdukVarian.berat, ProdukVarian.id).all()

@router.post("", response_model=ProdukVarianResponse)
def create_varian(data: ProdukVarianCreate, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    produk = db.query(Produk).filter(Produk.id == data.produk_id).first()
    if not produk:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")
    _cek_varian_kembar(db, data.produk_id, data.berat)
    varian = ProdukVarian(produk_id=data.produk_id, berat=data.berat, harga=data.harga)
    db.add(varian)
    db.flush()  # id varian dibutuhkan untuk riwayat harga dan saldo awal; commit tetap satu.
    mutasi_stok.ubah_stok(
        db, varian.id, int(data.stok), "saldo_awal",
        rujukan_jenis="varian", rujukan_id=varian.id, oleh=current_user,
    )
    riwayat.catat_harga(db, varian.id, None, varian.harga, current_user)
    db.commit()
    db.refresh(varian)
    return varian

@router.put("/{varian_id}", response_model=ProdukVarianResponse)
def update_varian(varian_id: int, data: ProdukVarianCreate, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    varian = db.query(ProdukVarian).filter(ProdukVarian.id == varian_id).with_for_update().first()
    if not varian:
        raise HTTPException(status_code=404, detail="Varian tidak ditemukan")
    
    produk_berubah = data.produk_id != varian.produk_id
    berat_berubah = not math.isclose(data.berat, varian.berat, rel_tol=1e-6)

    if produk_berubah and not db.query(Produk).filter(Produk.id == data.produk_id).first():
        raise HTTPException(status_code=404, detail=f"Produk id {data.produk_id} tidak ditemukan")

    if produk_berubah or berat_berubah:
        dipakai = (
            db.query(OrderItem).filter(OrderItem.produk_varian_id == varian_id).count()
            + db.query(Pengemasan).filter(Pengemasan.produk_varian_id == varian_id).count()
        )
        if dipakai > 0:
            raise HTTPException(
                status_code=400,
                detail="Berat/produk varian tidak bisa diubah karena sudah dipakai di order atau pengemasan. "
                       "Buat varian baru dengan berat yang diinginkan.",
            )
        _cek_varian_kembar(db, data.produk_id, data.berat, kecuali_id=varian_id)
    harga_lama = varian.harga  # dibaca sebelum setattr (baris varian sudah terkunci di atas)
    for field, value in data.model_dump(exclude={"stok"}).items():
        setattr(varian, field, value)
    # Riwayat harga (P2) ditulis untuk perubahan yang benar-benar terjadi; fungsi ini no-op bila nilainya sama.
    riwayat.catat_harga(db, varian.id, harga_lama, varian.harga, current_user)
    # Log aktivitas (P16) hanya untuk perubahan harga; teksnya dibuat dari data baku, bukan input bebas.
    if data.harga != harga_lama:
        nama = db.query(Produk.nama).filter(Produk.id == varian.produk_id).scalar() or f"produk #{varian.produk_id}"
        log_aktivitas.catat(
            db, current_user, log_aktivitas.AKSI_UBAH_HARGA, f"varian:{varian.id}",
            f"Harga {nama} {varian.berat:g} kg diubah dari {log_aktivitas.rupiah(harga_lama)} menjadi {log_aktivitas.rupiah(data.harga)}.",
        )
    db.commit()
    db.refresh(varian)
    return varian

@router.patch("/{varian_id}/batas-stok", response_model=BatasStokResponse)
def ubah_batas_stok(
    varian_id: int,
    data: BatasStokUpdate,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Admin: atur batas "stok menipis" (pcs) khusus satu varian. `batas_stok: null` mengembalikan varian ke batas bawaan.

    Hanya kolom `batas_stok` yang ditulis (SQLAlchemy hanya mengirim kolom yang berubah), jadi tidak bersaing dengan pesanan
    atau pengemasan yang sedang mengubah `stok` varian yang sama; baris tidak perlu dikunci. Batas tidak pernah diubah otomatis:
    saran dari penjualan 7 hari terakhir (`saran_batas`) hanya terisi bila admin menekan "Pakai saran".

    Belum ada tabel log aktivitas di sistem ini, jadi perubahan dicatat di log aplikasi (seperti aksi admin lainnya).
    """
    varian = db.query(ProdukVarian).filter(ProdukVarian.id == varian_id).first()
    if not varian:
        raise HTTPException(status_code=404, detail="Varian tidak ditemukan")
    sebelum = varian.batas_stok
    varian.batas_stok = data.batas_stok
    db.commit()
    db.refresh(varian)

    batas, sumber = stok_laporan.batas_efektif(varian.batas_stok, stok_laporan.batas_bawaan(db))
    stok = int(varian.stok or 0)
    logger.info("Admin %s mengubah batas stok varian #%s dari %s menjadi %s", current_user, varian_id, sebelum, data.batas_stok)
    return BatasStokResponse(
        id=varian.id, produk_id=varian.produk_id, batas_stok=varian.batas_stok, batas=batas, batas_sumber=sumber,
        stok=stok, status=stok_laporan.status_stok(stok, batas),
    )

@router.delete("/{varian_id}")
def delete_varian(varian_id: int, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    # Kunci varian SEBELUM memeriksa relasi. Pembuatan pesanan, pengemasan, dan penyesuaian juga mengunci baris ini,
    # jadi penghapusan tidak bisa lolos dari relasi yang sedang dibuat oleh transaksi lain.
    varian = (
        db.query(ProdukVarian)
        .filter(ProdukVarian.id == varian_id)
        .populate_existing()
        .with_for_update()
        .first()
    )
    if not varian:
        raise HTTPException(status_code=404, detail="Varian tidak ditemukan")

    jumlah_order = db.query(OrderItem).filter(OrderItem.produk_varian_id == varian_id).count()
    if jumlah_order > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Varian ini sudah dipakai di {jumlah_order} item order, tidak bisa dihapus",
        )

    jumlah_kemasan = db.query(Pengemasan).filter(Pengemasan.produk_varian_id == varian_id).count()
    if jumlah_kemasan > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Varian ini sudah dipakai di {jumlah_kemasan} data pengemasan, tidak bisa dihapus",
        )

    jumlah_penyesuaian = db.query(PenyesuaianStok).filter(PenyesuaianStok.produk_varian_id == varian_id).count()
    if jumlah_penyesuaian > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Varian ini sudah dipakai di {jumlah_penyesuaian} penyesuaian stok, tidak bisa dihapus",
        )

    # Saldo yang masih tersisa dikeluarkan dari katalog sebagai mutasi terakhir; jejak tetap ada setelah baris
    # ProdukVarian dihapus karena mutasi_stok sengaja tidak memiliki foreign key.
    saldo_tersisa = int(varian.stok or 0)
    mutasi_stok.ubah_stok(
        db, varian_id, -saldo_tersisa, "varian_dihapus",
        rujukan_jenis="varian", rujukan_id=varian_id, oleh=current_user,
    )
    db.delete(varian)
    db.commit()
    return {"pesan": "Varian berhasil dihapus", "stok_ditarik": saldo_tersisa}