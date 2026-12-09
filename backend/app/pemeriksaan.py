"""Tujuh pemeriksaan konsistensi harian untuk buku penjualan dan stok (P14).

Dipanggil sebagai satu langkah `manage.py tutup-hari`, bukan dari worker web. Hasil satu hari di-upsert berdasarkan
(tanggal_wib, nama_cek), sehingga catch-up atau pemanggilan ulang pada tanggal yang sama tidak menggandakan baris.
Detail hanya memuat ID pesanan/varian dan ringkasan teknis; tidak memuat nama, telepon, atau alamat pembeli.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
import re

from sqlalchemy import and_, func, inspect, text
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.dialects.mysql import insert as mysql_insert

from app import waktu
from app.models import (
    HasilPemeriksaan,
    MutasiStok,
    Order,
    Penjualan,
    Pengaturan,
    ProdukVarian,
    RiwayatStatusOrder,
    SnapshotStok,
)

STATUS_LULUS = "lulus"
STATUS_TEMUAN = "temuan"
STATUS_DILEWATI = "dilewati"

TRIGGER_WAJIB = {
    "penjualan_tolak_ubah": ("penjualan", "UPDATE"),
    "penjualan_tolak_hapus": ("penjualan", "DELETE"),
    "penjualan_item_tolak_ubah": ("penjualan_item", "UPDATE"),
    "penjualan_item_tolak_hapus": ("penjualan_item", "DELETE"),
}


@dataclass(frozen=True)
class HasilCek:
    nama_cek: str
    status: str
    detail: str


def _hasil(nama: str, status: str, detail: str) -> HasilCek:
    return HasilCek(nama, status, detail[:4000])


def _daftar_id(nilai, batas: int = 10) -> str:
    urut = sorted(int(x) for x in nilai)
    teks = ", ".join(f"#{x}" for x in urut[:batas])
    if len(urut) > batas:
        teks += f", dan {len(urut) - batas} lainnya"
    return teks or "tidak ada"


def cek_pesanan_terverifikasi(db: Session) -> HasilCek:
    """Setiap order yang saat ini terverifikasi harus punya tepat satu baris penjualan."""
    salah = (
        db.query(Order.id, func.count(Penjualan.id).label("jumlah"))
        .outerjoin(
            Penjualan,
            and_(Penjualan.nomor_order == Order.id, Penjualan.jenis == "penjualan"),
        )
        .filter(Order.status_konfirmasi == "dikonfirmasi", Order.status_pembayaran == "dikonfirmasi")
        .group_by(Order.id)
        .having(func.count(Penjualan.id) != 1)
        .all()
    )
    if not salah:
        return _hasil("pesanan_terverifikasi", STATUS_LULUS, "Semua pesanan terverifikasi memiliki tepat satu baris penjualan.")
    return _hasil(
        "pesanan_terverifikasi", STATUS_TEMUAN,
        f"{len(salah)} pesanan terverifikasi tidak memiliki tepat satu baris penjualan: {_daftar_id(r.id for r in salah)}.",
    )


def _item_ringkas(items) -> dict[tuple, int]:
    hasil: dict[tuple, int] = defaultdict(int)
    for item in items:
        kunci = (
            int(item.produk_varian_id), item.nama_produk, float(item.berat_kg),
            int(item.harga_satuan), item.kategori,
        )
        hasil[kunci] += int(item.jumlah)
    return {k: v for k, v in hasil.items() if v}


def cek_subtotal_dan_pembatalan(db: Session) -> HasilCek:
    """Periksa subtotal item dan pembatalan yang harus menjadi invers persis dari penjualan asal."""
    baris = (
        db.query(Penjualan)
        .options(selectinload(Penjualan.items))
        .order_by(Penjualan.id)
        .all()
    )
    salah_subtotal = []
    penjualan = {}
    pembatalan = {}
    for p in baris:
        jumlah_item = sum(int(i.jumlah) * int(i.harga_satuan) for i in p.items)
        if jumlah_item != int(p.subtotal):
            salah_subtotal.append(p.id)
        if p.jenis == "penjualan":
            penjualan[p.nomor_order] = p
        elif p.jenis == "pembatalan":
            pembatalan[p.nomor_order] = p

    salah_pembatalan = []
    for nomor, b in pembatalan.items():
        a = penjualan.get(nomor)
        if a is None:
            salah_pembatalan.append(nomor)
            continue
        benar = (
            int(b.subtotal) == -int(a.subtotal)
            and int(b.ongkir or 0) == -int(a.ongkir or 0)
            and b.metode == a.metode
            and b.provinsi == a.provinsi
            and b.kota == a.kota
            and b.dipesan_pada == a.dipesan_pada
            and _item_ringkas(b.items) == {k: -v for k, v in _item_ringkas(a.items).items()}
        )
        if not benar:
            salah_pembatalan.append(nomor)

    if not salah_subtotal and not salah_pembatalan:
        return _hasil(
            "subtotal_dan_pembatalan", STATUS_LULUS,
            f"{len(baris)} baris buku sesuai jumlah × harga_satuan; semua pembatalan meniadakan penjualan asal.",
        )
    bagian = []
    if salah_subtotal:
        bagian.append(f"{len(salah_subtotal)} baris subtotal tidak sama dengan item (ID buku: {_daftar_id(salah_subtotal)}).")
    if salah_pembatalan:
        bagian.append(f"{len(salah_pembatalan)} pembatalan tidak menjadi invers persis penjualan (pesanan: {_daftar_id(salah_pembatalan)}).")
    return _hasil("subtotal_dan_pembatalan", STATUS_TEMUAN, " ".join(bagian))


def cek_pembatalan_setelah_dibayar(db: Session) -> HasilCek:
    """Pembatalan setelah tahap terverifikasi harus meninggalkan baris pembatalan di buku."""
    nomor = {
        int(x)
        for (x,) in db.query(Order.id).filter(
            Order.status_konfirmasi == "dibatalkan",
            Order.status_pembayaran == "dikonfirmasi",
        ).all()
    }
    # Riwayat P2 tetap ada bila pesanan pernah dihapus dari tabel orders.
    nomor.update(
        int(x)
        for (x,) in db.query(RiwayatStatusOrder.nomor_order).filter(
            RiwayatStatusOrder.dari_tahap == "dikonfirmasi",
            RiwayatStatusOrder.ke_tahap == "dibatalkan",
        ).distinct().all()
    )
    if not nomor:
        return _hasil("pembatalan_setelah_dibayar", STATUS_LULUS, "Tidak ada pesanan terverifikasi yang dibatalkan.")
    ada = {
        int(x)
        for (x,) in db.query(Penjualan.nomor_order).filter(
            Penjualan.jenis == "pembatalan", Penjualan.nomor_order.in_(nomor),
        ).all()
    }
    kurang = nomor - ada
    if not kurang:
        return _hasil("pembatalan_setelah_dibayar", STATUS_LULUS, f"Semua {len(nomor)} pembatalan setelah dibayar tercatat di buku.")
    return _hasil(
        "pembatalan_setelah_dibayar", STATUS_TEMUAN,
        f"{len(kurang)} pesanan dibatalkan setelah dibayar tanpa baris pembatalan: {_daftar_id(kurang)}.",
    )


def cek_waktu_pembayaran_dan_wib(db: Session) -> HasilCek:
    """Pembayaran terverifikasi harus punya dibayar_pada; tanggal_wib setiap baris buku harus UTC+7."""
    belum_bayar = [
        int(x) for (x,) in db.query(Order.id).filter(
            Order.status_pembayaran == "dikonfirmasi", Order.dibayar_pada.is_(None),
        ).all()
    ]
    baris = db.query(Penjualan.id, Penjualan.nomor_order, Penjualan.jenis, Penjualan.waktu, Penjualan.tanggal_wib).all()
    tanggal_salah = [int(p.id) for p in baris if p.tanggal_wib != waktu.tanggal_wib(p.waktu)]
    # Pada baris penjualan (bukan pembatalan), waktu kejadian harus sama dengan waktu verifikasi pembayaran.
    jual = {int(p.nomor_order): p.waktu for p in baris if p.jenis == "penjualan"}
    dibayar = {
        int(o.id): o.dibayar_pada for o in db.query(Order.id, Order.dibayar_pada).filter(Order.status_pembayaran == "dikonfirmasi").all()
    }
    waktu_salah = [nomor for nomor, saat in jual.items() if nomor in dibayar and dibayar[nomor] is not None and dibayar[nomor] != saat]
    if not belum_bayar and not tanggal_salah and not waktu_salah:
        return _hasil("waktu_pembayaran_wib", STATUS_LULUS, f"{len(dibayar)} pembayaran dan {len(baris)} baris buku memiliki waktu/tanggal WIB yang cocok.")
    bagian = []
    if belum_bayar:
        bagian.append(f"{len(belum_bayar)} pesanan terbayar tanpa dibayar_pada: {_daftar_id(belum_bayar)}.")
    if tanggal_salah:
        bagian.append(f"{len(tanggal_salah)} baris buku memiliki tanggal_wib bukan tanggal waktu +7 jam (ID: {_daftar_id(tanggal_salah)}).")
    if waktu_salah:
        bagian.append(f"{len(waktu_salah)} waktu buku berbeda dari dibayar_pada (pesanan: {_daftar_id(waktu_salah)}).")
    return _hasil("waktu_pembayaran_wib", STATUS_TEMUAN, " ".join(bagian))


def cek_bulan_ditutup(db: Session) -> HasilCek:
    """Hitung ulang setiap bulan yang dibekukan P15 dan deteksi perubahan buku di masa lalu."""
    if not inspect(db.get_bind()).has_table("rekap_bulanan"):
        return _hasil(
            "rekap_bulan_ditutup", STATUS_DILEWATI,
            "Dilewati karena tabel rekap_bulanan belum tersedia (P15 belum dimigrasikan).",
        )
    from app import rekap_bulanan, waktu

    hasil = rekap_bulanan.periksa_semua_rekap(db, hari_ini=waktu.tanggal_wib(waktu.sekarang_utc()))
    if hasil["temuan"]:
        rincian = "; ".join(f"{x['bulan']}: {x['detail']}" for x in hasil["temuan"][:5])
        if len(hasil["temuan"]) > 5:
            rincian += f"; dan {len(hasil['temuan']) - 5} bulan lain."
        return _hasil(
            "rekap_bulan_ditutup", STATUS_TEMUAN,
            f"{len(hasil['temuan'])} dari {hasil['jumlah_diperiksa']} rekap bulan berbeda dari buku hitung-ulang: {rincian}",
        )
    return _hasil(
        "rekap_bulan_ditutup", STATUS_LULUS,
        f"{hasil['jumlah_diperiksa']} rekap bulan ditutup cocok dengan buku penjualan yang dihitung ulang.",
    )


def cek_stok_dan_mutasi(db: Session) -> HasilCek:
    """Stok aktif tidak boleh negatif dan harus sama dengan mutasi terakhir; kompatibel bila tabel P13 belum ada."""
    negatif = [int(x) for (x,) in db.query(ProdukVarian.id).filter(ProdukVarian.stok < 0).all()]
    if not inspect(db.get_bind()).has_table("mutasi_stok"):
        if negatif:
            return _hasil("stok_dan_mutasi", STATUS_TEMUAN, f"{len(negatif)} varian memiliki stok negatif: {_daftar_id(negatif)}; pemeriksaan mutasi dilewati karena tabel belum ada.")
        return _hasil("stok_dan_mutasi", STATUS_DILEWATI, "Pemeriksaan saldo mutasi dilewati karena tabel mutasi_stok belum ada (P13 belum diterapkan).")

    terbaru = {}
    for m in db.query(MutasiStok.produk_varian_id, MutasiStok.jenis, MutasiStok.stok_sesudah).order_by(MutasiStok.id.desc()).all():
        terbaru.setdefault(int(m.produk_varian_id), (str(m.jenis), int(m.stok_sesudah)))
    varian_aktif = {int(v.id): int(v.stok or 0) for v in db.query(ProdukVarian.id, ProdukVarian.stok).all()}
    tidak_cocok = [
        ident for ident, stok in varian_aktif.items()
        if ident not in terbaru or terbaru[ident][1] != stok
    ]
    # Varian yang sudah dihapus tetap punya jejak. Mutasi terakhirnya harus menyatakan varian_dihapus dan saldo nol;
    # kalau tidak, penghapusan dapat menyembunyikan saldo stok yang belum pernah dikembalikan.
    saldo_varian_terhapus = [
        ident for ident, (jenis, stok) in terbaru.items()
        if ident not in varian_aktif and (jenis != "varian_dihapus" or stok != 0)
    ]
    if not negatif and not tidak_cocok and not saldo_varian_terhapus:
        return _hasil("stok_dan_mutasi", STATUS_LULUS, f"{len(varian_aktif)} varian aktif cocok dengan mutasi terakhir; saldo varian terhapus nol.")
    bagian = []
    if negatif:
        bagian.append(f"{len(negatif)} varian memiliki stok negatif: {_daftar_id(negatif)}.")
    if tidak_cocok:
        bagian.append(f"{len(tidak_cocok)} varian aktif tidak sama dengan stok_sesudah mutasi terakhir: {_daftar_id(tidak_cocok)}.")
    if saldo_varian_terhapus:
        bagian.append(f"{len(saldo_varian_terhapus)} varian yang sudah tidak ada tidak berakhir dengan mutasi varian_dihapus bersaldo nol: {_daftar_id(saldo_varian_terhapus)}.")
    return _hasil("stok_dan_mutasi", STATUS_TEMUAN, " ".join(bagian))


def cek_snapshot_dan_trigger(db: Session) -> HasilCek:
    """Deteksi celah foto untuk varian yang memang ada pada hari itu dan pastikan empat trigger DB utuh."""
    masalah = []
    jika_dilewati = []
    pemeriksa = inspect(db.get_bind())
    if pemeriksa.has_table("snapshot_stok"):
        min_hari, max_hari = db.query(func.min(SnapshotStok.tanggal_wib), func.max(SnapshotStok.tanggal_wib)).one()
        penanda = db.get(Pengaturan, "tutup_hari_terakhir")
        try:
            hari_terakhir = date.fromisoformat(penanda.nilai.strip()) if penanda and penanda.nilai else max_hari
        except (ValueError, AttributeError):
            hari_terakhir = max_hari
            masalah.append("Penanda tutup_hari_terakhir tidak berisi tanggal ISO yang sah.")

        if hari_terakhir is None:
            jika_dilewati.append("Pemeriksaan celah snapshot dilewati karena belum ada hari yang ditutup.")
        else:
            # Snapshot menyimpan satu baris per varian, bukan satu baris penanda per tanggal. Katalog yang benar-benar
            # kosong pada suatu hari memang tidak menghasilkan baris. Bentuk interval dari snapshot lama, saldo_awal
            # P13, mutasi varian_dihapus, dan varian yang masih aktif supaya hari katalog-kosong tidak dianggap hilang.
            foto = db.query(SnapshotStok.tanggal_wib, SnapshotStok.produk_varian_id).all()
            foto_per_hari: dict[date, set[int]] = defaultdict(set)
            pertama_foto: dict[int, date] = {}
            terakhir_foto: dict[int, date] = {}
            for tanggal, varian_id in foto:
                ident = int(varian_id)
                foto_per_hari[tanggal].add(ident)
                pertama_foto[ident] = min(pertama_foto.get(ident, tanggal), tanggal)
                terakhir_foto[ident] = max(terakhir_foto.get(ident, tanggal), tanggal)

            awal_mutasi: dict[int, date] = {}
            hapus_mutasi: dict[int, date] = {}
            if pemeriksa.has_table("mutasi_stok"):
                for ident, tanggal in db.query(
                    MutasiStok.produk_varian_id, func.min(MutasiStok.tanggal_wib)
                ).filter(MutasiStok.jenis == "saldo_awal").group_by(MutasiStok.produk_varian_id).all():
                    awal_mutasi[int(ident)] = tanggal
                for ident, tanggal in db.query(
                    MutasiStok.produk_varian_id, func.min(MutasiStok.tanggal_wib)
                ).filter(MutasiStok.jenis == "varian_dihapus").group_by(MutasiStok.produk_varian_id).all():
                    hapus_mutasi[int(ident)] = tanggal
            else:
                jika_dilewati.append("Interval varian untuk foto snapshot tidak dapat dilengkapi karena tabel mutasi_stok belum ada.")

            aktif = {int(ident) for (ident,) in db.query(ProdukVarian.id).all()}
            semua_id = set(pertama_foto) | set(awal_mutasi) | aktif
            mulai: dict[int, date] = {}
            akhir: dict[int, date] = {}
            for ident in semua_id:
                tanggal_mulai = pertama_foto.get(ident) or awal_mutasi.get(ident)
                if tanggal_mulai is None:
                    continue
                mulai[ident] = tanggal_mulai
                if ident in hapus_mutasi:
                    # Foto hari D diambil sesudah hari D berakhir; jika varian dihapus pada tanggal WIB D, foto D
                    # tidak semestinya memuatnya.
                    tanggal_akhir = hapus_mutasi[ident] - timedelta(days=1)
                elif ident in aktif:
                    tanggal_akhir = hari_terakhir
                else:
                    # Varian yang dihapus sebelum P13 tidak punya mutasi penghapusan; baris snapshot terakhir adalah
                    # bukti terakhir bahwa varian itu masih ada. Jangan mengarang umur aktif setelah tanggal tersebut.
                    tanggal_akhir = terakhir_foto.get(ident, tanggal_mulai - timedelta(days=1))
                akhir[ident] = min(tanggal_akhir, hari_terakhir)

            rentang_mulai = min(mulai.values(), default=None)
            if rentang_mulai is None:
                jika_dilewati.append("Tidak ada varian yang tercatat pada hari tertutup; katalog kosong tidak memerlukan baris snapshot.")
            elif rentang_mulai > hari_terakhir:
                jika_dilewati.append("Varian baru dibuat setelah hari snapshot terakhir; belum ada foto yang seharusnya memuatnya.")
            else:
                celah = []
                hari = rentang_mulai
                while hari <= hari_terakhir:
                    diharapkan = {
                        ident for ident in semua_id
                        if ident in mulai and mulai[ident] <= hari <= akhir.get(ident, mulai[ident] - timedelta(days=1))
                    }
                    aktual = foto_per_hari.get(hari, set())
                    if diharapkan != aktual:
                        kurang = diharapkan - aktual
                        lebih = aktual - diharapkan
                        bagian = []
                        if kurang:
                            bagian.append(f"kurang {_daftar_id(kurang, 5)}")
                        if lebih:
                            bagian.append(f"tidak diharapkan {_daftar_id(lebih, 5)}")
                        celah.append(f"{hari.isoformat()} ({'; '.join(bagian)})")
                    hari += timedelta(days=1)
                if celah:
                    tampilan = "; ".join(celah[:10])
                    if len(celah) > 10:
                        tampilan += f"; dan {len(celah) - 10} tanggal lainnya"
                    masalah.append(f"Snapshot stok tidak cocok dengan varian yang ada pada {len(celah)} tanggal: {tampilan}.")

            if min_hari is None and not semua_id:
                # Belum pernah ada varian/snapshot dan katalog masih kosong: keadaan awal yang sah.
                jika_dilewati.append("Belum ada varian dan belum ada foto snapshot; pemeriksaan celah belum memiliki riwayat.")
            if max_hari is not None and max_hari > hari_terakhir:
                masalah.append(f"Snapshot terakhir {max_hari.isoformat()} lebih maju dari penanda tutup hari {hari_terakhir.isoformat()}.")
    else:
        jika_dilewati.append("Pemeriksaan snapshot dilewati karena tabel snapshot_stok belum ada.")

    hasil_trigger = db.execute(
        text(
            "SELECT TRIGGER_NAME, EVENT_OBJECT_TABLE, EVENT_MANIPULATION, ACTION_TIMING, ACTION_STATEMENT "
            "FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE()"
        )
    ).all()
    aktual_trigger = {
        str(r[0]): (str(r[1]), str(r[2]), str(r[3]), re.sub(r"\s+", " ", str(r[4]).strip()).casefold())
        for r in hasil_trigger
    }
    isi_wajib = "signal sqlstate '45000' set message_text = 'buku penjualan hanya bertambah'"
    hilang = []
    for nama, (tabel, aksi) in TRIGGER_WAJIB.items():
        definisi = aktual_trigger.get(nama)
        if not definisi or definisi[:3] != (tabel, aksi, "BEFORE") or isi_wajib not in definisi[3]:
            hilang.append(nama)
    if hilang:
        masalah.append(f"Trigger pelindung tidak ada atau definisinya tidak sesuai: {', '.join(hilang)}.")

    if masalah:
        if jika_dilewati:
            masalah.extend(jika_dilewati)
        return _hasil("snapshot_dan_trigger", STATUS_TEMUAN, " ".join(masalah))
    if jika_dilewati:
        return _hasil("snapshot_dan_trigger", STATUS_DILEWATI, " ".join(jika_dilewati))
    return _hasil("snapshot_dan_trigger", STATUS_LULUS, "Tidak ada celah snapshot untuk varian aktif pada periode tercatat; empat trigger penolak UPDATE/DELETE terpasang.")


FUNGSI_CEK = (
    cek_pesanan_terverifikasi,
    cek_subtotal_dan_pembatalan,
    cek_pembatalan_setelah_dibayar,
    cek_waktu_pembayaran_dan_wib,
    cek_bulan_ditutup,
    cek_stok_dan_mutasi,
    cek_snapshot_dan_trigger,
)


def jalankan(db: Session, sekarang, hari_ini: date) -> list[HasilCek]:
    """Jalankan dan simpan seluruh cek pada transaksi tunggal; run ulang hari yang sama memperbarui hasilnya."""
    hasil = [fungsi(db) for fungsi in FUNGSI_CEK]
    nilai = [
        dict(
            waktu=sekarang,
            tanggal_wib=hari_ini,
            nama_cek=cek.nama_cek,
            status=cek.status,
            detail=cek.detail,
        )
        for cek in hasil
    ]
    stmt = mysql_insert(HasilPemeriksaan.__table__).values(nilai)
    stmt = stmt.on_duplicate_key_update(
        waktu=stmt.inserted.waktu,
        status=stmt.inserted.status,
        detail=stmt.inserted.detail,
    )
    db.execute(stmt)
    db.commit()
    return hasil


def ringkasan_hasil(db: Session) -> dict:
    """Respons endpoint lencana: seluruh hasil terbaru dari satu tanggal WIB."""
    hari = db.query(func.max(HasilPemeriksaan.tanggal_wib)).scalar()
    if hari is None:
        return {
            "tanggal_wib": None, "diperiksa_pada": None, "status": "belum_diperiksa", "jumlah_temuan": 0, "pemeriksaan": [],
        }
    baris = (
        db.query(HasilPemeriksaan)
        .filter(HasilPemeriksaan.tanggal_wib == hari)
        .order_by(HasilPemeriksaan.nama_cek)
        .all()
    )
    temuan = sum(1 for b in baris if b.status == STATUS_TEMUAN)
    dilewati = sum(1 for b in baris if b.status == STATUS_DILEWATI)
    waktu_terakhir = max((b.waktu for b in baris), default=None)
    status = STATUS_TEMUAN if temuan else STATUS_DILEWATI if dilewati else STATUS_LULUS
    return {
        "tanggal_wib": hari.isoformat(),
        "diperiksa_pada": (waktu.ke_wib(waktu_terakhir).isoformat(timespec="seconds") + "+07:00") if waktu_terakhir else None,
        "status": status,
        "jumlah_temuan": temuan,
        "jumlah_dilewati": dilewati,
        "pemeriksaan": [
            {"nama_cek": b.nama_cek, "status": b.status, "detail": b.detail, "waktu": waktu.ke_wib(b.waktu).isoformat(timespec="seconds") + "+07:00"}
            for b in baris
        ],
    }
