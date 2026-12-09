"""Menulis buku penjualan (tabel `penjualan` dan `penjualan_item`, lihat models.py).

Fungsi di sini TIDAK melakukan commit: pemanggil menulis buku dalam transaksi yang sama dengan perubahan pesanannya,
sehingga bila penulisan gagal seluruh perubahan ikut batal (tidak ada pembayaran terverifikasi tanpa catatan di buku).
Buku hanya bertambah; koreksi selalu berupa baris `pembatalan` baru bertanda negatif pada tanggal pembatalan, jadi angka
bulan yang sudah lewat tidak pernah berubah.
"""
from datetime import datetime

from sqlalchemy.orm import Session

from app import waktu
from app.models import Order, Penjualan, PenjualanItem

JENIS_PENJUALAN = "penjualan"
JENIS_PEMBATALAN = "pembatalan"

CATATAN_STOK_KEMBALI = "stok dikembalikan"
CATATAN_STOK_TIDAK_KEMBALI = "stok tidak dikembalikan"

# Pilihan alasan pembatalan (kolom `penjualan.alasan_kode`) beserta teks bakunya. Teks baku dipakai sebagai `alasan` bila admin
# memilih kode tanpa menulis keterangan; "lainnya" selalu butuh keterangan (dijaga di schemas.OrderBatalkanPenjualan).
ALASAN_PEMBATALAN = {
    "barang_rusak": "Barang rusak",
    "salah_kirim": "Salah kirim",
    "pembeli_membatalkan": "Pembeli membatalkan",
    "pembayaran_bermasalah": "Pembayaran bermasalah",
    "lainnya": "Lainnya",
}


class BukuPenjualanTidakLengkap(Exception):
    """Pesanan terverifikasi tetapi baris penjualannya tidak ada di buku: tanda data tidak konsisten yang perlu diperiksa
    manusia, bukan sesuatu yang boleh ditambal diam-diam."""


def catat_penjualan(db: Session, order: Order, saat: datetime, oleh: str | None, catatan: str | None = None) -> Penjualan:
    """Salin pesanan yang pembayarannya baru diverifikasi ke buku: satu baris `penjualan` beserta itemnya.

    Nama produk, berat, dan kategori DISALIN dari data produk saat ini (saat verifikasi), harga dari `harga_saat_itu`;
    provinsi, kota, dan tanggal pesan (`dipesan_pada`) dari pesanan. Alamat jalan, nama, dan telepon pembeli TIDAK disalin.
    `saat` adalah UTC naif; `tanggal_wib` dihitung darinya di sini, sekali, lalu tidak berubah lagi.
    """
    baris = Penjualan(
        jenis=JENIS_PENJUALAN,
        nomor_order=order.id,
        waktu=saat,
        tanggal_wib=waktu.tanggal_wib(saat),
        metode=order.metode,
        subtotal=int(order.total or 0),
        ongkir=int(order.ongkir or 0),
        catatan=catatan,
        dibuat_oleh=oleh,
        provinsi=order.provinsi,
        kota=order.kota,
        dipesan_pada=order.tanggal,
        items=[
            PenjualanItem(
                produk_varian_id=item.produk_varian_id,
                nama_produk=item.varian.produk.nama,
                berat_kg=item.varian.berat,
                harga_satuan=item.harga_saat_itu,
                jumlah=item.jumlah,
                kategori=_nama_kategori(item),
            )
            for item in order.items
        ],
    )
    db.add(baris)
    return baris


def _nama_kategori(item) -> str | None:
    """Nama kategori produk dari item pesanan (lewat produk.kategori_id); None bila produk tidak berkategori."""
    kategori = item.varian.produk.kategori
    return kategori.nama if kategori is not None else None


def catat_pembatalan(
    db: Session,
    order: Order,
    saat: datetime,
    oleh: str | None,
    alasan: str,
    stok_dikembalikan: bool,
    alasan_kode: str | None = None,
) -> Penjualan:
    """Catat pembatalan penjualan: baris `pembatalan` dengan subtotal, ongkir, dan jumlah item NEGATIF.

    Item, provinsi, kota, tanggal pesan, dan kategori disalin dari baris `penjualan` di buku (bukan dari pesanan saat ini),
    supaya pembatalan persis meniadakan apa yang dulu dicatat (angka bersih per wilayah dan per kategori tetap cocok).
    Dicatat pada tanggal pembatalan (`saat`), bukan tanggal penjualan aslinya. `alasan_kode` (salah satu kunci
    `ALASAN_PEMBATALAN`) boleh None untuk klien lama; `stok_dikembalikan` disimpan sebagai boolean dan, demi kompatibilitas,
    juga sebagai teks di `catatan`.
    """
    asal = (
        db.query(Penjualan)
        .filter(Penjualan.nomor_order == order.id, Penjualan.jenis == JENIS_PENJUALAN)
        .first()
    )
    if asal is None:
        raise BukuPenjualanTidakLengkap(
            f"Pesanan #{order.id} berstatus penjualan terverifikasi tetapi tidak ada barisnya di buku penjualan. "
            "Pembatalan dihentikan supaya buku tidak menjadi tidak konsisten; periksa migrasi isi ulang buku penjualan."
        )
    baris = Penjualan(
        jenis=JENIS_PEMBATALAN,
        nomor_order=order.id,
        waktu=saat,
        tanggal_wib=waktu.tanggal_wib(saat),
        metode=asal.metode,
        subtotal=-asal.subtotal,
        ongkir=-asal.ongkir,
        alasan=alasan,
        alasan_kode=alasan_kode,
        stok_dikembalikan=bool(stok_dikembalikan),
        catatan=CATATAN_STOK_KEMBALI if stok_dikembalikan else CATATAN_STOK_TIDAK_KEMBALI,
        dibuat_oleh=oleh,
        provinsi=asal.provinsi,
        kota=asal.kota,
        dipesan_pada=asal.dipesan_pada,
        items=[
            PenjualanItem(
                produk_varian_id=item.produk_varian_id,
                nama_produk=item.nama_produk,
                berat_kg=item.berat_kg,
                harga_satuan=item.harga_satuan,
                jumlah=-item.jumlah,
                kategori=item.kategori,
            )
            for item in asal.items
        ],
    )
    db.add(baris)
    return baris
