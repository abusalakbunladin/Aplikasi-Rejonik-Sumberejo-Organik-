"""Laporan stok untuk tab Stok di halaman Laporan (P10): batas tersimpan, stok tertahan, laju jual, perkiraan habis, dan
beras curah yang siap dikemas. Modul ini hanya MEMBACA (satu-satunya penulisan, batas per varian, ada di
routers/produk_varian.py).

Definisi (satu definisi untuk semua tampilan; ditulis juga di docs/PANDUAN.md, 7.12):
- stok (siap jual)  = `produk_varian.stok`. Stok dipotong sejak pesanan DIBUAT (routers/order.py), jadi angka ini sudah
                      dikurangi pesanan yang belum dibayar. Kembali otomatis bila pesanan ditolak, dibatalkan, atau kedaluwarsa.
- tertahan          = jumlah pcs pada pesanan bertahap `menunggu_alamat` dan `menunggu_pembayaran`. Tahap ditentukan oleh
                      `status_order.tahap_order` (satu sumber kebenaran; tidak diulang di sini).
- fisik di gudang   = stok + tertahan. Hanya PERKIRAAN: pesanan yang sudah dibayar tetapi belum diantar sudah dihitung terjual.
- batas             = `produk_varian.batas_stok` bila diisi, kalau tidak batas bawaan (tabel pengaturan, kunci `batas_stok_bawaan`,
                      awalnya 5). Parameter `?batas=` (klien lama) menimpa keduanya untuk SEMUA varian, seperti dulu.
- status            = habis (stok <= 0) | rendah (stok <= batas) | aman.
- terjual 30 hari   = Σ jumlah item buku pada rentang 30 hari kalender WIB berakhir HARI INI (hari ini dan 29 hari sebelumnya),
                      pembatalan negatif ikut mengurangi (sama dengan "pcs terjual bersih" di tab Penjualan). Dasarnya buku
                      penjualan, bukan tabel orders. Hari ini belum selesai, tetapi tetap dibagi 30: perkiraan sedikit lebih santai.
- transaksi 30 hari = jumlah pesanan terjual (baris jenis `penjualan`) yang memuat varian itu dalam rentang yang sama.
- perkiraan habis   = stok / (terjual 30 hari / 30) hari, dibulatkan ke bawah (sengaja ke bawah: lebih baik memperingatkan
                      terlalu cepat). Tidak ada penjualan bersih (<= 0) -> tidak ada perkiraan ("tidak_ada_penjualan");
                      kurang dari 3 transaksi -> "data_kurang"; selain itu "ada".
- curah siap kemas  = sisa hasil giling produk (total hasil giling - total terkemas, sama dengan `sisa_kg` di /api/hasil-giling)
                      dibagi berat varian, dibulatkan ke bawah dengan toleransi yang sama dengan pengemasan (1e-6 kg), sehingga
                      N pcs yang tertulis memang bisa dikemas dan N+1 ditolak. Curah milik PRODUK, dipakai bersama semua
                      variannya: angka antar varian produk yang sama tidak boleh dijumlahkan.
- saran batas       = penjualan bersih 7 hari terakhir varian itu (pcs): batas yang menyisakan sekitar satu minggu penjualan.
                      Hanya SARAN: tidak pernah ditulis otomatis; admin menekan "Pakai saran".

Urutan hasil (paling mendesak lebih dulu): varian habis dulu; lalu yang punya perkiraan habis, terkecil lebih dulu; lalu
yang tanpa perkiraan; di dalamnya stok terkecil, lalu nama produk, berat, id.
"""
import logging
import math
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import and_, case, func, not_
from sqlalchemy.orm import Session

from app import waktu
from app.buku_penjualan import JENIS_PENJUALAN
from app.models import Order, OrderItem, PenerimaanBahanBaku, Pengaturan, Penggilingan, Pengemasan, Penjualan, PenjualanItem, Produk, ProdukVarian
from app.schemas import MAKS_STOK
from app.status_order import DIBATALKAN, DITOLAK, KEDALUWARSA, MENUNGGU_ALAMAT, MENUNGGU_PEMBAYARAN, tahap_order

logger = logging.getLogger(__name__)

KUNCI_BATAS_BAWAAN = "batas_stok_bawaan"
BATAS_BAWAAN_AWAL = 5  # dipakai bila baris pengaturan hilang atau isinya tidak sah
HARI_LAJU = 30  # jendela laju jual untuk perkiraan habis
HARI_SARAN = 7  # jendela penjualan untuk saran batas
MIN_TRANSAKSI_PERKIRAAN = 3  # di bawah ini perkiraan habis berstatus "data_kurang"
TOLERANSI_KG = 1e-6  # sama dengan routers/produksi.TOLERANSI (batas pengemasan)

STATUS_HABIS = "habis"
STATUS_RENDAH = "rendah"
STATUS_AMAN = "aman"

PERKIRAAN_ADA = "ada"
PERKIRAAN_DATA_KURANG = "data_kurang"
PERKIRAAN_TIDAK_ADA_PENJUALAN = "tidak_ada_penjualan"


# ---------------------------------------------------------------- hitungan kecil (murni, tanpa database)
def status_stok(stok: int, batas: int) -> str:
    """habis bila stok <= 0, rendah bila stok <= batas, selain itu aman."""
    if stok <= 0:
        return STATUS_HABIS
    return STATUS_RENDAH if stok <= batas else STATUS_AMAN


def kemasan_dari_curah(sisa_kg: float, berat_kg: float) -> int:
    """Berapa kemasan seberat `berat_kg` yang bisa dibuat dari `sisa_kg` curah (dibulatkan ke bawah, toleransi 1e-6 kg seperti
    pengemasan). 0 bila sisa <= 0 atau berat tidak sah."""
    if sisa_kg <= 0 or berat_kg <= 0:
        return 0
    return max(0, math.floor((sisa_kg + TOLERANSI_KG) / berat_kg))


def perkiraan_habis(stok: int, terjual_30: int, transaksi_30: int) -> tuple[int | None, str, float | None]:
    """(hari ke bawah, status, hari persis untuk pengurutan). Hari = stok / (terjual_30 / 30), dihitung dengan bilangan bulat."""
    if terjual_30 <= 0:
        return None, PERKIRAAN_TIDAK_ADA_PENJUALAN, None
    if transaksi_30 < MIN_TRANSAKSI_PERKIRAAN:
        return None, PERKIRAAN_DATA_KURANG, None
    if stok <= 0:
        return 0, PERKIRAAN_ADA, 0.0
    return (stok * HARI_LAJU) // terjual_30, PERKIRAAN_ADA, stok * HARI_LAJU / terjual_30


def saran_batas(terjual_7: int) -> int | None:
    """Penjualan bersih 7 hari terakhir sebagai saran batas; None bila tidak ada penjualan (tidak ada dasar untuk menyarankan)."""
    return min(terjual_7, MAKS_STOK) if terjual_7 > 0 else None


# ---------------------------------------------------------------- pengaturan
def batas_bawaan(db: Session) -> int:
    """Batas bawaan global dari tabel pengaturan. Hilang atau tidak sah (bukan bilangan bulat 0..1.000.000): 5, dan dicatat di log."""
    baris = db.get(Pengaturan, KUNCI_BATAS_BAWAAN)
    if baris is None or baris.nilai is None:
        return BATAS_BAWAAN_AWAL
    try:
        nilai = int(baris.nilai.strip())
    except ValueError:
        nilai = -1
    if not 0 <= nilai <= MAKS_STOK:
        logger.warning("Pengaturan %s berisi %r (tidak sah); memakai %s.", KUNCI_BATAS_BAWAAN, baris.nilai, BATAS_BAWAAN_AWAL)
        return BATAS_BAWAAN_AWAL
    return nilai


def batas_efektif(batas_varian: int | None, bawaan: int, permintaan: int | None = None) -> tuple[int, str]:
    """(batas, sumber). Parameter permintaan (klien lama, `?batas=`) menang, lalu batas varian, lalu bawaan."""
    if permintaan is not None:
        return permintaan, "permintaan"
    if batas_varian is not None:
        return batas_varian, "varian"
    return bawaan, "bawaan"


# ---------------------------------------------------------------- kueri
def stok_tertahan(db: Session) -> dict[int, int]:
    """pcs per varian pada pesanan yang masih menahan stok (tahap menunggu_alamat dan menunggu_pembayaran).

    Penyaringan SQL hanya mempersempit baris (pesanan selesai/batal/terbayar tidak perlu dibaca); keputusan akhirnya tetap
    `tahap_order`, jadi aturan tahap hanya ada satu tempat.
    """
    baris = (
        db.query(OrderItem.produk_varian_id, Order.status_konfirmasi, Order.status_pembayaran, func.sum(OrderItem.jumlah))
        .join(Order, Order.id == OrderItem.order_id)
        .filter(
            Order.status_konfirmasi.notin_((DITOLAK, DIBATALKAN, KEDALUWARSA)),
            not_(and_(Order.status_konfirmasi == "dikonfirmasi", Order.status_pembayaran.in_(("dikonfirmasi", "ditolak")))),
        )
        .group_by(OrderItem.produk_varian_id, Order.status_konfirmasi, Order.status_pembayaran)
        .all()
    )
    hasil: dict[int, int] = {}
    for varian_id, konfirmasi, pembayaran, jumlah in baris:
        if tahap_order(konfirmasi, pembayaran) in (MENUNGGU_ALAMAT, MENUNGGU_PEMBAYARAN):
            hasil[varian_id] = hasil.get(varian_id, 0) + int(jumlah or 0)
    return hasil


@dataclass(frozen=True)
class PenjualanTerakhir:
    pcs_30: int
    transaksi_30: int
    pcs_7: int


def penjualan_terakhir(db: Session, hari_ini: date) -> dict[int, PenjualanTerakhir]:
    """Penjualan bersih per varian dari BUKU: 30 hari kalender WIB berakhir `hari_ini` (inklusif), dan 7 hari terakhirnya.

    Memakai kolom `penjualan.tanggal_wib` apa adanya (`>= dari AND < hari_ini + 1`), seperti laporan_buku, supaya indeks
    ix_penjualan_tanggal_wib terpakai. Satu kueri untuk ketiga angka.
    """
    dari_30 = hari_ini - timedelta(days=HARI_LAJU - 1)
    dari_7 = hari_ini - timedelta(days=HARI_SARAN - 1)
    baris = (
        db.query(
            PenjualanItem.produk_varian_id,
            func.coalesce(func.sum(PenjualanItem.jumlah), 0),
            func.coalesce(func.sum(case((Penjualan.tanggal_wib >= dari_7, PenjualanItem.jumlah), else_=0)), 0),
            # DISTINCT: pesanan yang memuat varian sama pada dua baris item tetap dihitung satu transaksi.
            func.count(func.distinct(case((Penjualan.jenis == JENIS_PENJUALAN, Penjualan.id)))),
        )
        .join(Penjualan, Penjualan.id == PenjualanItem.penjualan_id)
        .filter(Penjualan.tanggal_wib >= dari_30, Penjualan.tanggal_wib < hari_ini + timedelta(days=1))
        .group_by(PenjualanItem.produk_varian_id)
        .all()
    )
    return {vid: PenjualanTerakhir(pcs_30=int(p30), transaksi_30=int(tr), pcs_7=int(p7)) for vid, p30, p7, tr in baris}


def sisa_curah_per_produk(db: Session) -> dict[int, float]:
    """Sisa hasil giling yang belum dikemas per produk (kg, tidak negatif). Sama dengan `sisa_kg` di GET /api/hasil-giling
    dan dengan `produksi.get_sisa_hasil_giling` (pembulatan 6 desimal); produk tanpa catatan penggilingan tidak muncul (= 0)."""
    giling = dict(
        db.query(PenerimaanBahanBaku.produk_id, func.sum(Penggilingan.berat_hasil_kg))
        .join(Penggilingan, Penggilingan.penerimaan_id == PenerimaanBahanBaku.id)
        .group_by(PenerimaanBahanBaku.produk_id)
        .all()
    )
    if not giling:
        return {}
    kemas = dict(
        db.query(ProdukVarian.produk_id, func.sum(Pengemasan.jumlah_pcs * ProdukVarian.berat))
        .join(Pengemasan, Pengemasan.produk_varian_id == ProdukVarian.id)
        .filter(ProdukVarian.produk_id.in_(giling.keys()))
        .group_by(ProdukVarian.produk_id)
        .all()
    )
    return {pid: max(round(float(total or 0.0) - float(kemas.get(pid) or 0.0), 6), 0.0) for pid, total in giling.items()}


# ---------------------------------------------------------------- laporan
def _kunci_urgensi(baris: dict, hari_persis: float | None) -> tuple:
    """Paling mendesak lebih dulu: habis, lalu perkiraan habis terkecil (yang berperkiraan sebelum yang tidak), lalu stok terkecil."""
    return (
        0 if baris["status"] == STATUS_HABIS else 1,
        0 if hari_persis is not None else 1,
        hari_persis if hari_persis is not None else 0.0,
        baris["stok"],
        baris["nama"].casefold(),
        baris["berat"],
        baris["id"],
    )


def laporan_stok(db: Session, *, batas: int | None = None, semua: bool = False, hari_ini: date | None = None) -> list[dict]:
    """Isi `GET /api/laporan/stok-rendah`. Tanpa `semua` hanya varian yang habis atau rendah (bentuk lama); `semua=True` juga
    varian yang aman. `batas` (opsional) menimpa batas per varian dan bawaan untuk semua varian."""
    hari_ini = hari_ini or waktu.tanggal_wib(waktu.sekarang_utc())
    bawaan = batas_bawaan(db)
    tertahan = stok_tertahan(db)
    terakhir = penjualan_terakhir(db, hari_ini)
    curah = sisa_curah_per_produk(db)
    varian = db.query(ProdukVarian, Produk.nama).join(Produk, Produk.id == ProdukVarian.produk_id).all()

    hasil = []
    for v, nama in varian:
        stok = int(v.stok or 0)
        batas_pakai, sumber = batas_efektif(v.batas_stok, bawaan, batas)
        status = status_stok(stok, batas_pakai)
        if status == STATUS_AMAN and not semua:
            continue
        jual = terakhir.get(v.id, PenjualanTerakhir(0, 0, 0))
        hari, status_perkiraan, hari_persis = perkiraan_habis(stok, jual.pcs_30, jual.transaksi_30)
        sisa_curah = curah.get(v.produk_id, 0.0)
        baris = dict(
            id=v.id,
            nama=nama,
            berat=v.berat,
            stok=stok,
            status=status,
            produk_id=v.produk_id,
            batas=batas_pakai,
            batas_sumber=sumber,
            batas_stok=v.batas_stok,
            tertahan=tertahan.get(v.id, 0),
            fisik_gudang=stok + tertahan.get(v.id, 0),
            terjual_30_hari=jual.pcs_30,
            transaksi_30_hari=jual.transaksi_30,
            perkiraan_habis_hari=hari,
            perkiraan_habis_status=status_perkiraan,
            curah_sisa_kg=sisa_curah,
            curah_siap_kemas_pcs=kemasan_dari_curah(sisa_curah, v.berat),
            terjual_7_hari=jual.pcs_7,
            saran_batas=saran_batas(jual.pcs_7),
        )
        hasil.append((_kunci_urgensi(baris, hari_persis), baris))
    hasil.sort(key=lambda x: x[0])
    return [baris for _, baris in hasil]
