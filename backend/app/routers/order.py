import hmac
import logging
import os
import re
from datetime import timedelta
from urllib.parse import quote
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from sqlalchemy import and_, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app import buku_penjualan, kedaluwarsa, riwayat, log_aktivitas, waktu, mutasi_stok
from app.captcha import wajib_captcha
from app.deps import butuh_pemilik, get_db, get_current_user, get_current_customer
from app.models import KontenSitus, ProdukVarian, Order, OrderItem, Pelanggan
from app.rate_limit import batasi_cek, batasi_cek_telepon, batasi_lacak, batasi_order
from app.schemas import (
    INT_MAX, OrderBatalkanPenjualan, OrderCreate, OrderCreateResponse, OrderHapusMassal, OrderKonfirmasiUpdate, OrderPembayaranUpdate,
    OrderResponse, OrderRingkasanResponse, OrderCekRequest, OrderCekResponse, OrderCekItemResponse,
    PengingatPembayaranItem, PengingatPembayaranResponse,
)
from app.security import buat_token_lacak, token_lacak_cocok
from app.status_order import DIBATALKAN, DIKONFIRMASI, DITOLAK, KEDALUWARSA, MENUNGGU_ALAMAT, MENUNGGU_PEMBAYARAN, tahap_order

router = APIRouter(prefix="/order", tags=["Order"])

logger = logging.getLogger(__name__)

# Pesanan yang sudah batal (stok dikembalikan): tidak perlu tautan WhatsApp lagi.
STATUS_BATAL = ("ditolak", "kedaluwarsa", "dibatalkan")


def _ubah_stok_order(db: Session, order: Order, jenis: str, oleh: str) -> None:
    """Ubah stok untuk seluruh item pesanan, dikelompokkan dan dikunci berdasarkan id varian."""
    jumlah_per_varian: dict[int, int] = {}
    for item in order.items:
        jumlah_per_varian[item.produk_varian_id] = jumlah_per_varian.get(item.produk_varian_id, 0) + int(item.jumlah)
    for varian_id, jumlah in sorted(jumlah_per_varian.items()):
        mutasi_stok.ubah_stok(
            db, varian_id, jumlah, jenis,
            rujukan_jenis="pesanan", rujukan_id=order.id, oleh=oleh,
        )


def _normalisasi_wa(nomor: str | None) -> str | None:
    angka = re.sub(r"\D", "", nomor or "")
    if angka.startswith("0"):
        angka = "62" + angka[1:]
    elif angka.startswith("8"):
        angka = "62" + angka
    if not re.fullmatch(r"62\d{8,13}", angka):
        return None
    return angka

def _telepon_kanonik(nomor: str | None) -> str | None:
    """Samakan 08..., 628..., dan +628... tanpa mengubah data lama di database."""
    angka = re.sub(r"[ -]", "", (nomor or "").strip())
    if not re.fullmatch(r"(\+62|62|0)8[1-9][0-9]{6,10}", angka):
        return None
    if angka.startswith("+62"):
        return angka[3:]
    if angka.startswith("62"):
        return angka[2:]
    return angka[1:]


def _varian_awalan_telepon(kanonik: str) -> tuple[str, str, str]:
    return (f"0{kanonik}", f"62{kanonik}", f"+62{kanonik}")


def _telepon_sama(pertama: str | None, kedua: str) -> bool:
    # Nomor kanonik panjangnya paling banyak 12 digit; padding menyamakan panjang perbandingan,
    # termasuk saat nomor pada pesanan sudah dianonimkan (None).
    return hmac.compare_digest((pertama or "").ljust(12, "\0"), kedua.ljust(12, "\0"))


def _item_cek_response(item: OrderItem) -> OrderCekItemResponse:
    """Salin satu baris pesanan tanpa membuka data pribadi pembeli."""
    varian = item.varian
    produk = varian.produk if varian else None
    return OrderCekItemResponse(
        nama_produk=produk.nama if produk else "Produk tidak tersedia",
        berat=varian.berat if varian else None,
        jumlah=item.jumlah,
        harga_saat_itu=item.harga_saat_itu,
    )


def _nomor_wa_admin(db: Session | None = None) -> str | None:
    """Nomor tujuan chat WhatsApp pesanan. ADMIN_WA_NUMBER di .env menang; bila kosong dipakai nomor WhatsApp
    yang diisi admin di Konten Halaman > Umum > Kontak & alamat (nomor yang sama dengan yang tampil di situs)."""
    nomor = _normalisasi_wa(os.getenv("ADMIN_WA_NUMBER", ""))
    if nomor or db is None:
        return nomor
    kontak = db.query(KontenSitus).filter(KontenSitus.halaman == "umum", KontenSitus.bagian == "kontak").first()
    return _normalisasi_wa((kontak.data or {}).get("whatsapp")) if kontak else None


def _format_rupiah(angka: int) -> str:
    return f"Rp{angka:,.0f}".replace(",", ".")


def _buat_pesan_wa(order: Order) -> str:
    kirim, akhir = order.metode == "kirim", order.status_konfirmasi == "dikonfirmasi"
    judul = "KONFIRMASI AKHIR" if akhir else "KONFIRMASI ALAMAT" if kirim else "KONFIRMASI PENGAMBILAN"
    barang = "\n\n".join(
        f"{n}. {i.varian.produk.nama} · {i.varian.berat:g} kg\n   {i.jumlah} kemasan × {_format_rupiah(i.harga_saat_itu)}\n   Harga: {_format_rupiah(i.harga_saat_itu * i.jumlah)}"
        for n, i in enumerate(order.items, 1)
    )
    if akhir:
        ongkir, total = _format_rupiah(order.ongkir), _format_rupiah(order.total + order.ongkir)
    else:
        ongkir = "Berbayar" if kirim else "Ambil sendiri"
        total = _format_rupiah(order.total) + (" + biaya pengiriman" if kirim else "")
    alamat = ""
    if kirim and not akhir:
        jalan = ", ".join(b for b in [order.nama_jalan, order.kecamatan, order.kota, order.provinsi, order.kode_pos] if b)
        petunjuk = f"\nPetunjuk lokasi:\n{order.detail_lainnya}\n" if order.detail_lainnya else ""
        alamat = f"📍 ALAMAT PENGIRIMAN\n{jalan}\n{petunjuk}\n"
    if akhir:
        penutup = f"Mohon informasi mengenai metode pembayaran untuk total {total}."
    elif kirim:
        penutup = "Mohon konfirmasi apakah alamat tersebut sudah benar sebelum pesanan saya diproses."
    else:
        penutup = "Mohon konfirmasi bahwa pesanan saya bisa diambil."
    sudah = "✅ Alamat pengiriman sudah dikonfirmasi.\n\n" if akhir and kirim else ""
    return (
        f"Halo Admin,\n\nSaya ingin melakukan {judul} untuk pesanan #{order.id}.\n\n{sudah}"
        f"📦 DATA PEMESAN\nNama: {order.nama_pembeli}\nNomor: {order.no_telepon}\n\n"
        f"🛒 DETAIL PESANAN\n{barang}\n\n"
        f"💰 RINCIAN PEMBAYARAN\nSubtotal produk: {_format_rupiah(order.total)}\nPengiriman: {ongkir}\nTotal: {total}\n\n"
        f"{alamat}{penutup}\n\nTerima kasih."
    )


def _wa_link(order: Order, db: Session | None = None) -> str | None:
    nomor = _nomor_wa_admin(db)
    if not nomor:
        logger.warning("Nomor WhatsApp admin kosong/tidak valid (ADMIN_WA_NUMBER di .env atau Kontak & alamat di panel admin), link WhatsApp tidak dibuat")
        return None
    return f"https://wa.me/{nomor}?text={quote(_buat_pesan_wa(order))}"


_HARI = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu")
_BULAN = ("Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember")


def _format_waktu_wib(waktu_utc_naif) -> str:
    """UTC naif -> teks WIB untuk pembeli, mis. 'Senin, 23 November 2026 pukul 14.30 WIB'."""
    w = waktu.ke_wib(waktu_utc_naif)
    return f"{_HARI[w.weekday()]}, {w.day} {_BULAN[w.month - 1]} {w.year} pukul {w:%H.%M} WIB"


def _buat_pesan_pengingat(order: Order, batas_bayar) -> str:
    """Teks pengingat pembayaran untuk dikirim admin ke pembeli lewat WhatsApp. `batas_bayar` (UTC naif) None atau sudah lewat
    = kalimat batas waktu dihilangkan (pesanan tanpa catatan persetujuan tidak punya batas yang pasti)."""
    kalimat_batas = ""
    if batas_bayar is not None and batas_bayar > waktu.sekarang_utc():
        kalimat_batas = (
            f" Pesanan akan dibatalkan otomatis dan stoknya dilepas bila belum dibayar sampai {_format_waktu_wib(batas_bayar)}."
        )
    return (
        f"Halo {order.nama_pembeli}, kami dari Sumberejo Organik. "
        f"Pesanan #{order.id} Anda (total {_format_rupiah(order.total + order.ongkir)}) masih menunggu pembayaran. "
        f"Mohon selesaikan pembayaran dan kirim bukti transfer lewat WhatsApp ini.{kalimat_batas} "
        "Bila Anda tidak jadi memesan, balas pesan ini agar stoknya bisa kami lepas. Terima kasih."
    )


# Nilai `tahap` yang boleh diminta di daftar pesanan: keenam tahap dari `tahap_order`.
TahapDaftar = Literal["menunggu_alamat", "menunggu_pembayaran", "dikonfirmasi", "ditolak", "dibatalkan", "kedaluwarsa"]
_MAKS_ANGKA_NOMOR_PESANAN = 10  # nomor pesanan lebih panjang dari ini pasti bukan nomor pesanan (mencegah angka raksasa ke SQL)


def _kondisi_tahap(tahap: str):
    """Padanan SQL dari `tahap_order` (app/status_order.py) untuk satu nilai `tahap`.

    Mengikuti TAB di halaman Pesanan admin: "dibatalkan" juga memuat pesanan yang ditolak admin (alamat atau pembayaran),
    seperti `tabOrder` di frontend. Nilai "ditolak" sendiri tetap bisa diminta. Nilai status yang tidak dikenal jatuh ke
    menunggu_alamat / menunggu_pembayaran persis seperti `tahap_order`. tests/test_order_halaman.py menguji kesamaannya
    untuk semua kombinasi status, jadi bila `tahap_order` berubah, tes itu yang akan memberi tahu.
    """
    kk, kp = Order.status_konfirmasi, Order.status_pembayaran
    ditolak = or_(kk == DITOLAK, and_(kk == DIKONFIRMASI, kp == DITOLAK))
    if tahap == DITOLAK:
        return ditolak
    if tahap == DIBATALKAN:
        return or_(kk == DIBATALKAN, ditolak)
    if tahap == KEDALUWARSA:
        return kk == KEDALUWARSA
    if tahap == DIKONFIRMASI:
        return and_(kk == DIKONFIRMASI, kp == DIKONFIRMASI)
    if tahap == MENUNGGU_PEMBAYARAN:
        return and_(kk == DIKONFIRMASI, kp.notin_((DIKONFIRMASI, DITOLAK)))
    return kk.notin_((DITOLAK, DIBATALKAN, KEDALUWARSA, DIKONFIRMASI))  # MENUNGGU_ALAMAT


def _kondisi_cari(cari: str):
    """Pencarian di halaman Pesanan, sama dengan aturan yang dulu dijalankan di browser (order.jsx).

    Cocok bila: nomor pesanan sama persis dengan teks (boleh diawali #), ATAU nama pembeli memuat teks (huruf besar/kecil
    tidak dibedakan), ATAU nomor telepon (hanya angkanya) memuat angka-angka dari teks. Mengembalikan None bila teks kosong.
    """
    kata = cari.strip().lower()
    if not kata:
        return None
    syarat = [Order.nama_pembeli.icontains(kata, autoescape=True)]  # % dan _ dianggap huruf biasa, bukan wildcard
    kandidat_id = kata[1:] if kata.startswith("#") else kata
    if (kandidat_id.isascii() and kandidat_id.isdigit() and len(kandidat_id) <= _MAKS_ANGKA_NOMOR_PESANAN
            and str(int(kandidat_id)) == kandidat_id):  # "007" bukan nomor pesanan 7
        syarat.append(Order.id == int(kandidat_id))
    angka = "".join(ch for ch in kata if ch in "0123456789")
    if angka:
        telepon_angka = Order.no_telepon
        for tanda in ("+", " ", "-", "(", ")", "."):
            telepon_angka = func.replace(telepon_angka, tanda, "")
        syarat.append(telepon_angka.contains(angka, autoescape=True))
    return or_(*syarat)


@router.get("", response_model=list[OrderResponse])
def list_orders(
    response: Response,
    tahap: list[TahapDaftar] | None = Query(
        None,
        description='Hanya pesanan di tahap ini; boleh diulang untuk menggabungkan beberapa tahap. Mengikuti tab halaman '
                    'admin: "dibatalkan" juga memuat pesanan yang ditolak. Kosong = semua tahap.',
    ),
    cari: str | None = Query(
        None, max_length=100,
        description="Nomor pesanan (boleh diawali #, harus persis), bagian nama pembeli, atau bagian nomor telepon (angkanya saja).",
    ),
    limit: int | None = Query(
        None, ge=1, le=200,
        description="Jumlah pesanan per halaman (maksimal 200). Kosong = semua pesanan, seperti sebelumnya.",
    ),
    offset: int = Query(0, ge=0, le=1_000_000, description="Lewati sekian pesanan pertama (untuk halaman berikutnya)."),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Admin: daftar pesanan, terbaru dulu. Tanpa parameter hasilnya seluruh pesanan, sama seperti sebelumnya.

    Header `X-Total-Count` berisi jumlah pesanan yang cocok dengan filter (sebelum dipotong `limit`/`offset`), untuk
    menghitung jumlah halaman.
    """
    kondisi = []
    if tahap:
        kondisi.append(or_(*(_kondisi_tahap(t) for t in dict.fromkeys(tahap))))
    kondisi_cari = _kondisi_cari(cari) if cari else None
    if kondisi_cari is not None:
        kondisi.append(kondisi_cari)

    query = (
        db.query(Order).filter(*kondisi).options(joinedload(Order.items))
        .order_by(Order.tanggal.desc(), Order.id.desc())
    )
    if limit is not None:
        query = query.limit(limit)
    if offset:
        query = query.offset(offset)
    daftar = query.all()

    if limit is None and not offset:
        total = len(daftar)  # tidak dipotong: jumlahnya sudah diketahui, tanpa query tambahan
    else:
        total = db.query(func.count(Order.id)).filter(*kondisi).scalar() or 0
    response.headers["X-Total-Count"] = str(total)
    return daftar


@router.get("/ringkasan", response_model=OrderRingkasanResponse)
def ringkasan_order(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Admin: jumlah pesanan per tahap, tanpa memuat isi pesanan.

    Dipakai lencana menu, dashboard, dan hitungan di tab halaman Pesanan, yang dulu menarik SELURUH daftar pesanan hanya
    untuk menghitung. Database cukup mengelompokkan dua kolom status (hasilnya hanya beberapa baris), lalu tiap pasangan
    dijadikan tahap dengan `tahap_order` yang sama dengan yang dipakai di tempat lain, jadi hitungannya selalu sejalan
    dengan label tahap di daftar pesanan. Keenam tahap selalu ada di jawaban (0 bila kosong).
    """
    per_tahap = {t: 0 for t in (MENUNGGU_ALAMAT, MENUNGGU_PEMBAYARAN, DIKONFIRMASI, DITOLAK, DIBATALKAN, KEDALUWARSA)}
    kelompok = (
        db.query(Order.status_konfirmasi, Order.status_pembayaran, func.count(Order.id))
        .group_by(Order.status_konfirmasi, Order.status_pembayaran)
        .all()
    )
    for status_konfirmasi, status_pembayaran, jumlah in kelompok:
        per_tahap[tahap_order(status_konfirmasi, status_pembayaran)] += int(jumlah)
    return OrderRingkasanResponse(total=sum(per_tahap.values()), per_tahap=per_tahap)


@router.get("/saya", response_model=list[OrderResponse], dependencies=[Depends(batasi_lacak)])
def daftar_pesanan_pelanggan(pelanggan: Pelanggan = Depends(get_current_customer), db: Session = Depends(get_db)):
    return (
        db.query(Order).options(joinedload(Order.items))
        .filter(Order.customer_id == pelanggan.id)
        .order_by(Order.tanggal.desc(), Order.id.desc()).all()
    )


@router.get("/saya/{order_id}", response_model=OrderCreateResponse, dependencies=[Depends(batasi_lacak)])
def lacak_pesanan_pelanggan(order_id: int, pelanggan: Pelanggan = Depends(get_current_customer), db: Session = Depends(get_db)):
    order = (
        db.query(Order).options(joinedload(Order.items))
        .filter(Order.id == order_id, Order.customer_id == pelanggan.id).first()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")
    order.wa_link = None if order.status_konfirmasi in STATUS_BATAL else _wa_link(order, db)
    return order


@router.post(
    "/cek",
    response_model=list[OrderCekResponse],
    dependencies=[Depends(batasi_cek), Depends(wajib_captcha)],
)
def cek_pesanan(data: OrderCekRequest, db: Session = Depends(get_db)):
    """Publik: riwayat pesanan dibuka dengan nomor telepon/WhatsApp pembeli saja (tanpa nomor pesanan).

    Respons hanya memuat daftar putih (tanpa nama, telepon, alamat, `wa_link`, atau `token_lacak`). Nomor yang belum
    pernah memesan dan nomor yang datanya sudah dianonimkan mendapat jawaban 404 yang sama.
    """
    pesan_tidak_ditemukan = "Pesanan tidak ditemukan. Periksa kembali nomor telepon / WhatsApp Anda."
    telepon = _telepon_kanonik(data.no_telepon)
    # Validator schema sudah memastikan format. Cabang ini tetap fail-closed bila data dipanggil langsung.
    if not telepon:
        raise HTTPException(status_code=404, detail=pesan_tidak_ditemukan)

    # Tanpa nomor pesanan sebagai faktor kedua, jumlah pencarian per nomor dibatasi (berhasil atau tidak).
    tunggu = batasi_cek_telepon.periksa(telepon)
    if tunggu is not None:
        raise HTTPException(
            status_code=429,
            detail=f"Terlalu banyak permintaan. Coba lagi dalam {tunggu} detik.",
            headers={"Retry-After": str(tunggu)},
        )
    batasi_cek_telepon.catat(telepon)

    varian_nomor = _varian_awalan_telepon(telepon)
    pesanan = (
        db.query(Order)
        .options(
            joinedload(Order.items)
            .joinedload(OrderItem.varian)
            .joinedload(ProdukVarian.produk)
        )
        .filter(Order.no_telepon.in_(varian_nomor))
        .order_by(Order.tanggal.desc(), Order.id.desc())
        .limit(20)
        .all()
    )
    cocok = [
        order for order in pesanan
        if (kanonik := _telepon_kanonik(order.no_telepon)) is not None
        and _telepon_sama(kanonik, telepon)
    ][:20]
    if not cocok:
        raise HTTPException(status_code=404, detail=pesan_tidak_ditemukan)

    hasil = []
    for order in cocok:
        items = [_item_cek_response(item) for item in order.items]
        hasil.append(
            OrderCekResponse(
                id=order.id,
                tanggal=order.tanggal,
                tahap=tahap_order(order.status_konfirmasi, order.status_pembayaran),
                metode=order.metode,
                total=order.total + order.ongkir,
                ongkir=order.ongkir,
                items=items,
            )
        )
    return hasil


@router.get("/perlu-diingatkan", response_model=PengingatPembayaranResponse)
def daftar_perlu_diingatkan(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Admin: pesanan yang alamatnya sudah disetujui tetapi sudah LEBIH DARI ORDER_PENGINGAT_PEMBAYARAN_JAM jam (bawaan 24)
    belum dibayar, terlama dulu, masing-masing dengan tautan WhatsApp berisi teks pengingat. Aplikasi tidak mengirim
    WhatsApp sendiri (tidak ada integrasi API): admin yang menekan tautannya. Daftar ini tanpa status "sudah diingatkan" dan
    dihitung ulang tiap dibuka; pesanan hilang dari daftar begitu dibayar, ditolak, atau kedaluwarsa.

    Pesanan yang disetujui sebelum riwayat tahap ada (tanpa catatan persetujuan) ditandai `perlu_ditinjau`: tidak ikut
    kedaluwarsa otomatis, jadi admin yang menghubungi pembeli lalu menolak atau menghapusnya bila perlu.
    """
    terlewat = kedaluwarsa.pesanan_perlu_diingatkan(db)
    jam_pengingat = kedaluwarsa.jam_pengingat_pembayaran()
    jam_kedaluwarsa = kedaluwarsa.jam_kedaluwarsa_pembayaran()
    pesanan = {o.id: o for o in db.query(Order).filter(Order.id.in_([m.id for m in terlewat])).all()} if terlewat else {}
    sekarang = waktu.sekarang_utc()
    daftar = []
    for m in terlewat:
        order = pesanan.get(m.id)
        if order is None:  # dihapus di sela dua kueri
            continue
        ditinjau = m.disetujui_pada is None
        acuan = m.dibuat_pada if ditinjau else m.disetujui_pada
        batas_bayar = None if ditinjau else m.disetujui_pada + timedelta(hours=jam_kedaluwarsa)
        nomor_pembeli = _normalisasi_wa(order.no_telepon)
        daftar.append(
            PengingatPembayaranItem(
                id=order.id,
                nama_pembeli=order.nama_pembeli,
                metode=order.metode,
                total_dibayar=order.total + order.ongkir,
                dibuat_pada=m.dibuat_pada,
                disetujui_pada=m.disetujui_pada,
                batas_bayar=batas_bayar,
                jam_menunggu=max(0, int((sekarang - acuan).total_seconds() // 3600)),
                perlu_ditinjau=ditinjau,
                wa_link=f"https://wa.me/{nomor_pembeli}?text={quote(_buat_pesan_pengingat(order, batas_bayar))}" if nomor_pembeli else None,
            )
        )
    return PengingatPembayaranResponse(jam_pengingat=jam_pengingat, jam_kedaluwarsa=jam_kedaluwarsa, daftar=daftar)


@router.post("", response_model=OrderCreateResponse, dependencies=[Depends(batasi_order), Depends(wajib_captcha)])
def create_order(data: OrderCreate, pelanggan: Pelanggan = Depends(get_current_customer), db: Session = Depends(get_db)):
    jumlah_per_varian: dict[int, int] = {}
    for item in data.items:
        jumlah_per_varian[item.produk_varian_id] = jumlah_per_varian.get(item.produk_varian_id, 0) + int(item.jumlah)
    ids_varian = sorted(jumlah_per_varian)
    varian_terkunci = {
        v.id: v for v in db.query(ProdukVarian).filter(ProdukVarian.id.in_(ids_varian))
        .order_by(ProdukVarian.id).populate_existing().with_for_update().all()
    }
    for varian_id in ids_varian:
        varian = varian_terkunci.get(varian_id)
        if not varian:
            raise HTTPException(status_code=404, detail=f"Varian produk id {varian_id} tidak ditemukan")
        if int(varian.stok or 0) < jumlah_per_varian[varian_id]:
            raise HTTPException(
                status_code=400,
                detail=f"Stok {varian.produk.nama} ({varian.berat}kg) tidak cukup (sisa {varian.stok or 0})",
            )

    order = Order(
        customer_id=pelanggan.id,
        nama_pembeli=data.nama_pembeli,
        metode=data.metode,
        no_telepon=data.no_telepon,
        provinsi=data.provinsi,
        kota=data.kota,
        kecamatan=data.kecamatan,
        kode_pos=data.kode_pos,
        nama_jalan=data.nama_jalan,
        detail_lainnya=data.detail_lainnya,
        total=0,
    )
    db.add(order)
    db.flush()

    total = 0
    for varian_id, jumlah in sorted(jumlah_per_varian.items()):
        mutasi_stok.ubah_stok(
            db, varian_id, -jumlah, "pesanan_dibuat",
            rujukan_jenis="pesanan", rujukan_id=order.id, oleh="pembeli",
        )
    for item in data.items:
        varian = varian_terkunci[item.produk_varian_id]
        subtotal = varian.harga * item.jumlah
        total += subtotal
        db.add(OrderItem(order_id=order.id, produk_varian_id=varian.id, jumlah=item.jumlah, harga_saat_itu=varian.harga))

    if total > INT_MAX:
        raise HTTPException(status_code=400, detail="Total pesanan terlalu besar, kurangi jumlah atau pecah jadi beberapa pesanan")
    order.total = total
    riwayat.catat_status(db, order.id, None, MENUNGGU_ALAMAT, riwayat.OLEH_PEMBELI)
    db.commit()
    db.refresh(order)

    order.wa_link = _wa_link(order, db)
    order.token_lacak = buat_token_lacak(order.id)
    return order


@router.post("/saya/{order_id}/batal", response_model=OrderCreateResponse, dependencies=[Depends(batasi_lacak)])
def batalkan_pesanan_pelanggan(order_id: int, pelanggan: Pelanggan = Depends(get_current_customer), db: Session = Depends(get_db)):
    order = (
        db.query(Order).filter(Order.id == order_id, Order.customer_id == pelanggan.id)
        .with_for_update().first()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")
    if order.status_konfirmasi != "menunggu":
        raise HTTPException(status_code=409, detail=f"Pesanan sudah berstatus '{order.status_konfirmasi}' dan tidak bisa dibatalkan lagi. Hubungi admin bila perlu.")
    dari_tahap = tahap_order(order.status_konfirmasi, order.status_pembayaran)
    _ubah_stok_order(db, order, "pesanan_dibatalkan_pembeli", riwayat.OLEH_PEMBELI)
    order.status_konfirmasi = "dibatalkan"
    riwayat.catat_status(db, order.id, dari_tahap, DIBATALKAN, riwayat.OLEH_PEMBELI)
    db.commit()
    db.refresh(order)
    order.wa_link = None
    logger.info("Pelanggan membatalkan pesanan #%s sendiri (stok dikembalikan)", order_id)
    return order


@router.patch("/{order_id}/konfirmasi", response_model=OrderResponse)
def konfirmasi_order(
    order_id: int,
    data: OrderKonfirmasiUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    order = db.query(Order).filter(Order.id == order_id).with_for_update().first()
    if not order:
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")

    if order.status_konfirmasi != "menunggu":
        raise HTTPException(
            status_code=400,
            detail=f"Pesanan ini sudah berstatus '{order.status_konfirmasi}', tidak bisa dikonfirmasi/ditolak ulang",
        )

    dari_tahap = tahap_order(order.status_konfirmasi, order.status_pembayaran)
    if data.status_konfirmasi == "ditolak":
        _ubah_stok_order(db, order, "pesanan_ditolak", current_user)

    order.status_konfirmasi = data.status_konfirmasi
    order.ongkir = data.ongkir if order.metode == "kirim" else 0
    if data.status_konfirmasi == "ditolak":
        order.status_pembayaran = "ditolak"
    riwayat.catat_status(db, order.id, dari_tahap, tahap_order(order.status_konfirmasi, order.status_pembayaran), current_user)
    db.commit()
    db.refresh(order)
    return order


@router.patch("/{order_id}/pembayaran", response_model=OrderResponse)
def konfirmasi_pembayaran_order(
    order_id: int,
    data: OrderPembayaranUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Admin: tahap kedua. Pembayaran hanya dapat diverifikasi setelah alamat/pesanan disetujui.

    Saat pembayaran menjadi "dikonfirmasi", `dibayar_pada` diisi dan satu baris buku penjualan (beserta salinan itemnya)
    ditulis dalam transaksi yang SAMA dengan perubahan status: gagal menulis buku = seluruhnya batal. Penolakan
    pembayaran tidak menulis apa pun ke buku. Verifikasi ulang tidak mungkin (status bukan lagi "menunggu"), dan batasan
    UNIQUE (nomor_order, jenis) di database menjadi lapis kedua.
    """
    order = db.query(Order).filter(Order.id == order_id).with_for_update().first()
    if not order:
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")
    if order.status_konfirmasi == "kedaluwarsa":
        # Bisa terjadi sungguhan: pesanan menunggu pembayaran dikedaluwarsakan otomatis selagi admin membuka kartunya.
        raise HTTPException(
            status_code=409,
            detail=f"Pesanan #{order_id} sudah kedaluwarsa karena melewati batas waktu dan stoknya sudah dikembalikan, jadi pembayarannya "
                   "tidak bisa diverifikasi. Minta pembeli membuat pesanan baru.",
        )
    if order.status_konfirmasi != "dikonfirmasi":
        raise HTTPException(status_code=409, detail="Konfirmasi alamat harus diselesaikan sebelum pembayaran diverifikasi")
    if order.status_pembayaran != "menunggu":
        raise HTTPException(status_code=400, detail=f"Pembayaran sudah berstatus '{order.status_pembayaran}'")
    dari_tahap = tahap_order(order.status_konfirmasi, order.status_pembayaran)
    if data.status_pembayaran == "ditolak":
        _ubah_stok_order(db, order, "pesanan_ditolak", current_user)
    saat = waktu.sekarang_utc()
    order.status_pembayaran = data.status_pembayaran
    if data.status_pembayaran == "dikonfirmasi":
        order.dibayar_pada = saat
        buku_penjualan.catat_penjualan(db, order, saat, current_user)
    # `saat` yang sama dengan baris buku: untuk penjualan terverifikasi waktu riwayat = waktu di buku.
    riwayat.catat_status(db, order.id, dari_tahap, tahap_order(order.status_konfirmasi, order.status_pembayaran), current_user, saat=saat)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        logger.exception("Buku penjualan menolak penjualan pesanan #%s; verifikasi dibatalkan seluruhnya", order_id)
        raise HTTPException(
            status_code=409,
            detail=f"Buku penjualan sudah memuat nomor pesanan #{order_id}, jadi verifikasi dibatalkan dan tidak ada yang berubah. Hubungi pengembang.",
        )
    db.refresh(order)
    logger.info("Admin %s mengubah pembayaran pesanan #%s menjadi %s", current_user, order_id, data.status_pembayaran)
    return order


@router.post("/{order_id}/batalkan-penjualan", response_model=OrderResponse, dependencies=[Depends(butuh_pemilik)])
def batalkan_penjualan(
    order_id: int,
    data: OrderBatalkanPenjualan,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Admin: batalkan penjualan yang pembayarannya sudah diverifikasi, TANPA menghapus apa pun.

    Menggantikan "hapus pesanan terverifikasi". Satu transaksi: pesanan dikunci; (bila `kembalikan_stok`) varian dikunci
    berurut id lalu stoknya ditambah; satu baris `pembatalan` bertanda negatif ditulis ke buku pada TANGGAL PEMBATALAN
    (jadi angka bulan lama tidak berubah); status_konfirmasi menjadi "dibatalkan". Hanya untuk tahap `dikonfirmasi`
    (selain itu 409, termasuk pembatalan kedua kalinya).

    Body: `alasan_kode` (pilihan baku, opsional untuk klien lama), `alasan` (keterangan bebas; wajib bila tanpa kode atau
    "lainnya"), dan `kembalikan_stok` (boolean). Ketiganya tersimpan di buku: `alasan_kode`, `alasan`, `stok_dikembalikan`.
    """
    order = db.query(Order).filter(Order.id == order_id).with_for_update().first()
    if not order:
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")
    tahap = tahap_order(order.status_konfirmasi, order.status_pembayaran)
    if tahap != DIKONFIRMASI:
        raise HTTPException(
            status_code=409,
            detail=f"Hanya penjualan yang pembayarannya sudah diverifikasi yang bisa dibatalkan; pesanan ini berstatus '{tahap}'.",
        )

    if data.kembalikan_stok:
        _ubah_stok_order(db, order, "penjualan_dibatalkan_stok_kembali", current_user)

    saat = waktu.sekarang_utc()
    try:
        pembatalan = buku_penjualan.catat_pembatalan(
            db, order, saat, current_user, data.alasan, data.kembalikan_stok, alasan_kode=data.alasan_kode
        )
    except buku_penjualan.BukuPenjualanTidakLengkap as e:
        db.rollback()
        logger.error("Batalkan penjualan pesanan #%s dihentikan: %s", order_id, e)
        raise HTTPException(status_code=409, detail=str(e))
    # Log aktivitas ditulis dalam transaksi yang SAMA: pembatalan yang gagal tidak meninggalkan log. Ringkasannya hanya angka dan
    # kode baku; `alasan` bebas (bisa memuat nama atau nomor telepon yang diketik admin) sengaja tidak ikut.
    log_aktivitas.catat(
        db, current_user, log_aktivitas.AKSI_BATALKAN_PENJUALAN, f"pesanan:{order_id}",
        f"Penjualan pesanan #{order_id} dibatalkan: {-sum(i.jumlah for i in pembatalan.items)} pcs, "
        f"produk {log_aktivitas.rupiah(-pembatalan.subtotal)}, ongkir {log_aktivitas.rupiah(-pembatalan.ongkir)}; "
        f"alasan: {buku_penjualan.ALASAN_PEMBATALAN.get(data.alasan_kode, 'tanpa kode')}; "
        f"stok {'dikembalikan' if data.kembalikan_stok else 'tidak dikembalikan'}.",
    )
    order.status_konfirmasi = "dibatalkan"
    riwayat.catat_status(db, order.id, tahap, DIBATALKAN, current_user, saat=saat)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        logger.exception("Buku penjualan menolak pembatalan pesanan #%s; tidak ada yang berubah", order_id)
        raise HTTPException(status_code=409, detail=f"Penjualan pesanan #{order_id} sudah tercatat dibatalkan; tidak ada yang berubah.")
    db.refresh(order)
    logger.info(
        "Admin %s membatalkan penjualan pesanan #%s (stok dikembalikan: %s), kode alasan: %s",
        current_user, order_id, data.kembalikan_stok, data.alasan_kode,
    )
    return order


def _hapus_satu(db: Session, order_id: int, oleh: str) -> tuple[str, str | None, bool]:
    """Hapus satu pesanan dalam transaksinya sendiri, KECUALI pesanan yang pembayarannya sudah terverifikasi.

    Mengembalikan (hasil, status_sebelumnya, stok_dikembalikan); hasil: "dihapus", "tidak_ditemukan", atau "dilewati"
    (tahap `dikonfirmasi` = penjualan terverifikasi: tidak pernah dihapus lewat jalur ini; pakai Batalkan penjualan).
    Dampak pada stok:
    - menunggu     : stok yang ditahan pesanan ini DIKEMBALIKAN (sama seperti saat ditolak atau kedaluwarsa).
    - alamat dikonfirmasi tetapi pembayaran masih menunggu : stok dikembalikan karena belum menjadi penjualan.
    - ditolak / kedaluwarsa / dibatalkan: stok sudah dikembalikan (atau diputuskan admin saat membatalkan penjualan),
      jadi tidak berubah. Pesanan yang penjualannya sudah dibatalkan boleh dihapus: jejaknya ada di buku penjualan.
    """
    order = db.query(Order).filter(Order.id == order_id).with_for_update().first()
    if not order:
        db.rollback()
        return "tidak_ditemukan", None, False

    status_sebelumnya = order.status_konfirmasi  # dibaca sesudah baris pesanan terkunci: tidak balapan dengan konfirmasi/kedaluwarsa
    pembayaran_sebelumnya = order.status_pembayaran
    if tahap_order(status_sebelumnya, pembayaran_sebelumnya) == DIKONFIRMASI:
        db.rollback()
        return "dilewati", status_sebelumnya, False

    stok_dikembalikan = False
    # Stok ditahan sejak pesanan dibuat. Kembalikan hanya bila pembayaran belum disahkan
    # dan belum pernah ditolak/dibatalkan/kedaluwarsa (status-status itu sudah mengembalikan stok).
    if pembayaran_sebelumnya == "menunggu" and status_sebelumnya in ("menunggu", "dikonfirmasi"):
        _ubah_stok_order(db, order, "pesanan_dihapus", oleh)
        stok_dikembalikan = True

    # Jejak tahap terakhirnya (dari tahap sebelumnya ke `dihapus`) ditulis di transaksi yang sama dengan penghapusannya.
    riwayat.catat_status(db, order.id, tahap_order(status_sebelumnya, pembayaran_sebelumnya), riwayat.TAHAP_DIHAPUS, oleh)
    db.delete(order)  # item pesanan ikut terhapus (cascade)
    db.commit()
    return "dihapus", status_sebelumnya, stok_dikembalikan


@router.post("/hapus-massal")
def hapus_order_massal(data: OrderHapusMassal, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Admin: hapus beberapa pesanan sekaligus (maks. 500), tepat yang disebut di `ids`. Tiap pesanan diproses dengan aturan
    stok yang sama dengan `DELETE /order/{id}` dan dalam transaksinya sendiri. Pesanan dengan pembayaran terverifikasi
    (penjualan) SELALU dilewati dan dihitung di `dilewati_dikonfirmasi`; opsi `termasuk_dikonfirmasi=true` sudah tidak
    didukung dan ditolak (409)."""
    if data.termasuk_dikonfirmasi:
        raise HTTPException(
            status_code=409,
            detail="Opsi termasuk_dikonfirmasi tidak lagi didukung: penjualan yang pembayarannya sudah diverifikasi tidak boleh "
                   "dihapus. Gunakan Batalkan penjualan (POST /api/order/{id}/batalkan-penjualan), lalu pesanannya boleh dihapus.",
        )
    ringkasan = {"terhapus": 0, "dilewati_dikonfirmasi": 0, "tidak_ditemukan": 0, "stok_dikembalikan": 0, "per_status": {}}
    for order_id in sorted(set(data.ids)):
        hasil, status, kembali = _hapus_satu(db, order_id, current_user)
        if hasil == "tidak_ditemukan":
            ringkasan["tidak_ditemukan"] += 1
        elif hasil == "dilewati":
            ringkasan["dilewati_dikonfirmasi"] += 1
        else:
            ringkasan["terhapus"] += 1
            ringkasan["per_status"][status] = ringkasan["per_status"].get(status, 0) + 1
            ringkasan["stok_dikembalikan"] += 1 if kembali else 0
    logger.info("Admin %s menghapus massal: %s", current_user, ringkasan)
    return ringkasan


@router.delete("/{order_id}")
def hapus_order(order_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Admin: hapus satu pesanan selain yang pembayarannya sudah terverifikasi (409; gunakan Batalkan penjualan).
    Aturan stok: lihat `_hapus_satu`."""
    hasil, status_sebelumnya, stok_dikembalikan = _hapus_satu(db, order_id, current_user)
    if hasil == "tidak_ditemukan":
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")
    if hasil == "dilewati":
        raise HTTPException(
            status_code=409,
            detail=f"Pesanan #{order_id} sudah menjadi penjualan terverifikasi dan tidak bisa dihapus. "
                   f"Gunakan Batalkan penjualan (POST /api/order/{order_id}/batalkan-penjualan): penjualannya dikoreksi dengan "
                   "jejak di buku penjualan, setelah itu pesanannya boleh dihapus.",
        )
    logger.info("Admin %s menghapus pesanan #%s (status %s, stok dikembalikan: %s)", current_user, order_id, status_sebelumnya, stok_dikembalikan)
    return {"pesan": f"Pesanan #{order_id} berhasil dihapus", "status_sebelumnya": status_sebelumnya, "stok_dikembalikan": stok_dikembalikan}


@router.get("/lacak/{order_id}", response_model=OrderCreateResponse, dependencies=[Depends(batasi_lacak)])
def lacak_order(order_id: int, x_token_lacak: str | None = Header(default=None), db: Session = Depends(get_db)):
    """Publik: pembeli cek status pesanannya. Syaratnya nomor pesanan + token pelacakan (header X-Token-Lacak) yang
    hanya diterima pembeli saat memesan. Nomor pesanan yang berurutan dan nomor HP tidak lagi cukup, dan nomor HP
    tidak lagi dikirim lewat alamat (tercatat di log server). Token salah dan pesanan tidak ada dijawab sama (404)."""
    if not token_lacak_cocok(order_id, x_token_lacak):
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")
    order = db.query(Order).options(joinedload(Order.items)).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")
    order.wa_link = None if order.status_konfirmasi in STATUS_BATAL else _wa_link(order, db)
    return order


@router.post("/lacak/{order_id}/batal", response_model=OrderCreateResponse, dependencies=[Depends(batasi_lacak)])
def batalkan_order_pembeli(order_id: int, x_token_lacak: str | None = Header(default=None), db: Session = Depends(get_db)):
    """Publik: pembeli membatalkan pesanannya sendiri selama masih 'menunggu' admin. Syaratnya sama dengan pelacakan
    (nomor pesanan + header X-Token-Lacak). Stok yang ditahan dikembalikan; status menjadi 'dibatalkan'."""
    if not token_lacak_cocok(order_id, x_token_lacak):
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")
    order = db.query(Order).filter(Order.id == order_id).with_for_update().first()
    if not order:
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")
    if order.status_konfirmasi != "menunggu":
        raise HTTPException(
            status_code=409,
            detail=f"Pesanan sudah berstatus '{order.status_konfirmasi}' dan tidak bisa dibatalkan lagi. Hubungi admin bila perlu.",
        )
    dari_tahap = tahap_order(order.status_konfirmasi, order.status_pembayaran)
    _ubah_stok_order(db, order, "pesanan_dibatalkan_pembeli", riwayat.OLEH_PEMBELI)
    order.status_konfirmasi = "dibatalkan"
    riwayat.catat_status(db, order.id, dari_tahap, DIBATALKAN, riwayat.OLEH_PEMBELI)
    db.commit()
    db.refresh(order)
    order.wa_link = None
    logger.info("Pembeli membatalkan pesanan #%s sendiri (stok dikembalikan)", order_id)
    return order
