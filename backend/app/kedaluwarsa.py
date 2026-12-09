import logging
import math
import os
from datetime import datetime, timedelta
from typing import NamedTuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app import mutasi_stok, riwayat, waktu
from app.database import SessionLocal
from app.models import Order, RiwayatStatusOrder
from app.status_order import KEDALUWARSA, MENUNGGU_ALAMAT, MENUNGGU_PEMBAYARAN, tahap_order

logger = logging.getLogger(__name__)

def _jam_kedaluwarsa() -> float:
    return _baca_jam("ORDER_KEDALUWARSA_JAM", 24.0)

# Pesanan yang alamatnya sudah disetujui tetapi belum dibayar (tahap `menunggu_pembayaran`) menahan stok. Batasnya terpisah
# dari ORDER_KEDALUWARSA_JAM (yang hanya untuk tahap `menunggu_alamat`) dan dihitung sejak ALAMAT DISETUJUI, bukan sejak
# pesanan dibuat. Pengingat WhatsApp untuk admin muncul lebih dulu, setelah ORDER_PENGINGAT_PEMBAYARAN_JAM.
JAM_KEDALUWARSA_PEMBAYARAN_BAWAAN = 48.0
JAM_PENGINGAT_PEMBAYARAN_BAWAAN = 24.0


def _baca_jam(nama: str, bawaan: float) -> float:
    """Baca pengaturan jam dari lingkungan. Kosong, bukan angka, nol, negatif, NaN, atau tak terhingga -> `bawaan`.

    Nilai nol atau negatif sengaja ditolak: batas 0 akan mengedaluwarsakan SEMUA pesanan yang menunggu pembayaran pada
    putaran berikutnya (10 menit), dan NaN/inf membuat perhitungan batas gagal tiap putaran. Salah ketik di .env tidak boleh
    berakibat pesanan pembeli dibatalkan massal, jadi nilai yang tidak masuk akal dicatat di log lalu diganti bawaannya.
    """
    mentah = os.getenv(nama, "")
    if not mentah.strip():
        return bawaan
    try:
        nilai = float(mentah)
    except ValueError:
        nilai = float("nan")
    if not math.isfinite(nilai) or nilai <= 0:
        logger.warning("%s=%r tidak valid (harus angka lebih dari 0); dipakai nilai bawaan %s jam", nama, mentah, bawaan)
        return bawaan
    return nilai


def jam_kedaluwarsa_pembayaran() -> float:
    return _baca_jam("ORDER_KEDALUWARSA_PEMBAYARAN_JAM", JAM_KEDALUWARSA_PEMBAYARAN_BAWAAN)


def jam_pengingat_pembayaran() -> float:
    return _baca_jam("ORDER_PENGINGAT_PEMBAYARAN_JAM", JAM_PENGINGAT_PEMBAYARAN_BAWAAN)


def batalkan_order_kedaluwarsa(jam: float | None = None) -> int:
    jam = _jam_kedaluwarsa() if jam is None else jam
    # Lewat modul `waktu` (bukan datetime.now langsung) supaya tes bisa membekukan waktu; hasilnya UTC naif tanpa mikrodetik.
    batas = waktu.sekarang_utc() - timedelta(hours=jam)
    dibatalkan = 0

    with SessionLocal() as db:
        ids = [
            order_id
            for (order_id,) in db.query(Order.id)
            .filter(Order.status_konfirmasi == "menunggu", Order.tanggal < batas)
            .all()
        ]
        for order_id in ids:
            order = db.query(Order).filter(Order.id == order_id).with_for_update().first()
            if order is None or order.status_konfirmasi != "menunggu":
                db.rollback()
                continue

            dari_tahap = tahap_order(order.status_konfirmasi, order.status_pembayaran)
            jumlah_per_varian = {}
            for item in order.items:
                jumlah_per_varian[item.produk_varian_id] = jumlah_per_varian.get(item.produk_varian_id, 0) + int(item.jumlah)
            for varian_id, jumlah in sorted(jumlah_per_varian.items()):
                mutasi_stok.ubah_stok(
                    db, varian_id, jumlah, "pesanan_kedaluwarsa",
                    rujukan_jenis="pesanan", rujukan_id=order.id, oleh=riwayat.OLEH_SISTEM,
                )

            order.status_konfirmasi = "kedaluwarsa"
            # Tindakan otomatis: oleh = "sistem". Satu baris per pesanan, di transaksi yang sama dengan perubahannya; pesanan
            # yang sudah diproses eksekusi lain terlewati oleh pemeriksaan status di atas, jadi tidak ada baris ganda.
            riwayat.catat_status(db, order.id, dari_tahap, KEDALUWARSA, riwayat.OLEH_SISTEM)
            db.commit()
            dibatalkan += 1

    return dibatalkan

class MenungguPembayaran(NamedTuple):
    """Satu pesanan yang alamatnya sudah disetujui tetapi pembayarannya belum diverifikasi (tahap `menunggu_pembayaran`).

    `disetujui_pada` (UTC naif) diambil dari `riwayat_status_order`; None = TIDAK TERCATAT (pesanan yang sudah disetujui
    sebelum riwayat dipasang di P2). Pesanan semacam itu tidak pernah dikedaluwarsakan otomatis, hanya ditandai untuk
    ditinjau admin.
    """

    id: int
    dibuat_pada: datetime
    disetujui_pada: datetime | None


def daftar_menunggu_pembayaran(db: Session) -> list[MenungguPembayaran]:
    """Seluruh pesanan tahap `menunggu_pembayaran` beserta waktu alamat disetujui (bila tercatat), urut nomor pesanan.

    Waktu persetujuan dibaca dari baris riwayat `menunggu_alamat -> menunggu_pembayaran`. Alasan memakai riwayat (bukan
    kolom baru di `orders`): kejadiannya sudah dicatat di sana oleh P2, di transaksi yang sama dengan persetujuannya dan
    tidak bisa diubah, sehingga tidak ada dua sumber kebenaran yang bisa berselisih dan tidak perlu migrasi.

    Baris riwayat yang waktunya SEBELUM pesanannya dibuat dianggap bukan milik pesanan ini (mis. nomor pesanan yang dipakai
    ulang oleh MySQL lama setelah restart) dan diabaikan: lebih aman memperlakukannya sebagai "tidak tercatat" daripada
    mengedaluwarsakan pesanan pembeli dengan waktu milik pesanan lain.
    """
    pesanan = (
        db.query(Order.id, Order.tanggal)
        .filter(Order.status_konfirmasi == "dikonfirmasi", Order.status_pembayaran == "menunggu")
        .order_by(Order.id)
        .all()
    )
    if not pesanan:
        return []
    disetujui = dict(
        db.query(RiwayatStatusOrder.nomor_order, func.max(RiwayatStatusOrder.waktu))
        .filter(
            RiwayatStatusOrder.nomor_order.in_([n for n, _ in pesanan]),
            RiwayatStatusOrder.dari_tahap == MENUNGGU_ALAMAT,
            RiwayatStatusOrder.ke_tahap == MENUNGGU_PEMBAYARAN,
        )
        .group_by(RiwayatStatusOrder.nomor_order)
        .all()
    )
    hasil = []
    for nomor, dibuat in pesanan:
        saat = disetujui.get(nomor)
        if saat is not None and dibuat is not None and saat < dibuat:
            saat = None
        hasil.append(MenungguPembayaran(nomor, dibuat, saat))
    return hasil


def pesanan_perlu_diingatkan(db: Session, jam: float | None = None) -> list[MenungguPembayaran]:
    """Pesanan menunggu pembayaran yang sudah LEBIH DARI `jam` jam (bawaan ORDER_PENGINGAT_PEMBAYARAN_JAM) sejak alamat
    disetujui, yang terlama lebih dulu.

    Pesanan tanpa catatan persetujuan memakai waktu pesanan dibuat sebagai acuan: waktu menunggu sejak persetujuan tidak
    mungkin lebih lama daripada sejak dibuat, jadi pesanan yang dibuat kurang dari `jam` jam lalu pasti belum waktunya,
    dan sisanya ikut daftar sebagai "perlu ditinjau" (`disetujui_pada` None).
    """
    jam = jam_pengingat_pembayaran() if jam is None else jam
    batas = waktu.sekarang_utc() - timedelta(hours=jam)

    def acuan(m: MenungguPembayaran) -> datetime:
        return m.disetujui_pada if m.disetujui_pada is not None else m.dibuat_pada

    terlewat = [m for m in daftar_menunggu_pembayaran(db) if acuan(m) is not None and acuan(m) < batas]
    return sorted(terlewat, key=lambda m: (acuan(m), m.id))


def batalkan_pembayaran_kedaluwarsa(jam: float | None = None) -> int:
    """Kedaluwarsakan pesanan yang LEBIH DARI `jam` jam (bawaan ORDER_KEDALUWARSA_PEMBAYARAN_JAM) menunggu pembayaran sejak
    alamatnya disetujui. Mengembalikan jumlah pesanan yang dikedaluwarsakan.

    Batasnya tegas: tepat `jam` jam masih berlaku, satu detik lewat sudah kedaluwarsa (sama dengan tahap menunggu alamat).
    Per pesanan, satu transaksi: pesanan dikunci (`SELECT ... FOR UPDATE`), tahapnya DIPERIKSA ULANG setelah terkunci,
    varian dikunci berurut id lalu stoknya ditambah, status menjadi `kedaluwarsa`, dan satu baris riwayat
    (`menunggu_pembayaran -> kedaluwarsa`, oleh `sistem`) ditulis. Dengan begitu dua proses timer/CLI yang berjalan
    bersamaan, atau proses yang berpapasan dengan admin yang sedang memverifikasi pembayaran, tidak pernah mengembalikan
    stok dua kali: yang kalah berebut kunci melihat status sudah berubah lalu melewatinya. Pesanan
    yang pembayarannya sudah diverifikasi, ditolak, atau yang tahapnya sudah lain TIDAK disentuh. Pesanan tanpa catatan
    persetujuan alamat tidak dikedaluwarsakan (lihat `MenungguPembayaran`). Aman dipanggil berulang: panggilan kedua
    tidak menemukan apa-apa.
    """
    jam = jam_kedaluwarsa_pembayaran() if jam is None else jam
    batas = waktu.sekarang_utc() - timedelta(hours=jam)
    dikedaluwarsakan = 0

    with SessionLocal() as db:
        ids = [m.id for m in daftar_menunggu_pembayaran(db) if m.disetujui_pada is not None and m.disetujui_pada < batas]
        db.rollback()  # akhiri transaksi pembacaan: pembacaan terkunci di bawah harus melihat keadaan terbaru
        for order_id in ids:
            try:
                order = db.query(Order).populate_existing().filter(Order.id == order_id).with_for_update().first()
                if order is None or order.status_konfirmasi != "dikonfirmasi" or order.status_pembayaran != "menunggu":
                    db.rollback()  # sudah dibayar, ditolak, dibatalkan, dikedaluwarsakan eksekusi lain, atau dihapus
                    continue

                dari_tahap = tahap_order(order.status_konfirmasi, order.status_pembayaran)
                jumlah_per_varian = {}
                for item in order.items:
                    jumlah_per_varian[item.produk_varian_id] = jumlah_per_varian.get(item.produk_varian_id, 0) + int(item.jumlah)
                for varian_id, jumlah in sorted(jumlah_per_varian.items()):
                    mutasi_stok.ubah_stok(
                        db, varian_id, jumlah, "pesanan_kedaluwarsa",
                        rujukan_jenis="pesanan", rujukan_id=order.id, oleh=riwayat.OLEH_SISTEM,
                    )

                order.status_konfirmasi = KEDALUWARSA
                riwayat.catat_status(db, order.id, dari_tahap, KEDALUWARSA, riwayat.OLEH_SISTEM)
                db.commit()
                dikedaluwarsakan += 1
            except Exception:
                # Satu pesanan gagal (mis. deadlock): transaksinya batal utuh (stok tidak berubah), pesanan lain tetap diproses,
                # dan pesanan ini dicoba lagi pada putaran berikutnya.
                db.rollback()
                logger.exception("Gagal mengedaluwarsakan pesanan #%s yang menunggu pembayaran; dicoba lagi putaran berikutnya", order_id)

    return dikedaluwarsakan


def proses_kedaluwarsa() -> tuple[dict[str, int], list[str]]:
    """Jalankan satu putaran kedaluwarsa; dipanggil sekali oleh perintah CLI/systemd.

    Dua tahap tetap terpisah agar kegagalan pada tahap alamat tidak menahan tahap pembayaran, atau sebaliknya.
    Nama tahap gagal dikembalikan supaya service systemd dapat berstatus gagal dan terlihat di journal.
    """
    hasil: dict[str, int] = {}
    tahap_gagal: list[str] = []
    tahapan = (
        ("alamat", batalkan_order_kedaluwarsa, "Gagal membatalkan order kedaluwarsa"),
        ("pembayaran", batalkan_pembayaran_kedaluwarsa, "Gagal mengedaluwarsakan order yang menunggu pembayaran"),
    )
    for nama, fungsi, pesan_galat in tahapan:
        try:
            jumlah = fungsi()
            hasil[nama] = jumlah
            if jumlah:
                logger.info("%s order tahap %s kedaluwarsa, stok dikembalikan", jumlah, nama)
        except Exception:
            tahap_gagal.append(nama)
            logger.exception(pesan_galat)
    return hasil, tahap_gagal
