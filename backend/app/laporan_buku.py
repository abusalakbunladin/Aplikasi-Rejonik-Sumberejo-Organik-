"""Angka laporan penjualan, dihitung dari BUKU penjualan (tabel `penjualan` dan `penjualan_item`), bukan dari `orders`.

Kenapa buku: tabel `orders` bersifat kumulatif dan berubah (pesanan dihapus, status dibatalkan), sehingga laporan lama
"melupakan" pesanan yang dibatalkan. Buku mencatat kejadian: penjualan pada tanggal verifikasi pembayaran, pembatalan sebagai
baris NEGATIF pada tanggal pembatalan. Bulan penjualan asal tetap utuh, koreksinya jatuh di bulan pembatalan.

Definisi metrik (satu definisi untuk semua tampilan; ditulis juga di docs/PANDUAN.md, 7.10). Periode = rentang `tanggal_wib`
inklusif di kedua ujung.
- penjualan produk  = Σ jumlah x harga_satuan item pada baris jenis `penjualan` (bukan `penjualan.subtotal`)
- pembatalan        = hal yang sama pada baris jenis `pembatalan` (NEGATIF, di tanggal pembatalan)
- penjualan bersih  = penjualan produk + pembatalan (satu bulan bisa negatif)
- ongkir            = Σ `penjualan.ongkir` semua baris (pembatalan negatif; ambil sendiri 0); total diterima = bersih + ongkir
- pesanan terjual / dibatalkan = jumlah baris jenis `penjualan` / `pembatalan`
- pcs bersih        = Σ jumlah item (pembatalan negatif), per varian dikelompokkan menurut `produk_varian_id`
- rata-rata per pesanan = penjualan produk / pesanan terjual (None, ditampilkan "—", bila 0)
- kontribusi %      = penjualan bersih varian / total penjualan bersih (None bila total <= 0)
- perubahan %       = (sekarang - pembanding) / |pembanding| (None bila pembanding 0)
- perkiraan         = periode memuat baris dengan catatan 'isi ulang' (data lama yang diisi ulang migrasi; waktu bayarnya = tanggal pesan)

Persentase dihitung DI SINI (bukan di peramban), dibulatkan satu desimal (setengah menjauhi nol, bukan pembulatan bankir
Python); rupiah selalu bilangan bulat. Modul ini hanya MEMBACA.

Pola kueri: kelompokkan/saring dengan kolom `penjualan.tanggal_wib` apa adanya (`>= dari AND < sampai + 1 hari`), tanpa fungsi
di kolom, supaya indeks `ix_penjualan_tanggal_wib` terpakai. Angka per item dan angka per baris (ongkir, hitungan pesanan)
dihitung di DUA kueri terpisah: menjumlahkan `penjualan.ongkir` setelah join ke item akan melipatgandakannya sebanyak itemnya.
"""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app import waktu
from app.buku_penjualan import JENIS_PEMBATALAN, JENIS_PENJUALAN
from app.models import Penjualan, PenjualanItem, Produk, ProdukVarian

# Catatan yang diberikan migrasi a9d3f5b7c1e8 pada baris buku hasil isi ulang pesanan lama (waktu verifikasinya tidak tercatat).
CATATAN_ISI_ULANG = "isi ulang"


@dataclass(frozen=True)
class Konteks:
    """Periode yang diminta beserta SATU pembacaan jam server (`saat`, UTC naif), supaya `berjalan` dan `diperbarui_pada` konsisten."""

    rentang: waktu.Rentang
    saat: datetime

    @property
    def hari_ini(self) -> date:
        return waktu.tanggal_wib(self.saat)


# ---------------------------------------------------------------- hitungan kecil (murni, tanpa database)
def _satu_desimal(nilai: Decimal) -> float:
    return float(nilai.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def kontribusi_persen(bagian: int, total: int) -> float | None:
    """Bagian dari total, persen satu desimal. None bila total <= 0 (tidak ada dasar yang bermakna)."""
    if total <= 0:
        return None
    return _satu_desimal(Decimal(bagian) * 100 / Decimal(total))


def perubahan_persen(sekarang: int, pembanding: int) -> float | None:
    """(sekarang - pembanding) / |pembanding|, persen satu desimal. None bila pembanding 0."""
    if pembanding == 0:
        return None
    return _satu_desimal(Decimal(sekarang - pembanding) * 100 / abs(Decimal(pembanding)))


def rata_rata_bulat(jumlah: int, banyak: int) -> int | None:
    """jumlah / banyak dalam rupiah bulat (setengah menjauhi nol). None bila banyak 0."""
    if banyak == 0:
        return None
    return int((Decimal(jumlah) / Decimal(banyak)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


# ---------------------------------------------------------------- kueri
def _jumlah_jenis(jenis: str, nilai):
    """SUM(CASE WHEN penjualan.jenis = :jenis THEN nilai ELSE 0 END), 0 bila tidak ada baris (SUM kosong = NULL)."""
    return func.coalesce(func.sum(case((Penjualan.jenis == jenis, nilai), else_=0)), 0)


def _rupiah_item():
    return PenjualanItem.jumlah * PenjualanItem.harga_satuan


def _angka_periode(db: Session, rentang: waktu.Rentang) -> dict:
    """Angka mentah satu rentang: penjualan, pembatalan, ongkir, hitungan pesanan, pcs bersih, dan apakah memuat data isi ulang."""
    item = (
        db.query(
            _jumlah_jenis(JENIS_PENJUALAN, _rupiah_item()),
            _jumlah_jenis(JENIS_PEMBATALAN, _rupiah_item()),
            func.coalesce(func.sum(PenjualanItem.jumlah), 0),
        )
        .join(Penjualan, Penjualan.id == PenjualanItem.penjualan_id)
        .filter(Penjualan.tanggal_wib >= rentang.dari, Penjualan.tanggal_wib < rentang.sampai_berikutnya)
        .one()
    )
    baris = (
        db.query(
            func.coalesce(func.sum(case((Penjualan.jenis == JENIS_PENJUALAN, 1), else_=0)), 0),
            func.coalesce(func.sum(case((Penjualan.jenis == JENIS_PEMBATALAN, 1), else_=0)), 0),
            func.coalesce(func.sum(Penjualan.ongkir), 0),
            func.coalesce(func.sum(case((Penjualan.catatan == CATATAN_ISI_ULANG, 1), else_=0)), 0),
        )
        .filter(Penjualan.tanggal_wib >= rentang.dari, Penjualan.tanggal_wib < rentang.sampai_berikutnya)
        .one()
    )
    penjualan, pembatalan = int(item[0]), int(item[1])
    return dict(
        penjualan=penjualan,
        pembatalan=pembatalan,
        bersih=penjualan + pembatalan,
        pcs_bersih=int(item[2]),
        pesanan_terjual=int(baris[0]),
        pesanan_dibatalkan=int(baris[1]),
        ongkir=int(baris[2]),
        perkiraan=int(baris[3]) > 0,
    )


def ringkasan(db: Session, konteks: Konteks) -> dict:
    """Isi `GET /api/laporan/ringkasan`: angka periode, pembanding, dan label kejujuran (`perkiraan`, `berjalan`)."""
    rentang = konteks.rentang
    sekarang = _angka_periode(db, rentang)
    cara, rentang_banding = waktu.rentang_pembanding(rentang)
    lalu = _angka_periode(db, rentang_banding)
    return dict(
        periode=rentang.nama,
        dari=rentang.dari,
        sampai=rentang.sampai,
        bandingkan=cara,
        berjalan=rentang.sampai >= konteks.hari_ini,
        penjualan=sekarang["penjualan"],
        pembatalan=sekarang["pembatalan"],
        bersih=sekarang["bersih"],
        ongkir=sekarang["ongkir"],
        total_diterima=sekarang["bersih"] + sekarang["ongkir"],
        pesanan_terjual=sekarang["pesanan_terjual"],
        pesanan_dibatalkan=sekarang["pesanan_dibatalkan"],
        pcs_bersih=sekarang["pcs_bersih"],
        rata_rata_per_pesanan=rata_rata_bulat(sekarang["penjualan"], sekarang["pesanan_terjual"]),
        perkiraan=sekarang["perkiraan"],
        pembanding=dict(
            dari=rentang_banding.dari,
            sampai=rentang_banding.sampai,
            nilai=lalu["bersih"],
            perubahan_persen=perubahan_persen(sekarang["bersih"], lalu["bersih"]),
            perkiraan=lalu["perkiraan"],
        ),
        diperbarui_pada=waktu.iso_wib(konteks.saat),
    )


def _nama_varian(db: Session, ids: list[int]) -> dict[int, tuple[str, float]]:
    """Nama produk dan berat per `produk_varian_id`: nama TERBARU dari tabel produk (supaya produk yang diganti namanya tidak
    terpecah jadi dua baris); bila varian sudah dihapus, salinan TERAKHIR di buku (baris `penjualan_item` dengan id terbesar)."""
    if not ids:
        return {}
    nama = {
        vid: (produk, float(berat))
        for vid, produk, berat in db.query(ProdukVarian.id, Produk.nama, ProdukVarian.berat)
        .join(Produk, Produk.id == ProdukVarian.produk_id)
        .filter(ProdukVarian.id.in_(ids))
    }
    hilang = [i for i in ids if i not in nama]
    if hilang:
        for vid, produk, berat in (
            db.query(PenjualanItem.produk_varian_id, PenjualanItem.nama_produk, PenjualanItem.berat_kg)
            .filter(PenjualanItem.produk_varian_id.in_(hilang))
            .order_by(PenjualanItem.id)
        ):
            nama[vid] = (produk, float(berat))  # urut naik: yang terakhir menimpa, jadi salinan terbaru yang dipakai
    return nama


def penjualan_per_varian(db: Session, rentang: waktu.Rentang) -> list[dict]:
    """Isi `GET /api/laporan/penjualan`: satu baris per varian yang punya kejadian di periode (penjualan ATAU pembatalan).

    Dikelompokkan menurut `produk_varian_id`, bukan nama. Urut: nama (tanpa beda huruf besar/kecil), berat, id varian.
    """
    hasil = (
        db.query(
            PenjualanItem.produk_varian_id,
            _jumlah_jenis(JENIS_PENJUALAN, PenjualanItem.jumlah),
            _jumlah_jenis(JENIS_PEMBATALAN, PenjualanItem.jumlah),
            _jumlah_jenis(JENIS_PENJUALAN, _rupiah_item()),
            _jumlah_jenis(JENIS_PEMBATALAN, _rupiah_item()),
        )
        .join(Penjualan, Penjualan.id == PenjualanItem.penjualan_id)
        .filter(Penjualan.tanggal_wib >= rentang.dari, Penjualan.tanggal_wib < rentang.sampai_berikutnya)
        .group_by(PenjualanItem.produk_varian_id)
        .all()
    )
    nama = _nama_varian(db, [r[0] for r in hasil])
    baris = []
    for vid, terjual, batal_pcs, penjualan, pembatalan in hasil:
        terjual, batal_pcs, penjualan, pembatalan = int(terjual), int(batal_pcs), int(penjualan), int(pembatalan)
        nama_produk, berat = nama[vid]
        baris.append(
            dict(
                produk_varian_id=vid,
                nama_produk=nama_produk,
                berat=berat,
                terjual_pcs=terjual,
                pembatalan_pcs=batal_pcs,
                terjual_bersih_pcs=terjual + batal_pcs,
                penjualan=penjualan,
                pembatalan=pembatalan,
                penjualan_bersih=penjualan + pembatalan,
            )
        )
    total = sum(b["penjualan_bersih"] for b in baris)
    for b in baris:
        b["kontribusi_persen"] = kontribusi_persen(b["penjualan_bersih"], total)
        # Field LAMA yang masih dibaca Dashboard dan halaman Laporan lama sampai P11; isinya kini dari buku (angka bersih).
        b["total_terjual"] = b["terjual_bersih_pcs"]
        b["total_pendapatan"] = b["penjualan_bersih"]
    baris.sort(key=lambda b: (b["nama_produk"].casefold(), b["berat"], b["produk_varian_id"]))
    return baris
