"""Anonimisasi data pembeli tanpa menghapus pesanan atau menyentuh buku penjualan (P17).

Audit menyimpan kode alasan dan daftar nomor pesanan saja; nomor telepon, nama, alamat, dan teks pesan
sengaja tidak disalin ke catatan audit. Catatan audit dapat dipakai untuk menerapkan ulang anonimisasi setelah
pemulihan cadangan yang lebih lama.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app import log_aktivitas, waktu
from app.models import Order, PesanKontak, PenghapusanData

NAMA_ANONIM = "Pembeli (anonim)"
PESAN_ANONIM = "Isi pesan dihapus untuk privasi."
NAMA_KONTAK_ANONIM = "Dianonimkan"
KONTAK_ANONIM = "Dihapus"


@dataclass(frozen=True)
class Pratinjau:
    nomor_order: list[int]
    pesan_kontak: list[int]
    jumlah_pesan_kontak: int
    telepon_cocok: list[str]

    @property
    def jumlah_pesanan(self) -> int:
        return len(self.nomor_order)


def normalkan_telepon(nilai: str | None) -> str | None:
    """Bentuk kanonis 62..., mengikuti format nomor yang diterima formulir pesanan/kontak."""
    angka = re.sub(r"\D", "", nilai or "")
    if angka.startswith("0"):
        angka = "62" + angka[1:]
    elif angka.startswith("8"):
        angka = "62" + angka
    if not re.fullmatch(r"628[1-9][0-9]{6,10}", angka):
        return None
    return angka


def varian_telepon(nilai: str | None) -> set[str]:
    kanonis = normalkan_telepon(nilai)
    if not kanonis:
        return set()
    return {kanonis, "+" + kanonis, "0" + kanonis[2:]}


def _pesanan_dengan_kriteria(db: Session, nomor_order: int | None, telepon: str | None, *, kunci: bool = False) -> list[Order]:
    q = db.query(Order)
    if nomor_order is not None:
        q = q.filter(Order.id == nomor_order)
    else:
        bentuk = varian_telepon(telepon)
        if not bentuk:
            return []
        q = q.filter(Order.no_telepon.in_(sorted(bentuk)))
    q = q.order_by(Order.id)
    if kunci:
        q = q.with_for_update()
    return q.all()


def _pesan_terkait(db: Session, telepon_telepon: set[str], *, kunci: bool = False) -> list[PesanKontak]:
    """Cari pesan berdasarkan nomor kanonis, termasuk format +62 812-... atau 0812... .

    Tabel pesan kontak usaha saat ini kecil; normalisasi dilakukan di Python agar tidak bergantung
    pada fungsi REGEXP_REPLACE yang berbeda antarversi MySQL/MariaDB. Baris yang cocok baru dikunci.
    """
    kanonis = {normalkan_telepon(n) for n in telepon_telepon}
    kanonis.discard(None)
    if not kanonis:
        return []
    kandidat = db.query(PesanKontak).order_by(PesanKontak.id).all()
    ids = [p.id for p in kandidat if normalkan_telepon(p.kontak) in kanonis]
    if not ids:
        return []
    q = db.query(PesanKontak).filter(PesanKontak.id.in_(ids)).order_by(PesanKontak.id)
    if kunci:
        q = q.with_for_update()
    return q.all()


def _telepon_dari_pesanan(pesanan: list[Order]) -> set[str]:
    hasil: set[str] = set()
    for order in pesanan:
        hasil.update(varian_telepon(order.no_telepon))
    return hasil


def buat_pratinjau(db: Session, *, nomor_order: int | None = None, telepon: str | None = None) -> Pratinjau:
    pesanan = _pesanan_dengan_kriteria(db, nomor_order, telepon)
    bentuk = varian_telepon(telepon) if telepon else _telepon_dari_pesanan(pesanan)
    pesan = _pesan_terkait(db, bentuk)
    pesan_aktif = [p for p in pesan if p.nama != NAMA_KONTAK_ANONIM or p.kontak != KONTAK_ANONIM or p.pesan != PESAN_ANONIM or p.subjek is not None]
    return Pratinjau(
        nomor_order=[p.id for p in pesanan],
        pesan_kontak=[p.id for p in pesan_aktif],
        jumlah_pesan_kontak=len(pesan_aktif),
        telepon_cocok=sorted(bentuk),
    )


def _anonimkan_order(order: Order) -> bool:
    berubah = any((
        order.nama_pembeli != NAMA_ANONIM,
        bool(order.no_telepon), bool(order.kecamatan), bool(order.kode_pos),
        bool(order.nama_jalan), bool(order.detail_lainnya),
    ))
    order.nama_pembeli = NAMA_ANONIM
    order.no_telepon = None
    # Kecamatan adalah lokasi yang lebih rinci daripada kota/provinsi; hapus demi minimisasi.
    order.kecamatan = None
    order.kode_pos = None
    order.nama_jalan = None
    order.detail_lainnya = None
    # `kota`, `provinsi`, nomor pesanan, tanggal, nilai, dan item dipertahankan untuk rekonsiliasi usaha.
    return berubah


def _anonimkan_pesan(pesan: PesanKontak) -> bool:
    berubah = any((
        pesan.nama != NAMA_KONTAK_ANONIM,
        pesan.kontak != KONTAK_ANONIM,
        pesan.subjek is not None,
        pesan.pesan != PESAN_ANONIM,
    ))
    pesan.nama = NAMA_KONTAK_ANONIM
    pesan.kontak = KONTAK_ANONIM
    pesan.subjek = None
    pesan.pesan = PESAN_ANONIM
    return berubah


def anonimisasi(
    db: Session,
    *,
    oleh: str,
    alasan: str,
    nomor_order: int | None = None,
    telepon: str | None = None,
    target_order_ids: list[int] | None = None,
    target_pesan_ids: list[int] | None = None,
) -> dict:
    """Kunci sasaran, cek ulang target hasil pratinjau, anonimkan dan catat sekali dalam transaksi yang sama."""
    pesanan = _pesanan_dengan_kriteria(db, nomor_order, telepon, kunci=True)
    ids = [p.id for p in pesanan]
    if target_order_ids is not None and sorted(set(target_order_ids)) != ids:
        raise ValueError("Daftar pesanan berubah sejak pratinjau. Muat ulang pratinjau sebelum melanjutkan.")
    if nomor_order is not None and not pesanan:
        raise LookupError("Nomor pesanan tidak ditemukan.")

    bentuk = varian_telepon(telepon) if telepon else _telepon_dari_pesanan(pesanan)
    pesan = _pesan_terkait(db, bentuk, kunci=True)
    pesan_aktif = [p for p in pesan if p.nama != NAMA_KONTAK_ANONIM or p.kontak != KONTAK_ANONIM or p.pesan != PESAN_ANONIM or p.subjek is not None]
    if target_pesan_ids is not None and sorted(set(target_pesan_ids)) != [p.id for p in pesan_aktif]:
        raise ValueError("Daftar pesan kontak berubah sejak pratinjau. Muat ulang pratinjau sebelum melanjutkan.")
    # Cari isi pesan terkait sebelum perubahan. Tidak menyalin data pribadi ke tabel audit atau log.
    jumlah_pesanan = sum(1 for p in pesanan if _anonimkan_order(p))
    jumlah_pesan = sum(1 for p in pesan_aktif if _anonimkan_pesan(p))

    if jumlah_pesanan == 0 and jumlah_pesan == 0:
        db.rollback()
        return {
            "jumlah_pesanan": 0,
            "jumlah_pesan_kontak": 0,
            "nomor_order": ids,
            "sudah_dianonimkan": True,
        }

    pesan_ids = [p.id for p in pesan_aktif]
    catatan = PenghapusanData(
        waktu=waktu.sekarang_utc(),
        oleh=oleh,
        alasan=alasan,
        nomor_order_yang_terdampak=json.dumps(ids, separators=(",", ":")),
        pesan_kontak_yang_terdampak=json.dumps(pesan_ids, separators=(",", ":")),
    )
    db.add(catatan)
    db.flush()
    log_aktivitas.catat(
        db,
        oleh,
        log_aktivitas.AKSI_HAPUS_DATA_PEMBELI,
        f"penghapusan_data:{catatan.id}",
        f"Anonimisasi: {jumlah_pesanan} pesanan dan {jumlah_pesan} pesan kontak; alasan={alasan}.",
        saat=waktu.sekarang_utc(),
    )
    db.commit()
    return {
        "jumlah_pesanan": jumlah_pesanan,
        "jumlah_pesan_kontak": jumlah_pesan,
        "nomor_order": ids,
        "sudah_dianonimkan": False,
        "id_penghapusan": catatan.id,
    }


def terapkan_penghapusan_tercatat(db: Session) -> dict:
    """Terapkan ulang catatan audit setelah pemulihan database lama; tidak membuat audit/log duplikat.

    Simpan/ekspor tabel `penghapusan_data` secara terpisah sebelum memulihkan dump yang lebih lama. Fungsi ini idempoten.
    """
    jumlah_order = jumlah_pesan = 0
    catatan = db.query(PenghapusanData).order_by(PenghapusanData.id).all()
    for audit in catatan:
        try:
            ids = json.loads(audit.nomor_order_yang_terdampak or "[]")
        except (TypeError, ValueError):
            continue
        if not isinstance(ids, list):
            ids = []
        pesanan = db.query(Order).filter(Order.id.in_(ids)).order_by(Order.id).all() if ids else []
        # Gunakan ID pesan yang ikut dicatat. Menyimpan ID (bukan telepon/isi) membuat replay dapat membersihkan
        # pesan kontak walaupun pesanan dan pesan berasal dari hasil restore yang terpisah.
        try:
            pesan_ids = json.loads(audit.pesan_kontak_yang_terdampak or "[]")
        except (TypeError, ValueError):
            pesan_ids = []
        if not isinstance(pesan_ids, list):
            pesan_ids = []
        pesan = db.query(PesanKontak).filter(PesanKontak.id.in_(pesan_ids)).order_by(PesanKontak.id).all() if pesan_ids else []
        jumlah_order += sum(1 for p in pesanan if _anonimkan_order(p))
        jumlah_pesan += sum(1 for p in pesan if _anonimkan_pesan(p))
    db.commit()
    return {"catatan": len(catatan), "pesanan_dianonimkan": jumlah_order, "pesan_kontak_dianonimkan": jumlah_pesan}
