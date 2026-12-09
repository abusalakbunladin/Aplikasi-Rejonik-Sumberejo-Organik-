import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import laporan_buku, laporan_bulanan, pemeriksaan, rekap_bulanan, stok_laporan, waktu
from app.deps import butuh_pemilik, get_db, get_current_user
from app.models import MutasiStok, Produk, ProdukVarian, RekapBulanan
from app.schemas import LaporanPenjualanItem, LaporanRingkasan, LaporanStokRendah, TutupBulanRequest

router = APIRouter(prefix="/laporan", tags=["Laporan"])

# Angka uang laporan dibaca dari BUKU penjualan (app/laporan_buku.py), bukan dari tabel orders.


def periode_laporan(
    periode: str | None = Query(None, description="Preset: " + ", ".join(waktu.PRESET_PERIODE) + f". Bawaan: {waktu.PERIODE_BAWAAN}."),
    dari: date | None = Query(None, description="Tanggal WIB (YYYY-MM-DD), inklusif. Wajib bersama `sampai`."),
    sampai: date | None = Query(None, description="Tanggal WIB (YYYY-MM-DD), inklusif. Wajib bersama `dari`."),
    # Login diperiksa SEBELUM parameter: permintaan tanpa login selalu 401, bukan 422.
    current_user: str = Depends(get_current_user),
) -> laporan_buku.Konteks:
    """Periode dari `periode` ATAU `dari` + `sampai` (tanpa keduanya: bulan-ini). Jam server dibaca SEKALI, dan "hari ini"
    ditentukan dalam WIB oleh server, bukan oleh peramban."""
    saat = waktu.sekarang_utc()
    try:
        if periode is not None and (dari is not None or sampai is not None):
            raise ValueError("Pilih salah satu: `periode`, atau `dari` bersama `sampai`.")
        if dari is not None or sampai is not None:
            if dari is None or sampai is None:
                raise ValueError("`dari` dan `sampai` harus diisi bersamaan.")
            rentang = waktu.rentang_kustom(dari, sampai)
        else:
            rentang = waktu.rentang_preset(periode or waktu.PERIODE_BAWAAN, waktu.tanggal_wib(saat))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return laporan_buku.Konteks(rentang=rentang, saat=saat)


@router.get("/penjualan", response_model=list[LaporanPenjualanItem])
def laporan_penjualan(
    response: Response,
    konteks: laporan_buku.Konteks = Depends(periode_laporan),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Penjualan per varian pada satu periode, dari buku penjualan. Bentuk respons tetap berupa DAFTAR (Dashboard lama membacanya);
    rentang yang dipakai ada di header `X-Laporan-Dari` dan `X-Laporan-Sampai` (YYYY-MM-DD)."""
    response.headers["X-Laporan-Dari"] = konteks.rentang.dari.isoformat()
    response.headers["X-Laporan-Sampai"] = konteks.rentang.sampai.isoformat()
    return laporan_buku.penjualan_per_varian(db, konteks.rentang)


@router.get("/ringkasan", response_model=LaporanRingkasan)
def laporan_ringkasan(
    konteks: laporan_buku.Konteks = Depends(periode_laporan),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Ringkasan satu periode (penjualan, pembatalan, ongkir, total diterima, pesanan, pembanding) dari buku penjualan."""
    return laporan_buku.ringkasan(db, konteks)


@router.get("/pemeriksaan")
def laporan_pemeriksaan(
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Hasil pemeriksaan konsistensi harian untuk lencana pada halaman Laporan."""
    return pemeriksaan.ringkasan_hasil(db)


@router.get("/stok-akhir-bulan")
def laporan_stok_akhir_bulan(
    bulan: str = Query(..., description="Bulan kalender WIB dengan format YYYY-MM."),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Saldo stok akhir bulan berdasarkan mutasi terakhir per varian, bukan stok sekarang.

    Riwayat sebelum tanggal saldo_awal P13 tidak tersedia dan tidak dikarang. Varian yang telah dihapus tetap muncul
    karena mutasi_stok tidak memiliki foreign key ke katalog.
    """
    cocok = re.fullmatch(r"(\d{4})-(0[1-9]|1[0-2])", bulan or "")
    if not cocok:
        raise HTTPException(status_code=422, detail="Parameter `bulan` harus berformat YYYY-MM.")
    tahun, nomor_bulan = int(cocok.group(1)), int(cocok.group(2))
    if not 2000 <= tahun <= 2100:
        raise HTTPException(status_code=422, detail="Tahun harus antara 2000 dan 2100.")
    akhir = date(tahun, nomor_bulan, calendar.monthrange(tahun, nomor_bulan)[1])
    riwayat_mulai = db.query(func.min(MutasiStok.tanggal_wib)).scalar()
    riwayat_terakhir = db.query(func.max(MutasiStok.tanggal_wib)).scalar()

    terakhir = (
        db.query(
            MutasiStok.produk_varian_id.label("produk_varian_id"),
            func.max(MutasiStok.id).label("mutasi_id"),
        )
        .filter(MutasiStok.tanggal_wib <= akhir)
        .group_by(MutasiStok.produk_varian_id)
        .subquery()
    )
    rows = (
        db.query(MutasiStok, Produk.nama, ProdukVarian.berat)
        .join(terakhir, MutasiStok.id == terakhir.c.mutasi_id)
        .outerjoin(ProdukVarian, ProdukVarian.id == MutasiStok.produk_varian_id)
        .outerjoin(Produk, Produk.id == ProdukVarian.produk_id)
        .order_by(MutasiStok.produk_varian_id)
        .all()
    )
    daftar = [
        {
            "produk_varian_id": m.produk_varian_id,
            "nama_produk": nama or f"Varian #{m.produk_varian_id} (sudah dihapus)",
            "berat_kg": float(berat) if berat is not None else None,
            "stok_akhir": m.stok_sesudah,
            "mutasi_terakhir_id": m.id,
            "tanggal_mutasi_terakhir": m.tanggal_wib,
            "jenis_mutasi_terakhir": m.jenis,
        }
        for m, nama, berat in rows
    ]
    return {
        "bulan": bulan,
        "sampai": akhir,
        "riwayat_tersedia": riwayat_mulai is not None and riwayat_mulai <= akhir,
        "riwayat_mulai": riwayat_mulai,
        "riwayat_terakhir": riwayat_terakhir,
        "jumlah_varian": len(daftar),
        "total_stok": sum(x["stok_akhir"] for x in daftar),
        "daftar": daftar,
        "catatan": (
            f"Riwayat sebelum {riwayat_mulai.isoformat()} tidak tersedia; saldo awal dibuat saat migrasi P13."
            if riwayat_mulai is not None else "Buku mutasi stok belum memiliki data."
        ),
    }


@router.get("/mutasi-stok")
def laporan_mutasi_stok(
    varian: int | None = Query(None, ge=1, description="ID varian; opsional untuk semua varian."),
    dari: date | None = Query(None, description="Tanggal WIB awal, inklusif."),
    sampai: date | None = Query(None, description="Tanggal WIB akhir, inklusif."),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Daftar mutasi stok berperiode WIB. Default: 30 hari kalender terakhir menurut server."""
    hari_ini = waktu.tanggal_wib(waktu.sekarang_utc())
    if dari is None and sampai is None:
        sampai = hari_ini
        dari = hari_ini - timedelta(days=29)
    elif dari is None or sampai is None:
        raise HTTPException(status_code=422, detail="Parameter `dari` dan `sampai` harus diisi bersamaan.")
    if dari > sampai:
        raise HTTPException(status_code=422, detail="Tanggal `dari` tidak boleh setelah `sampai`.")
    if dari < waktu.TANGGAL_TERAWAL or sampai > waktu.TANGGAL_TERAKHIR:
        raise HTTPException(status_code=422, detail="Tanggal harus antara 2000-01-01 dan 2100-12-31.")

    query = (
        db.query(MutasiStok, Produk.nama, ProdukVarian.berat)
        .outerjoin(ProdukVarian, ProdukVarian.id == MutasiStok.produk_varian_id)
        .outerjoin(Produk, Produk.id == ProdukVarian.produk_id)
        .filter(MutasiStok.tanggal_wib >= dari, MutasiStok.tanggal_wib < sampai + timedelta(days=1))
    )
    if varian is not None:
        query = query.filter(MutasiStok.produk_varian_id == varian)
    total = query.count()
    baris = query.order_by(MutasiStok.waktu.desc(), MutasiStok.id.desc()).limit(501).all()
    dibatasi = len(baris) > 500
    baris = baris[:500]
    return {
        "varian": varian,
        "dari": dari,
        "sampai": sampai,
        "total": total,
        "dibatasi": dibatasi,
        "daftar": [
            {
                "id": m.id,
                "waktu": waktu.iso_wib(m.waktu),
                "tanggal_wib": m.tanggal_wib,
                "produk_varian_id": m.produk_varian_id,
                "nama_produk": nama or f"Varian #{m.produk_varian_id} (sudah dihapus)",
                "berat_kg": float(berat) if berat is not None else None,
                "jenis": m.jenis,
                "jumlah": m.jumlah,
                "stok_sesudah": m.stok_sesudah,
                "rujukan_jenis": m.rujukan_jenis,
                "rujukan_id": m.rujukan_id,
                "oleh": m.oleh,
            }
            for m, nama, berat in baris
        ],
    }


@router.get("/stok-rendah", response_model=list[LaporanStokRendah])
def laporan_stok_rendah(
    batas: int | None = Query(
        None, ge=0,
        description="Opsional. Menimpa batas per varian dan batas bawaan untuk SEMUA varian (perilaku lama). Tanpa ini tiap varian "
                    "memakai batasnya sendiri, atau batas bawaan bila belum diatur.",
    ),
    semua: bool = Query(
        False,
        description="Opsional. true = sertakan juga varian berstatus `aman` (tab Stok). Tanpa ini hanya varian `habis` dan `rendah`, "
                    "seperti respons lama.",
    ),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Laporan stok per varian: stok siap jual, stok tertahan pesanan belum dibayar, batas, laju jual 30 hari, perkiraan habis,
    dan beras curah siap kemas. Urut paling mendesak lebih dulu. Definisi lengkap: app/stok_laporan.py.

    Kompatibel mundur: `?batas=N` tanpa `semua` mengembalikan varian dengan stok <= N dan lima field lama (id, nama, berat, stok,
    status) tetap berarti sama; hanya urutannya kini menurut urgensi dan ada field tambahan.
    """
    return stok_laporan.laporan_stok(db, batas=batas, semua=semua)

# ---------------------------------------------------------------- P7: laporan bulanan dan pembatalan (semuanya baca-saja)


def _bool_query(teks: str, nama: str) -> bool:
    nilai = teks.strip().lower()
    if nilai in ("true", "1", "ya"):
        return True
    if nilai in ("false", "0", "tidak"):
        return False
    raise HTTPException(status_code=422, detail=f"Parameter `{nama}` harus true atau false.")


@dataclass(frozen=True)
class ParameterTahunBulanan:
    tahun: int
    tahun_lalu: bool
    kembalikan_ke_asal: bool
    hari_ini: date


def parameter_tahun_bulanan(
    tahun: str | None = Query(None, description="Tahun kalender 2020 sampai tahun depan; bila kosong memakai tahun WIB server saat ini."),
    tahun_lalu: str = Query("false", description="true untuk menyertakan pembanding bulan yang sama tahun lalu."),
    kembalikan_ke_asal: str = Query("false", description="true untuk analisis yang menempatkan pembatalan pada bulan penjualan asal."),
    current_user: str = Depends(get_current_user),
) -> ParameterTahunBulanan:
    saat = waktu.sekarang_utc()
    if tahun is None or not tahun.strip():
        tahun_int = waktu.tanggal_wib(saat).year
    else:
        try:
            tahun_int = int(tahun)
        except (TypeError, ValueError):
            raise HTTPException(status_code=422, detail="Parameter `tahun` harus berupa bilangan tahun.")
        if str(tahun_int) != tahun.strip():
            raise HTTPException(status_code=422, detail="Parameter `tahun` harus berupa bilangan tahun tanpa format tambahan.")
    if not 2020 <= tahun_int <= waktu.tanggal_wib(saat).year + 1:
        raise HTTPException(status_code=422, detail=f"Tahun harus antara 2020 dan {waktu.tanggal_wib(saat).year + 1}.")
    return ParameterTahunBulanan(
        tahun=tahun_int,
        tahun_lalu=_bool_query(tahun_lalu, "tahun_lalu"),
        kembalikan_ke_asal=_bool_query(kembalikan_ke_asal, "kembalikan_ke_asal"),
        hari_ini=waktu.tanggal_wib(saat),
    )


@router.get("/penjualan-bulanan")
def laporan_penjualan_bulanan(
    parameter: ParameterTahunBulanan = Depends(parameter_tahun_bulanan),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Dua belas bulan kalender, dengan status jujur dan angka dari buku penjualan (P5)."""
    return laporan_bulanan.penjualan_bulanan(
        db,
        tahun=parameter.tahun,
        hari_ini=parameter.hari_ini,
        sertakan_tahun_lalu=parameter.tahun_lalu,
        kembalikan_ke_asal=parameter.kembalikan_ke_asal,
    )


@router.get("/penjualan-bulanan/{bulan}")
def laporan_rincian_bulan(
    bulan: str,
    kembalikan_ke_asal: str = Query("false", description="true untuk analisis pembatalan pada bulan penjualan asal."),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Rincian YYYY-MM: per varian, lima produk terlaris, metode, harian, pembatalan, dan bulan pembanding."""
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", bulan):
        raise HTTPException(status_code=422, detail="`bulan` harus berformat YYYY-MM dengan bulan 01 sampai 12.")
    tahun_int, bulan_int = map(int, bulan.split("-"))
    saat = waktu.sekarang_utc()
    tahun_maks = waktu.tanggal_wib(saat).year + 1
    if not 2020 <= tahun_int <= tahun_maks:
        raise HTTPException(status_code=422, detail=f"Tahun bulan harus antara 2020 dan {tahun_maks}.")
    mode = _bool_query(kembalikan_ke_asal, "kembalikan_ke_asal")
    return laporan_bulanan.rincian_bulan(
        db,
        tahun_int,
        bulan_int,
        waktu.tanggal_wib(saat),
        kembalikan_ke_asal=mode,
    )


def _respons_draf_tutup_bulan(db: Session, bulan: str) -> dict:
    draf = rekap_bulanan.draf_bulan(db, bulan, hari_ini=waktu.tanggal_wib(waktu.sekarang_utc()))
    draf.update(rekap_bulanan.syarat_tutup_pertama(db))
    bukti = db.get(RekapBulanan, bulan)
    if bukti is None:
        return draf
    cocok = rekap_bulanan.cocok_dengan_rekap(draf, bukti)
    draf.update(
        sudah_ditutup=True,
        ditutup_oleh=bukti.ditutup_oleh,
        ditutup_pada=waktu.ke_wib(bukti.ditutup_pada).isoformat(timespec="seconds") + "+07:00",
        rekap_cocok=cocok,
        rekap_peringatan=not cocok,
        rekap_beku=rekap_bulanan.rekap_ke_dict(bukti),
        checksum_beku=bukti.checksum,
    )
    return draf


@router.get("/tutup-bulan/{bulan}")
def draf_tutup_bulan(
    bulan: str,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Draf hitung ulang yang dilihat sebelum pemilik membekukan bulan."""
    try:
        return _respons_draf_tutup_bulan(db, bulan)
    except rekap_bulanan.BulanBerjalan as e:
        raise HTTPException(status_code=422, detail=str(e))
    except rekap_bulanan.BulanTidakValid as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/tutup-bulan/{bulan}")
def aksi_tutup_bulan(
    bulan: str,
    data: TutupBulanRequest,
    db: Session = Depends(get_db),
    pemilik: str = Depends(butuh_pemilik),
):
    """Bekukan bukti bulan. Hanya pemilik; buku tetap tidak berubah dan bulan tak dapat dibuka lagi."""
    try:
        return rekap_bulanan.tutup_bulan(
            db,
            bulan=bulan,
            oleh=pemilik,
            checksum_dilihat=data.checksum,
            konfirmasi_perkiraan=data.konfirmasi_perkiraan,
            hari_ini=waktu.tanggal_wib(waktu.sekarang_utc()),
        )
    except rekap_bulanan.BulanBerjalan as e:
        raise HTTPException(status_code=422, detail=str(e))
    except rekap_bulanan.BulanTidakValid as e:
        raise HTTPException(status_code=422, detail=str(e))
    except rekap_bulanan.PerkiraanBelumDikonfirmasi as e:
        raise HTTPException(status_code=422, detail=str(e))
    except rekap_bulanan.DrafBerubah as e:
        raise HTTPException(status_code=409, detail=str(e))


@dataclass(frozen=True)
class ParameterPembatalan:
    rentang: waktu.Rentang
    kembalikan_ke_asal: bool


def parameter_pembatalan(
    dari: str | None = Query(None, description="Tanggal awal WIB (YYYY-MM-DD), inklusif."),
    sampai: str | None = Query(None, description="Tanggal akhir WIB (YYYY-MM-DD), inklusif; rentang maksimal 366 hari."),
    kembalikan_ke_asal: str = Query("false", description="true untuk memilih rentang berdasarkan bulan/tanggal penjualan asal."),
    current_user: str = Depends(get_current_user),
) -> ParameterPembatalan:
    if not dari or not sampai:
        raise HTTPException(status_code=422, detail="Parameter `dari` dan `sampai` wajib diisi bersama.")
    try:
        awal = date.fromisoformat(dari)
        akhir = date.fromisoformat(sampai)
        if awal.isoformat() != dari or akhir.isoformat() != sampai:
            raise ValueError("Tanggal harus berformat YYYY-MM-DD.")
        rentang = waktu.rentang_kustom(awal, akhir)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return ParameterPembatalan(
        rentang=rentang,
        kembalikan_ke_asal=_bool_query(kembalikan_ke_asal, "kembalikan_ke_asal"),
    )


@router.get("/pembatalan")
def laporan_pembatalan(
    parameter: ParameterPembatalan = Depends(parameter_pembatalan),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Daftar pembatalan, nilai, alasan, stok kembali, dan pelaku; tidak membaca data pribadi pembeli."""
    return laporan_bulanan.daftar_pembatalan(
        db,
        parameter.rentang,
        kembalikan_ke_asal=parameter.kembalikan_ke_asal,
    )
