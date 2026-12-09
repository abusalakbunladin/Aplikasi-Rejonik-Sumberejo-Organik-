"""P7: laporan bulanan, rincian bulan, dan daftar pembatalan.

Semua angka uang dibaca dari buku `penjualan`/`penjualan_item`; tidak ada kueri uang ke tabel `orders`.
Definisi penjualan, pembatalan, bersih, ongkir, total diterima, pcs, perkiraan, dan pembulatan mengikuti P5
(app.laporan_buku). Modul ini hanya membaca database.

Opsi `kembalikan_ke_asal` adalah sudut pandang analisis: baris pembatalan dikelompokkan pada tanggal WIB
penjualan asal (pasangan `nomor_order` + jenis `penjualan`). Baris buku dan rekap tutup bulan tidak diubah.
"""
from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date

from sqlalchemy import and_, case, func
from sqlalchemy.orm import Session, aliased

from app import laporan_buku, waktu
from app.buku_penjualan import JENIS_PEMBATALAN, JENIS_PENJUALAN
from app.models import Penjualan, PenjualanItem, RekapBulanan, RiwayatStatusOrder


STATUS_BERJALAN = "berjalan"
STATUS_SELESAI = "selesai"
STATUS_BELUM_TERJADI = "belum_terjadi"
STATUS_BELUM_ADA_DATA = "belum_ada_data"
STATUS_DITUTUP = "ditutup"  # bukti beku P15 ditemukan; angka tetap dihitung ulang dari buku

METRIK_NOL = {
    "penjualan": 0,
    "pembatalan": 0,
    "bersih": 0,
    "ongkir": 0,
    "total_diterima": 0,
    "pesanan_terjual": 0,
    "pesanan_dibatalkan": 0,
    "jumlah_pesanan_perkiraan": 0,
    "pcs_bersih": 0,
    "perkiraan": False,
}


def penanda_analisis(kembalikan_ke_asal: bool) -> dict:
    return {
        "kembalikan_ke_asal": bool(kembalikan_ke_asal),
        "pembukuan_diubah": False,
        "rekap_tutup_bulan_diubah": False,
    }


def _rentang_bulan(tahun: int, bulan: int) -> waktu.Rentang:
    akhir = calendar.monthrange(tahun, bulan)[1]
    return waktu.Rentang("bulan-kalender", date(tahun, bulan, 1), date(tahun, bulan, akhir))


def _tanggal_analisis(asal, kembalikan_ke_asal: bool):
    if not kembalikan_ke_asal:
        return Penjualan.tanggal_wib
    return func.coalesce(asal.tanggal_wib, Penjualan.tanggal_wib)


def _join_asal(db: Session, kembalikan_ke_asal: bool):
    """Kueri kejadian buku + tanggal sumber penjualan; nomor_order bukan FK dan dipasangkan secara eksplisit."""
    asal = aliased(Penjualan)
    q = db.query(Penjualan, asal.tanggal_wib.label("tanggal_penjualan_asal"))
    q = q.outerjoin(
        asal,
        and_(asal.nomor_order == Penjualan.nomor_order, asal.jenis == JENIS_PENJUALAN),
    )
    return q, asal, _tanggal_analisis(asal, kembalikan_ke_asal)


def _per_hari(db: Session, rentang: waktu.Rentang, kembalikan_ke_asal: bool = False) -> dict[date, dict]:
    """Agregat dua kueri terpisah (item dan baris buku), dikelompokkan menurut tanggal_wib efektif.

    Ongkir dan hitungan pesanan tidak dijumlahkan setelah join ke item, supaya tidak terlipat sebanyak jumlah item.
    """
    asal = aliased(Penjualan)
    tanggal = _tanggal_analisis(asal, kembalikan_ke_asal)
    join_asal = (
        and_(asal.nomor_order == Penjualan.nomor_order, asal.jenis == JENIS_PENJUALAN)
        if kembalikan_ke_asal else None
    )

    q_item = db.query(
        tanggal.label("tanggal"),
        func.coalesce(func.sum(case((Penjualan.jenis == JENIS_PENJUALAN, PenjualanItem.jumlah * PenjualanItem.harga_satuan), else_=0)), 0),
        func.coalesce(func.sum(case((Penjualan.jenis == JENIS_PEMBATALAN, PenjualanItem.jumlah * PenjualanItem.harga_satuan), else_=0)), 0),
        func.coalesce(func.sum(PenjualanItem.jumlah), 0),
    ).join(Penjualan, Penjualan.id == PenjualanItem.penjualan_id)
    if kembalikan_ke_asal:
        q_item = q_item.outerjoin(asal, join_asal)
    q_item = q_item.filter(
        tanggal >= rentang.dari,
        tanggal < rentang.sampai_berikutnya,
    ).group_by(tanggal)

    hasil: dict[date, dict] = defaultdict(lambda: dict(METRIK_NOL))
    for hari, penjualan, pembatalan, pcs in q_item.all():
        p, b = int(penjualan), int(pembatalan)
        hasil[hari].update(penjualan=p, pembatalan=b, bersih=p + b, pcs_bersih=int(pcs))

    q_baris = db.query(
        tanggal.label("tanggal"),
        func.coalesce(func.sum(case((Penjualan.jenis == JENIS_PENJUALAN, 1), else_=0)), 0),
        func.coalesce(func.sum(case((Penjualan.jenis == JENIS_PEMBATALAN, 1), else_=0)), 0),
        func.coalesce(func.sum(Penjualan.ongkir), 0),
        func.coalesce(func.sum(case((Penjualan.catatan == laporan_buku.CATATAN_ISI_ULANG, 1), else_=0)), 0),
    )
    if kembalikan_ke_asal:
        q_baris = q_baris.outerjoin(asal, join_asal)
    q_baris = q_baris.filter(
        tanggal >= rentang.dari,
        tanggal < rentang.sampai_berikutnya,
    ).group_by(tanggal)

    for hari, terjual, dibatalkan, ongkir, jumlah_perkiraan in q_baris.all():
        nilai = hasil[hari]
        nilai.update(
            pesanan_terjual=int(terjual),
            pesanan_dibatalkan=int(dibatalkan),
            jumlah_pesanan_perkiraan=int(jumlah_perkiraan),
            ongkir=int(ongkir),
            total_diterima=nilai["bersih"] + int(ongkir),
            perkiraan=int(jumlah_perkiraan) > 0,
        )

    # Hari yang hanya muncul di kueri item (misalnya baris buku uji tanpa pasangan agregat) tetap konsisten.
    for nilai in hasil.values():
        nilai["total_diterima"] = nilai["bersih"] + nilai["ongkir"]
    return dict(hasil)


def _jumlah_hari(harian: dict[date, dict]) -> dict:
    hasil = dict(METRIK_NOL)
    for nilai in harian.values():
        for kunci in (
            "penjualan", "pembatalan", "ongkir", "pesanan_terjual", "pesanan_dibatalkan",
            "jumlah_pesanan_perkiraan", "pcs_bersih",
        ):
            hasil[kunci] += int(nilai[kunci])
        hasil["perkiraan"] = hasil["perkiraan"] or bool(nilai["perkiraan"])
    hasil["bersih"] = hasil["penjualan"] + hasil["pembatalan"]
    hasil["total_diterima"] = hasil["bersih"] + hasil["ongkir"]
    return hasil


def _per_varian_analisis(db: Session, rentang: waktu.Rentang, kembalikan_ke_asal: bool) -> list[dict]:
    if not kembalikan_ke_asal:
        return laporan_buku.penjualan_per_varian(db, rentang)

    asal = aliased(Penjualan)
    tanggal = func.coalesce(asal.tanggal_wib, Penjualan.tanggal_wib)
    hasil = (
        db.query(
            PenjualanItem.produk_varian_id,
            func.coalesce(func.sum(case((Penjualan.jenis == JENIS_PENJUALAN, PenjualanItem.jumlah), else_=0)), 0),
            func.coalesce(func.sum(case((Penjualan.jenis == JENIS_PEMBATALAN, PenjualanItem.jumlah), else_=0)), 0),
            func.coalesce(func.sum(case((Penjualan.jenis == JENIS_PENJUALAN, PenjualanItem.jumlah * PenjualanItem.harga_satuan), else_=0)), 0),
            func.coalesce(func.sum(case((Penjualan.jenis == JENIS_PEMBATALAN, PenjualanItem.jumlah * PenjualanItem.harga_satuan), else_=0)), 0),
        )
        .join(Penjualan, Penjualan.id == PenjualanItem.penjualan_id)
        .outerjoin(asal, and_(asal.nomor_order == Penjualan.nomor_order, asal.jenis == JENIS_PENJUALAN))
        .filter(tanggal >= rentang.dari, tanggal < rentang.sampai_berikutnya)
        .group_by(PenjualanItem.produk_varian_id)
        .all()
    )
    nama = laporan_buku._nama_varian(db, [r[0] for r in hasil])
    baris = []
    for vid, terjual, batal_pcs, penjualan, pembatalan in hasil:
        terjual, batal_pcs, penjualan, pembatalan = map(int, (terjual, batal_pcs, penjualan, pembatalan))
        nama_produk, berat = nama[vid]
        baris.append(dict(
            produk_varian_id=vid,
            nama_produk=nama_produk,
            berat=berat,
            terjual_pcs=terjual,
            pembatalan_pcs=batal_pcs,
            terjual_bersih_pcs=terjual + batal_pcs,
            penjualan=penjualan,
            pembatalan=pembatalan,
            penjualan_bersih=penjualan + pembatalan,
        ))
    total = sum(b["penjualan_bersih"] for b in baris)
    for b in baris:
        b["kontribusi_persen"] = laporan_buku.kontribusi_persen(b["penjualan_bersih"], total)
        b["total_terjual"] = b["terjual_bersih_pcs"]
        b["total_pendapatan"] = b["penjualan_bersih"]
    baris.sort(key=lambda b: (b["nama_produk"].casefold(), b["berat"], b["produk_varian_id"]))
    return baris


def _kirim_vs_ambil(db: Session, rentang: waktu.Rentang, kembalikan_ke_asal: bool) -> list[dict]:
    asal = aliased(Penjualan)
    tanggal = _tanggal_analisis(asal, kembalikan_ke_asal)
    q_item = db.query(
        Penjualan.metode,
        func.coalesce(func.sum(case((Penjualan.jenis == JENIS_PENJUALAN, PenjualanItem.jumlah * PenjualanItem.harga_satuan), else_=0)), 0),
        func.coalesce(func.sum(case((Penjualan.jenis == JENIS_PEMBATALAN, PenjualanItem.jumlah * PenjualanItem.harga_satuan), else_=0)), 0),
    ).join(Penjualan, Penjualan.id == PenjualanItem.penjualan_id)
    if kembalikan_ke_asal:
        q_item = q_item.outerjoin(asal, and_(asal.nomor_order == Penjualan.nomor_order, asal.jenis == JENIS_PENJUALAN))
    item_rows = q_item.filter(
        tanggal >= rentang.dari,
        tanggal < rentang.sampai_berikutnya,
    ).group_by(Penjualan.metode).all()

    q_baris = db.query(
        Penjualan.metode,
        func.coalesce(func.sum(Penjualan.ongkir), 0),
        func.coalesce(func.sum(case((Penjualan.jenis == JENIS_PENJUALAN, 1), else_=0)), 0),
        func.coalesce(func.sum(case((Penjualan.jenis == JENIS_PEMBATALAN, 1), else_=0)), 0),
    )
    if kembalikan_ke_asal:
        q_baris = q_baris.outerjoin(asal, and_(asal.nomor_order == Penjualan.nomor_order, asal.jenis == JENIS_PENJUALAN))
    rows_baris = q_baris.filter(
        tanggal >= rentang.dari,
        tanggal < rentang.sampai_berikutnya,
    ).group_by(Penjualan.metode).all()
    item_by_method = {r[0]: (int(r[1]), int(r[2])) for r in item_rows}
    baris_by_method = {r[0]: r for r in rows_baris}

    result = []
    for method in ("kirim", "ambil"):
        penjualan, pembatalan = item_by_method.get(method, (0, 0))
        r = baris_by_method.get(method)
        if r is None:
            ongkir = terjual = dibatalkan = 0
        else:
            _, ongkir, terjual, dibatalkan = r
        penjualan, pembatalan, ongkir = int(penjualan), int(pembatalan), int(ongkir)
        result.append({
            "metode": method,
            "pesanan_terjual": int(terjual),
            "pesanan_dibatalkan": int(dibatalkan),
            "pesanan_bersih": int(terjual) - int(dibatalkan),
            "penjualan": penjualan,
            "pembatalan": pembatalan,
            "bersih": penjualan + pembatalan,
            "ongkir": ongkir,
            "total_diterima": penjualan + pembatalan + ongkir,
        })
    return result


def _daftar_pembatalan(db: Session, rentang: waktu.Rentang, kembalikan_ke_asal: bool = False) -> list[dict]:
    q, asal, tanggal = _join_asal(db, kembalikan_ke_asal)
    rows = (
        q.filter(
            Penjualan.jenis == JENIS_PEMBATALAN,
            tanggal >= rentang.dari,
            tanggal < rentang.sampai_berikutnya,
        )
        .order_by(Penjualan.tanggal_wib.desc(), Penjualan.id.desc())
        .all()
    )
    nomor = [p.nomor_order for p, _ in rows]
    pelaku_riwayat: dict[int, str] = {}
    if nomor:
        for order_id, oleh in (
            db.query(RiwayatStatusOrder.nomor_order, RiwayatStatusOrder.oleh)
            .filter(RiwayatStatusOrder.nomor_order.in_(nomor), RiwayatStatusOrder.ke_tahap == "dibatalkan")
            .order_by(RiwayatStatusOrder.id)
            .all()
        ):
            pelaku_riwayat[order_id] = oleh

    result = []
    for p, tanggal_asal in rows:
        alasan_kode = p.alasan_kode or "tidak_dicatat"
        # Nilai produk mengikuti definisi P5: jumlah x harga_satuan item buku, bukan kolom subtotal.
        nilai_produk = abs(sum(int(item.jumlah) * int(item.harga_satuan) for item in p.items))
        nilai_ongkir = abs(int(p.ongkir))
        result.append({
            "nomor_order": p.nomor_order,
            "tanggal_penjualan_asal": tanggal_asal,
            "tanggal_batal": p.tanggal_wib,
            "nilai": {
                "produk": nilai_produk,
                "ongkir": nilai_ongkir,
                "total_diterima": nilai_produk + nilai_ongkir,
            },
            "alasan": {"kode": alasan_kode, "keterangan": p.alasan},
            "alasan_kode": alasan_kode,
            "stok_dikembalikan": p.stok_dikembalikan,
            "dibatalkan_oleh": p.dibuat_oleh or pelaku_riwayat.get(p.nomor_order),
        })
    return result


def _ringkasan_pembatalan(db: Session, rentang: waktu.Rentang, daftar: list[dict], kembalikan_ke_asal: bool) -> dict:
    total_nilai = sum(row["nilai"]["total_diterima"] for row in daftar)
    # Denominator = penjualan produk bruto (jumlah x harga item) + ongkir bruto di rentang yang sama.
    # Dua kueri terpisah agar ongkir tidak berlipat akibat join ke penjualan_item (aturan P5).
    asal = aliased(Penjualan)
    tanggal = _tanggal_analisis(asal, kembalikan_ke_asal)
    q_produk = (
        db.query(func.coalesce(func.sum(PenjualanItem.jumlah * PenjualanItem.harga_satuan), 0))
        .join(Penjualan, Penjualan.id == PenjualanItem.penjualan_id)
    )
    q_ongkir = db.query(func.coalesce(func.sum(Penjualan.ongkir), 0))
    if kembalikan_ke_asal:
        q_produk = q_produk.outerjoin(asal, and_(asal.nomor_order == Penjualan.nomor_order, asal.jenis == JENIS_PENJUALAN))
        q_ongkir = q_ongkir.outerjoin(asal, and_(asal.nomor_order == Penjualan.nomor_order, asal.jenis == JENIS_PENJUALAN))
    filter_rentang = (
        Penjualan.jenis == JENIS_PENJUALAN,
        tanggal >= rentang.dari,
        tanggal < rentang.sampai_berikutnya,
    )
    penjualan_produk = int(q_produk.filter(*filter_rentang).scalar() or 0)
    ongkir_bruto = int(q_ongkir.filter(*filter_rentang).scalar() or 0)
    penjualan_bruto = penjualan_produk + ongkir_bruto

    alasan_counts: dict[str, int] = defaultdict(int)
    for row in daftar:
        alasan_counts[row["alasan_kode"]] += 1
    alasan_terbanyak = None
    if alasan_counts:
        kode, jumlah = sorted(alasan_counts.items(), key=lambda item: (-item[1], item[0]))[0]
        alasan_terbanyak = {"kode": kode, "jumlah": jumlah}

    return {
        "jumlah": len(daftar),
        "total_nilai": total_nilai,
        "persentase_terhadap_penjualan": laporan_buku.kontribusi_persen(total_nilai, penjualan_bruto),
        "alasan_terbanyak": alasan_terbanyak,
        "dasar_persentase": "total_diterima_penjualan_bruto_produk_dan_ongkir",
    }


def daftar_pembatalan(db: Session, rentang: waktu.Rentang, kembalikan_ke_asal: bool = False) -> dict:
    daftar = _daftar_pembatalan(db, rentang, kembalikan_ke_asal)
    return {
        "dari": rentang.dari,
        "sampai": rentang.sampai,
        "data": daftar,
        "ringkasan": _ringkasan_pembatalan(db, rentang, daftar, kembalikan_ke_asal),
        "analisis": penanda_analisis(kembalikan_ke_asal),
    }


def _baris_bulanan(angka: dict | None, bulan: str, status: str, tahun_lalu: dict | None = None, analisis: dict | None = None) -> dict:
    nilai = dict(angka) if angka is not None else {
        k: None for k in METRIK_NOL
    }
    hasil = {"bulan": bulan, **nilai, "status": status}
    if tahun_lalu is not None:
        hasil["tahun_lalu"] = dict(tahun_lalu)
    if analisis is not None:
        hasil["analisis"] = dict(analisis)
    return hasil


def penjualan_bulanan(
    db: Session,
    tahun: int,
    hari_ini: date,
    sertakan_tahun_lalu: bool = False,
    kembalikan_ke_asal: bool = False,
) -> dict:
    dari = date(tahun, 1, 1)
    sampai = date(tahun, 12, 31)
    angka_harian = _per_hari(db, waktu.Rentang("tahun-kalender", dari, sampai), kembalikan_ke_asal)
    tahun_lalu_harian = None
    if sertakan_tahun_lalu:
        tahun_lalu_harian = _per_hari(
            db,
            waktu.Rentang("tahun-kalender", date(tahun - 1, 1, 1), date(tahun - 1, 12, 31)),
            kembalikan_ke_asal,
        )
    pertama = db.query(func.min(Penjualan.tanggal_wib)).scalar()
    bulan_pertama = (pertama.year, pertama.month) if pertama else None
    bulan_sekarang = (hari_ini.year, hari_ini.month)
    rows = []
    for nomor_bulan in range(1, 13):
        awal = (tahun, nomor_bulan)
        akhir = calendar.monthrange(tahun, nomor_bulan)[1]
        month_start = date(tahun, nomor_bulan, 1)
        if awal > bulan_sekarang:
            status = STATUS_BELUM_TERJADI
            nilai = None
        elif awal == bulan_sekarang:
            status = STATUS_BERJALAN
            nilai = _jumlah_hari({d: v for d, v in angka_harian.items() if month_start <= d <= date(tahun, nomor_bulan, akhir)})
        elif bulan_pertama is None or awal < bulan_pertama:
            status = STATUS_BELUM_ADA_DATA
            nilai = None
        else:
            status = STATUS_SELESAI
            nilai = _jumlah_hari({d: v for d, v in angka_harian.items() if month_start <= d <= date(tahun, nomor_bulan, akhir)})

        pembanding = None
        if tahun_lalu_harian is not None:
            bulan_lalu_angka = _jumlah_hari({
                d: v for d, v in tahun_lalu_harian.items()
                if d.month == nomor_bulan
            })
            pembanding = bulan_lalu_angka
        rows.append(_baris_bulanan(
            nilai,
            f"{tahun:04d}-{nomor_bulan:02d}",
            status,
            tahun_lalu=pembanding,
            analisis=penanda_analisis(kembalikan_ke_asal),
        ))

    # Bukti tutup bulan tidak menggantikan hitung ulang: selalu hitung checksum dari buku saat laporan dibuka.
    from app import rekap_bulanan
    bukti = {
        b.bulan: b for b in db.query(RekapBulanan).filter(
            RekapBulanan.bulan >= f"{tahun:04d}-01",
            RekapBulanan.bulan <= f"{tahun:04d}-12",
        ).all()
    }
    for row in rows:
        rekap = bukti.get(row["bulan"])
        if rekap is None:
            row["rekap_cocok"] = None
            row["rekap_peringatan"] = False
            row["rekap_beku"] = None
            continue
        try:
            draf_sekarang = rekap_bulanan.draf_bulan(db, row["bulan"], hari_ini=hari_ini)
            cocok = rekap_bulanan.cocok_dengan_rekap(draf_sekarang, rekap)
        except (ValueError, RuntimeError):
            cocok = False
        row["status"] = STATUS_DITUTUP
        row["ditutup_pada"] = waktu.ke_wib(rekap.ditutup_pada).isoformat(timespec="seconds") + "+07:00"
        row["ditutup_oleh"] = rekap.ditutup_oleh
        row["rekap_cocok"] = cocok
        row["rekap_peringatan"] = not cocok
        row["rekap_beku"] = {k: int(getattr(rekap, k) or 0) for k in (
            "penjualan", "pembatalan", "bersih", "ongkir", "total_diterima",
            "pesanan_terjual", "pesanan_dibatalkan", "pcs_bersih",
        )}

    # Persentase pembanding dihitung di server (aturan P5); frontend hanya menampilkan arah dan angka.
    bulan_sebelumnya_desember = None
    if tahun_lalu_harian is not None:
        bulan_sebelumnya_desember = _jumlah_hari({
            d: v for d, v in tahun_lalu_harian.items() if d.month == 12
        })["bersih"]
    for indeks, row in enumerate(rows):
        sekarang = row.get("bersih")
        if indeks > 0:
            sebelumnya = rows[indeks - 1].get("bersih")
        else:
            sebelumnya = bulan_sebelumnya_desember
        row["pembanding_bulan_lalu"] = sebelumnya
        row["perubahan_bulan_lalu_persen"] = (
            laporan_buku.perubahan_persen(sekarang, sebelumnya)
            if sekarang is not None and sebelumnya is not None else None
        )
        pembanding_tahun = row.get("tahun_lalu")
        row["perubahan_tahun_lalu_persen"] = (
            laporan_buku.perubahan_persen(sekarang, pembanding_tahun["bersih"])
            if sekarang is not None and pembanding_tahun is not None else None
        )

    # Ringkasan tahunan membandingkan bulan-bulan yang sudah memiliki data; bulan mendatang dan
    # bulan sebelum buku pertama tidak ikut menjadi nol palsu.
    bulan_terhitung = [row for row in rows if row.get("bersih") is not None]
    total_bersih = sum(int(row["bersih"]) for row in bulan_terhitung)
    rata_rata = laporan_buku.rata_rata_bulat(total_bersih, len(bulan_terhitung))
    terbaik = max(bulan_terhitung, key=lambda row: (int(row["bersih"]), row["bulan"])) if bulan_terhitung else None
    bulan_pembanding = [row for row in bulan_terhitung if row.get("tahun_lalu") is not None]
    total_tahun_lalu = sum(int(row["tahun_lalu"]["bersih"]) for row in bulan_pembanding)
    ringkasan_tahun = {
        "bersih": total_bersih if bulan_terhitung else None,
        "bulan_terhitung": len(bulan_terhitung),
        "rata_rata_per_bulan": rata_rata,
        "bulan_terbaik": (
            {"bulan": terbaik["bulan"], "bersih": terbaik["bersih"]} if terbaik else None
        ),
        "tahun_lalu_bersih": total_tahun_lalu if bulan_pembanding else None,
        "bulan_dibandingkan": len(bulan_pembanding),
        "perubahan_tahun_lalu_persen": (
            laporan_buku.perubahan_persen(total_bersih, total_tahun_lalu)
            if bulan_pembanding else None
        ),
    }
    return {
        "tahun": tahun,
        # Sumber kalender untuk default dan daftar tahun frontend; jangan memakai jam komputer admin.
        "hari_ini": hari_ini.isoformat(),
        "data": rows,
        "ringkasan_tahun": ringkasan_tahun,
        "analisis": penanda_analisis(kembalikan_ke_asal),
    }


def rincian_bulan(db: Session, tahun: int, bulan: int, hari_ini: date, kembalikan_ke_asal: bool = False) -> dict:
    rentang = _rentang_bulan(tahun, bulan)
    harian_db = _per_hari(db, rentang, kembalikan_ke_asal)
    harian = []
    for nomor_hari in range(1, rentang.sampai.day + 1):
        tanggal = date(tahun, bulan, nomor_hari)
        nilai = dict(harian_db.get(tanggal, METRIK_NOL))
        harian.append({"tanggal": tanggal, **nilai})

    varian = _per_varian_analisis(db, rentang, kembalikan_ke_asal)
    produk: dict[str, dict] = {}
    for row in varian:
        nama = row["nama_produk"]
        p = produk.setdefault(nama, {
            "nama_produk": nama,
            "terjual_pcs": 0,
            "pembatalan_pcs": 0,
            "terjual_bersih_pcs": 0,
            "penjualan": 0,
            "pembatalan": 0,
            "penjualan_bersih": 0,
        })
        for k in ("terjual_pcs", "pembatalan_pcs", "terjual_bersih_pcs", "penjualan", "pembatalan", "penjualan_bersih"):
            p[k] += row[k]
    terlaris = sorted(
        produk.values(),
        key=lambda p: (-p["terjual_pcs"], -p["penjualan"], p["nama_produk"].casefold()),
    )[:5]

    pembatalan = _daftar_pembatalan(db, rentang, kembalikan_ke_asal)
    prev_start = date(tahun - 1, 12, 1) if bulan == 1 else date(tahun, bulan - 1, 1)
    prev_year, prev_month = prev_start.year, prev_start.month
    pembanding_range = _rentang_bulan(prev_year, prev_month)
    pembanding = _jumlah_hari(_per_hari(db, pembanding_range, kembalikan_ke_asal))
    sekarang = _jumlah_hari(harian_db)
    return {
        "bulan": f"{tahun:04d}-{bulan:02d}",
        "rentang": {"dari": rentang.dari, "sampai": rentang.sampai},
        "per_varian": varian,
        "terlaris": terlaris,
        "kirim_vs_ambil": _kirim_vs_ambil(db, rentang, kembalikan_ke_asal),
        "harian": harian,
        "pembatalan": pembatalan,
        "pembanding": {
            "bulan": f"{prev_year:04d}-{prev_month:02d}",
            **pembanding,
            "perubahan_persen": laporan_buku.perubahan_persen(sekarang["bersih"], pembanding["bersih"]),
        },
        "status": "berjalan" if (tahun, bulan) == (hari_ini.year, hari_ini.month) else ("belum_terjadi" if (tahun, bulan) > (hari_ini.year, hari_ini.month) else "selesai"),
        "analisis": penanda_analisis(kembalikan_ke_asal),
    }
