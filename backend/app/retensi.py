"""Retensi data pribadi P18.

Prinsip keselamatan:
- Pembersihan ini hanya membaca `orders`/`riwayat_status_order`/`pesan_kontak` dan menulis anonimisasi
  pada kolom pribadi `orders`, atau menghapus `pesan_kontak`.
- Tidak pernah menulis `penjualan`, `penjualan_item`, atau `rekap_bulanan`.
- Dry-run adalah bawaan. Penerapan memerlukan flag CLI --terapkan DAN dua konfirmasi konfigurasi
  (keputusan pemilik + hasil konsultasi) beserta referensi konsultasi.
- Masa simpan dihitung dari waktu transisi terakhir ke tahap akhir, bukan tanggal order dibuat.
  Pesanan tanpa waktu penyelesaian yang tercatat dilewati agar tidak terhapus terlalu dini.
"""
from __future__ import annotations

import calendar
import os
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app import log_aktivitas, penghapusan_data, waktu
from app.models import Order, PesanKontak, RiwayatStatusOrder
from app.status_order import DIKONFIRMASI, DITOLAK, DIBATALKAN, KEDALUWARSA, tahap_order

TAHAP_SELESAI = frozenset((DIKONFIRMASI, DITOLAK, DIBATALKAN, KEDALUWARSA))
AKSI_RETENSI = log_aktivitas.AKSI_HAPUS_DATA_PEMBELI


def bulan_retensi() -> int:
    """Baca RETENSI_BULAN (bawaan 12); batasi agar salah konfigurasi tidak jadi kebijakan ekstrem."""
    mentah = (os.getenv("RETENSI_BULAN") or "12").strip()
    try:
        nilai = int(mentah)
    except (TypeError, ValueError) as exc:
        raise ValueError("RETENSI_BULAN harus bilangan bulat antara 1 dan 120.") from exc
    if not 1 <= nilai <= 120:
        raise ValueError("RETENSI_BULAN harus bilangan bulat antara 1 dan 120.")
    return nilai


def kurangi_bulan(saat: datetime, jumlah: int) -> datetime:
    """Kurangi bulan kalender (bukan 30 hari), menjepit tanggal ke hari terakhir bulan tujuan."""
    indeks = saat.year * 12 + (saat.month - 1) - jumlah
    tahun, bulan0 = divmod(indeks, 12)
    bulan = bulan0 + 1
    hari = min(saat.day, calendar.monthrange(tahun, bulan)[1])
    return saat.replace(year=tahun, month=bulan, day=hari, microsecond=0)


def batas_retensi(*, sekarang: datetime | None = None, bulan: int | None = None) -> datetime:
    sekarang = waktu.sekarang_utc() if sekarang is None else sekarang
    bulan = bulan_retensi() if bulan is None else bulan
    if sekarang.tzinfo is not None:
        raise ValueError("Waktu retensi harus UTC naif sesuai penyimpanan database.")
    if not 1 <= bulan <= 120:
        raise ValueError("Masa simpan harus antara 1 dan 120 bulan.")
    return kurangi_bulan(sekarang, bulan)


def prasyarat_penerapan() -> tuple[bool, list[str]]:
    """Penerapan sungguhan dikunci sampai pemilik dan konsultan mengonfirmasi kebijakan.

    RETENSI_KEPUTUSAN_PEMILIK=true
    RETENSI_KONSULTAN_TERVERIFIKASI=true
    RETENSI_KONSULTAN_REFERENSI=<nomor/tanggal dokumen konsultasi, tanpa PII>
    """
    env = {k: (os.getenv(k) or "").strip() for k in (
        "RETENSI_KEPUTUSAN_PEMILIK", "RETENSI_KONSULTAN_TERVERIFIKASI", "RETENSI_KONSULTAN_REFERENSI"
    )}
    kurang = []
    if env["RETENSI_KEPUTUSAN_PEMILIK"].lower() not in ("1", "true", "ya", "yes"):
        kurang.append("keputusan masa simpan pemilik belum dikonfirmasi (RETENSI_KEPUTUSAN_PEMILIK)")
    if env["RETENSI_KONSULTAN_TERVERIFIKASI"].lower() not in ("1", "true", "ya", "yes"):
        kurang.append("konfirmasi konsultan belum diverifikasi (RETENSI_KONSULTAN_TERVERIFIKASI)")
    if not env["RETENSI_KONSULTAN_REFERENSI"]:
        kurang.append("referensi hasil konsultasi belum diisi (RETENSI_KONSULTAN_REFERENSI)")
    return not kurang, kurang


def _waktu_selesai(db: Session, orders: list[Order]) -> tuple[dict[int, datetime], int]:
    """Ambil transisi terakhir sesuai tahap akhir setiap pesanan; jangan mengarang tanggal untuk riwayat pra-P2."""
    if not orders:
        return {}, 0
    ids = [o.id for o in orders]
    tahap_per_id = {o.id: tahap_order(o.status_konfirmasi, o.status_pembayaran) for o in orders}
    riwayat = (
        db.query(RiwayatStatusOrder)
        .filter(RiwayatStatusOrder.nomor_order.in_(ids))
        .order_by(RiwayatStatusOrder.id.asc())
        .all()
    )
    terakhir: dict[int, RiwayatStatusOrder] = {}
    for row in riwayat:
        terakhir[row.nomor_order] = row
    selesai: dict[int, datetime] = {}
    tanpa = 0
    for order in orders:
        tahap = tahap_per_id[order.id]
        row = terakhir.get(order.id)
        if tahap not in TAHAP_SELESAI or row is None or row.ke_tahap != tahap or row.waktu is None:
            tanpa += 1
            continue
        # Riwayat sebelum tanggal order bisa berasal dari penggunaan ulang nomor ID sebelum restart database.
        if order.tanggal is not None and row.waktu < order.tanggal:
            tanpa += 1
            continue
        selesai[order.id] = row.waktu
    return selesai, tanpa


def _order_perlu_anonimisasi(order: Order) -> bool:
    return any((
        order.nama_pembeli != penghapusan_data.NAMA_ANONIM,
        bool(order.no_telepon), bool(order.kecamatan), bool(order.kode_pos),
        bool(order.nama_jalan), bool(order.detail_lainnya),
    ))


def draf_anonimisasi_pesanan_lama(
    db: Session, *, sekarang: datetime | None = None, bulan: int | None = None,
) -> dict[str, Any]:
    bulan = bulan_retensi() if bulan is None else bulan
    cutoff = batas_retensi(sekarang=sekarang, bulan=bulan)
    orders = db.query(Order).order_by(Order.id.asc()).all()
    orders_selesai = [o for o in orders if tahap_order(o.status_konfirmasi, o.status_pembayaran) in TAHAP_SELESAI]
    waktu_selesai, tanpa_waktu = _waktu_selesai(db, orders_selesai)
    memenuhi = [o for o in orders_selesai if o.id in waktu_selesai and waktu_selesai[o.id] < cutoff]
    perlu = [o for o in memenuhi if _order_perlu_anonimisasi(o)]
    # Hitung pesan terkait berdasarkan nomor yang ada sekarang. Tidak menampilkan nomor atau isi pesan.
    pesan_ids: set[int] = set()
    for order in perlu:
        pratinjau = penghapusan_data.buat_pratinjau(db, nomor_order=order.id)
        pesan_ids.update(pratinjau.pesan_kontak)
    return {
        "mode": "simulasi",
        "retensi_bulan": bulan,
        "batas_utc": cutoff.isoformat(sep=" "),
        "pesanan_selesai": len(orders_selesai),
        "pesanan_memenuhi_batas": len(memenuhi),
        "pesanan_perlu_dianonimkan": len(perlu),
        "pesan_kontak_terkait": len(pesan_ids),
        "pesanan_tanpa_waktu_selesai_tercatat": tanpa_waktu,
    }


def anonimkan_pesanan_lama(
    db: Session, *, terapkan: bool = False, sekarang: datetime | None = None,
    bulan: int | None = None, oleh: str = "sistem",
) -> dict[str, Any]:
    """Anonimkan pesanan final yang melewati retensi. Default selalu dry-run."""
    if not terapkan:
        return draf_anonimisasi_pesanan_lama(db, sekarang=sekarang, bulan=bulan)
    boleh, kurang = prasyarat_penerapan()
    if not boleh:
        raise PermissionError("Penerapan retensi dikunci: " + "; ".join(kurang) + ".")
    draf = draf_anonimisasi_pesanan_lama(db, sekarang=sekarang, bulan=bulan)
    if draf["pesanan_perlu_dianonimkan"] == 0:
        return {**draf, "mode": "terapkan", "pesanan_dianonimkan": 0, "pesan_kontak_dianonimkan": 0}

    now_cutoff = datetime.fromisoformat(draf["batas_utc"])
    # Ambil ulang kandidat setelah draf, dengan batas yang sama, dan proses satu per satu memakai transaksi/P17 audit.
    semua = db.query(Order).order_by(Order.id.asc()).all()
    selesai_map, _ = _waktu_selesai(db, [o for o in semua if tahap_order(o.status_konfirmasi, o.status_pembayaran) in TAHAP_SELESAI])
    ids = [o.id for o in semua if o.id in selesai_map and selesai_map[o.id] < now_cutoff and _order_perlu_anonimisasi(o)]
    berhasil = pesan_dibersihkan = 0
    for order_id in ids:
        pratinjau = penghapusan_data.buat_pratinjau(db, nomor_order=order_id)
        if not pratinjau.nomor_order:
            continue
        hasil = penghapusan_data.anonimisasi(
            db,
            oleh=oleh,
            alasan="retensi_berakhir",
            nomor_order=order_id,
            target_order_ids=pratinjau.nomor_order,
            target_pesan_ids=pratinjau.pesan_kontak,
        )
        berhasil += int(hasil.get("jumlah_pesanan", 0))
        pesan_dibersihkan += int(hasil.get("jumlah_pesan_kontak", 0))
    return {
        **draf,
        "mode": "terapkan",
        "pesanan_dianonimkan": berhasil,
        "pesan_kontak_dianonimkan": pesan_dibersihkan,
    }


def draf_hapus_pesan_kontak_lama(
    db: Session, *, sekarang: datetime | None = None, bulan: int | None = None,
) -> dict[str, Any]:
    bulan = bulan_retensi() if bulan is None else bulan
    cutoff = batas_retensi(sekarang=sekarang, bulan=bulan)
    jumlah = db.query(PesanKontak).filter(PesanKontak.tanggal.isnot(None), PesanKontak.tanggal < cutoff).count()
    tanpa_tanggal = db.query(PesanKontak).filter(PesanKontak.tanggal.is_(None)).count()
    return {
        "mode": "simulasi",
        "retensi_bulan": bulan,
        "batas_utc": cutoff.isoformat(sep=" "),
        "pesan_kontak_memenuhi_batas": jumlah,
        "pesan_kontak_tanpa_tanggal": tanpa_tanggal,
    }


def hapus_pesan_kontak_lama(
    db: Session, *, terapkan: bool = False, sekarang: datetime | None = None,
    bulan: int | None = None, oleh: str = "sistem",
) -> dict[str, Any]:
    """Hapus pesan kontak lama. Default dry-run; log hanya jumlah."""
    if not terapkan:
        return draf_hapus_pesan_kontak_lama(db, sekarang=sekarang, bulan=bulan)
    boleh, kurang = prasyarat_penerapan()
    if not boleh:
        raise PermissionError("Penerapan retensi dikunci: " + "; ".join(kurang) + ".")
    draf = draf_hapus_pesan_kontak_lama(db, sekarang=sekarang, bulan=bulan)
    jumlah = draf["pesan_kontak_memenuhi_batas"]
    if jumlah:
        cutoff = datetime.fromisoformat(draf["batas_utc"])
        query = db.query(PesanKontak).filter(PesanKontak.tanggal.isnot(None), PesanKontak.tanggal < cutoff)
        # Kunci baris sebelum hapus; transaksi ini tidak menyentuh tabel pesanan atau buku.
        query.with_for_update().all()
        query.delete(synchronize_session=False)
        log_aktivitas.catat(
            db, oleh, AKSI_RETENSI,
            "retensi:pesan_kontak",
            f"Retensi otomatis: {jumlah} pesan kontak dihapus; masa simpan {draf['retensi_bulan']} bulan.",
            saat=waktu.sekarang_utc(),
        )
        db.commit()
    return {**draf, "mode": "terapkan", "pesan_kontak_dihapus": jumlah}


def pratinjau_penghapusan_tercatat(db: Session) -> dict[str, int]:
    """Hitung dampak replay audit P17 tanpa menulis perubahan atau menyalin PII."""
    import json
    from app.models import PenghapusanData

    audits = db.query(PenghapusanData).order_by(PenghapusanData.id).all()
    order_ids: set[int] = set()
    pesan_ids: set[int] = set()
    for audit in audits:
        try:
            a = json.loads(audit.nomor_order_yang_terdampak or "[]")
            b = json.loads(audit.pesan_kontak_yang_terdampak or "[]")
            if isinstance(a, list):
                order_ids.update(x for x in a if isinstance(x, int))
            if isinstance(b, list):
                pesan_ids.update(x for x in b if isinstance(x, int))
        except (TypeError, ValueError):
            continue
    pesanan = db.query(Order).filter(Order.id.in_(order_ids)).all() if order_ids else []
    pesan = db.query(PesanKontak).filter(PesanKontak.id.in_(pesan_ids)).all() if pesan_ids else []
    return {
        "catatan_audit": len(audits),
        "pesanan_perlu_direplay": sum(1 for o in pesanan if _order_perlu_anonimisasi(o)),
        "pesan_kontak_perlu_direplay": sum(1 for p in pesan if p.nama != penghapusan_data.NAMA_KONTAK_ANONIM or p.kontak != penghapusan_data.KONTAK_ANONIM or p.pesan != penghapusan_data.PESAN_ANONIM or p.subjek is not None),
    }


def retensi_bulanan(db: Session, *, terapkan: bool = False, sekarang: datetime | None = None, bulan: int | None = None) -> dict[str, Any]:
    """Gabungkan dua pekerjaan retensi; timer systemd memanggil default simulasi."""
    hasil_order = anonimkan_pesanan_lama(db, terapkan=terapkan, sekarang=sekarang, bulan=bulan)
    hasil_pesan = hapus_pesan_kontak_lama(db, terapkan=terapkan, sekarang=sekarang, bulan=bulan)
    return {"pesanan": hasil_order, "pesan_kontak": hasil_pesan, "mode": "terapkan" if terapkan else "simulasi"}
