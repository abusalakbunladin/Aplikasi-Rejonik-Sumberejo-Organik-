"""Draf, pembekuan, dan rekonsiliasi rekap tutup bulan (P15).

Angka dihitung ulang dari buku penjualan dan itemnya setiap kali diminta. Tabel rekap_bulanan hanya menyimpan bukti beku
saat pemilik menutup bulan. Checksum mencakup seluruh kolom buku dan item (urutan ID), sehingga perubahan isi yang tidak
mengubah total agregat tetap terdeteksi.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app import laporan_buku, log_aktivitas, waktu
from app.models import Penjualan, RekapBulanan

POLA_BULAN = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
KOLOM_ANGKA = (
    "penjualan", "pembatalan", "bersih", "ongkir", "total_diterima",
    "pesanan_terjual", "pesanan_dibatalkan", "pcs_bersih",
)


class BulanTidakValid(ValueError):
    pass


class BulanBerjalan(ValueError):
    pass


class DrafBerubah(RuntimeError):
    pass


class PerkiraanBelumDikonfirmasi(ValueError):
    pass


def validasi_bulan(bulan: str) -> tuple[int, int]:
    cocok = POLA_BULAN.fullmatch(str(bulan or ""))
    if not cocok:
        raise BulanTidakValid("Bulan harus berformat YYYY-MM.")
    tahun, nomor = int(cocok.group(1)), int(cocok.group(2))
    if not 2000 <= tahun <= 2100:
        raise BulanTidakValid("Tahun bulan harus antara 2000 dan 2100.")
    return tahun, nomor


def rentang_bulan(bulan: str) -> tuple[date, date]:
    tahun, nomor = validasi_bulan(bulan)
    awal = date(tahun, nomor, 1)
    if nomor == 12:
        berikut = date(tahun + 1, 1, 1)
    else:
        berikut = date(tahun, nomor + 1, 1)
    return awal, berikut


def _waktu_iso(nilai: datetime | None) -> str | None:
    return nilai.isoformat(timespec="seconds") if nilai else None


def _baris_kanonik(baris: Penjualan) -> dict:
    """Semua kolom buku termasuk metadata, dan seluruh item yang diurutkan berdasarkan ID."""
    return {
        "id": int(baris.id),
        "jenis": baris.jenis,
        "nomor_order": int(baris.nomor_order),
        "waktu": _waktu_iso(baris.waktu),
        "tanggal_wib": baris.tanggal_wib.isoformat(),
        "metode": baris.metode,
        "subtotal": int(baris.subtotal),
        "ongkir": int(baris.ongkir or 0),
        "alasan": baris.alasan,
        "catatan": baris.catatan,
        "dibuat_oleh": baris.dibuat_oleh,
        "provinsi": baris.provinsi,
        "kota": baris.kota,
        "dipesan_pada": _waktu_iso(baris.dipesan_pada),
        "alasan_kode": baris.alasan_kode,
        "stok_dikembalikan": None if baris.stok_dikembalikan is None else bool(baris.stok_dikembalikan),
        "items": [
            {
                "id": int(item.id),
                "produk_varian_id": int(item.produk_varian_id),
                "nama_produk": item.nama_produk,
                "berat_kg": float(item.berat_kg),
                "harga_satuan": int(item.harga_satuan),
                "jumlah": int(item.jumlah),
                "kategori": item.kategori,
            }
            for item in sorted(baris.items, key=lambda x: x.id)
        ],
    }


def draf_bulan(db: Session, bulan: str, hari_ini: date | None = None) -> dict:
    """Hitung ulang satu bulan dari buku (tanggal_wib >= awal dan < awal bulan berikutnya)."""
    tahun, nomor = validasi_bulan(bulan)
    awal, berikut = rentang_bulan(bulan)
    hari_ini = hari_ini or waktu.tanggal_wib(waktu.sekarang_utc())
    if (tahun, nomor) >= (hari_ini.year, hari_ini.month):
        raise BulanBerjalan("Bulan berjalan atau bulan mendatang tidak dapat ditutup.")

    baris = (
        db.query(Penjualan)
        .options(selectinload(Penjualan.items))
        .filter(Penjualan.tanggal_wib >= awal, Penjualan.tanggal_wib < berikut)
        .order_by(Penjualan.id)
        .all()
    )
    pertama = db.query(Penjualan.tanggal_wib).order_by(Penjualan.tanggal_wib, Penjualan.id).first()
    if pertama is None or awal < pertama[0].replace(day=1):
        raise BulanTidakValid("Belum ada data buku penjualan pada atau sebelum bulan ini.")

    penjualan = sum(int(x.subtotal) for x in baris if x.jenis == "penjualan")
    pembatalan = sum(int(x.subtotal) for x in baris if x.jenis == "pembatalan")
    ongkir = sum(int(x.ongkir or 0) for x in baris)
    terjual = sum(1 for x in baris if x.jenis == "penjualan")
    dibatalkan = sum(1 for x in baris if x.jenis == "pembatalan")
    pcs = sum(int(item.jumlah) for x in baris for item in x.items)
    bersih = penjualan + pembatalan
    isi_ulang = sum(1 for x in baris if x.jenis == "penjualan" and x.catatan == laporan_buku.CATATAN_ISI_ULANG)
    kanonik = [_baris_kanonik(x) for x in baris]
    payload = json.dumps(kanonik, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    checksum = hashlib.sha256(payload).hexdigest()
    angka = {
        "penjualan": penjualan,
        "pembatalan": pembatalan,
        "bersih": bersih,
        "ongkir": ongkir,
        "total_diterima": bersih + ongkir,
        "pesanan_terjual": terjual,
        "pesanan_dibatalkan": dibatalkan,
        "pcs_bersih": pcs,
    }
    return {
        "bulan": bulan,
        **angka,
        "jumlah_baris_buku": len(baris),
        "id_buku_terakhir": int(baris[-1].id) if baris else None,
        "checksum": checksum,
        "jumlah_pesanan_perkiraan": isi_ulang,
        "perkiraan": isi_ulang > 0,
        "peringatan_perkiraan": (
            f"{isi_ulang} pesanan lama diisi ulang; tanggal bayarnya memakai tanggal pesan."
            if isi_ulang else None
        ),
        "sudah_ditutup": False,
    }


def syarat_tutup_pertama(db: Session) -> dict:
    """Sebelum bukti pertama dibuat, minta pemilik memeriksa seluruh bulan berisi hasil isi ulang P1."""
    sudah_ada_rekap = db.query(RekapBulanan.bulan).first() is not None
    tanggal_isi_ulang = (
        db.query(Penjualan.tanggal_wib)
        .filter(
            Penjualan.jenis == "penjualan",
            Penjualan.catatan == laporan_buku.CATATAN_ISI_ULANG,
        )
        .all()
    )
    jumlah_per_bulan: dict[str, int] = {}
    for (tanggal,) in tanggal_isi_ulang:
        kunci = tanggal.strftime("%Y-%m")
        jumlah_per_bulan[kunci] = jumlah_per_bulan.get(kunci, 0) + 1
    daftar = [
        {"bulan": bulan, "jumlah_pesanan": jumlah}
        for bulan, jumlah in sorted(jumlah_per_bulan.items())
    ]
    perlu_konfirmasi = not sudah_ada_rekap
    teks = "; ".join(f"{x['bulan']} ({x['jumlah_pesanan']} pesanan)" for x in daftar)
    if perlu_konfirmasi and daftar:
        peringatan = (
            f"Data isi ulang masih tercatat pada: {teks}. Pastikan pengayaan P1 telah selesai dan seluruh bulan perkiraan "
            "sudah diperiksa serta dinyatakan wajar sebelum bukti tutup bulan pertama dibuat."
        )
    elif perlu_konfirmasi:
        peringatan = (
            "Ini adalah penutupan pertama. Tidak ditemukan baris penjualan bertanda isi ulang; pastikan pengayaan P1 "
            "sudah selesai di lingkungan ini dan data historis telah diperiksa sebelum membuat bukti pertama."
        )
    else:
        peringatan = None
    return {
        "penutupan_pertama": not sudah_ada_rekap,
        "penutupan_pertama_perlu_konfirmasi": perlu_konfirmasi,
        "bulan_isi_ulang_historis": daftar,
        "peringatan_penutupan_pertama": peringatan,
    }


def rekap_ke_dict(rekap: RekapBulanan) -> dict:
    return {
        "bulan": rekap.bulan,
        **{k: int(getattr(rekap, k) or 0) for k in KOLOM_ANGKA},
        "jumlah_baris_buku": int(rekap.jumlah_baris_buku),
        "id_buku_terakhir": rekap.id_buku_terakhir,
        "checksum": rekap.checksum,
        "ditutup_oleh": rekap.ditutup_oleh,
        "ditutup_pada": waktu.ke_wib(rekap.ditutup_pada).isoformat(timespec="seconds") + "+07:00",
        "sudah_ditutup": True,
        "perkiraan": False,
    }


def cocok_dengan_rekap(draf: dict, rekap: RekapBulanan) -> bool:
    """Checksum adalah pemeriksaan utama; angka dan jumlah baris ikut diperiksa untuk diagnosis/migrasi."""
    return (
        draf["checksum"] == rekap.checksum
        and int(draf["jumlah_baris_buku"]) == int(rekap.jumlah_baris_buku)
        and draf["id_buku_terakhir"] == rekap.id_buku_terakhir
        and all(int(draf[k]) == int(getattr(rekap, k)) for k in KOLOM_ANGKA)
    )


def tutup_bulan(
    db: Session,
    bulan: str,
    oleh: str,
    checksum_dilihat: str,
    konfirmasi_perkiraan: bool = False,
    hari_ini: date | None = None,
) -> dict:
    """Simpan rekap beku. Idempotensi diputuskan oleh PK bulan; checksum mencegah menutup draf yang sudah berubah."""
    validasi_bulan(bulan)
    ada = db.query(RekapBulanan).filter(RekapBulanan.bulan == bulan).with_for_update().one_or_none()
    if ada is not None:
        return {**rekap_ke_dict(ada), "sudah_ditutup_sebelumnya": True, "rekap_cocok": None}

    draf = draf_bulan(db, bulan, hari_ini)
    if not checksum_dilihat or checksum_dilihat != draf["checksum"]:
        raise DrafBerubah("Data buku berubah sejak draf dibuka. Muat ulang draf dan periksa kembali sebelum menutup bulan.")
    syarat_pertama = syarat_tutup_pertama(db)
    if (draf["perkiraan"] or syarat_pertama["penutupan_pertama_perlu_konfirmasi"]) and not konfirmasi_perkiraan:
        peringatan = []
        if draf["perkiraan"] and draf["peringatan_perkiraan"]:
            peringatan.append(draf["peringatan_perkiraan"])
        if syarat_pertama["penutupan_pertama_perlu_konfirmasi"] and syarat_pertama["peringatan_penutupan_pertama"]:
            peringatan.append(syarat_pertama["peringatan_penutupan_pertama"])
        raise PerkiraanBelumDikonfirmasi(
            " ".join(peringatan) + " Pemilik harus menyatakan sudah memeriksa data perkiraan dan menyatakannya wajar."
        )

    saat = waktu.sekarang_utc()
    rekap = RekapBulanan(
        bulan=bulan,
        **{k: int(draf[k]) for k in KOLOM_ANGKA},
        jumlah_baris_buku=int(draf["jumlah_baris_buku"]),
        id_buku_terakhir=draf["id_buku_terakhir"],
        checksum=draf["checksum"],
        ditutup_oleh=oleh,
        ditutup_pada=saat,
    )
    db.add(rekap)
    log_aktivitas.catat(
        db, oleh, log_aktivitas.AKSI_TUTUP_BULAN, f"bulan:{bulan}",
        f"Bulan {bulan} ditutup; bersih={draf['bersih']}; {draf['jumlah_baris_buku']} baris buku; "
        f"konfirmasi_perkiraan={'ya' if konfirmasi_perkiraan else 'tidak'}; checksum {draf['checksum'][:16]}…",
        saat=saat,
    )
    try:
        db.flush()
    except IntegrityError:
        # Dua permintaan pemilik dapat beradu pada PK yang sama. Pemenang menjadi bukti; permintaan berikutnya idempoten.
        db.rollback()
        ada = db.query(RekapBulanan).filter(RekapBulanan.bulan == bulan).one_or_none()
        if ada is None:
            raise
        return {**rekap_ke_dict(ada), "sudah_ditutup_sebelumnya": True, "rekap_cocok": None}
    db.commit()
    return {**rekap_ke_dict(rekap), "sudah_ditutup_sebelumnya": False, "rekap_cocok": True}


def daftar_bulan_belum_ditutup(db: Session, hari_ini: date) -> list[str]:
    """Semua bulan historis sejak bulan buku pertama sampai bulan lalu yang belum ditutup (catch-up timer)."""
    pertama = db.query(Penjualan.tanggal_wib).order_by(Penjualan.tanggal_wib, Penjualan.id).first()
    if pertama is None:
        return []
    mulai = pertama[0].replace(day=1)
    akhir = date(hari_ini.year, hari_ini.month, 1)
    bulan = []
    tahun, nomor = mulai.year, mulai.month
    while date(tahun, nomor, 1) < akhir:
        nilai = f"{tahun:04d}-{nomor:02d}"
        if db.query(RekapBulanan.bulan).filter(RekapBulanan.bulan == nilai).first() is None:
            bulan.append(nilai)
        nomor += 1
        if nomor == 13:
            tahun += 1
            nomor = 1
    return bulan


def periksa_semua_rekap(db: Session, hari_ini: date | None = None) -> dict:
    """Hitung ulang semua bulan yang sudah dibekukan; kembalikan daftar bukti yang berubah."""
    hasil = []
    for rekap in db.query(RekapBulanan).order_by(RekapBulanan.bulan).all():
        try:
            draf = draf_bulan(db, rekap.bulan, hari_ini=hari_ini)
        except (BulanTidakValid, BulanBerjalan) as exc:
            hasil.append({"bulan": rekap.bulan, "cocok": False, "detail": str(exc)})
            continue
        cocok = cocok_dengan_rekap(draf, rekap)
        if not cocok:
            hasil.append({
                "bulan": rekap.bulan,
                "cocok": False,
                "detail": (
                    f"Checksum atau angka berbeda: tersimpan {rekap.checksum[:16]}…, "
                    f"hasil hitung ulang {draf['checksum'][:16]}…."
                ),
            })
    return {"jumlah_diperiksa": db.query(RekapBulanan).count(), "temuan": hasil, "konsisten": not hasil}
