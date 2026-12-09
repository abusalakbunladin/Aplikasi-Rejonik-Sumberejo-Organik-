"""Tugas harian "tutup hari": `python manage.py tutup-hari`.

DIJALANKAN SEKALI PER HARI oleh timer systemd (deploy/rejonik-tutup-hari.timer, 00.05 WIB), bukan oleh worker Uvicorn.
Tugas berkala kedaluwarsa pesanan memiliki timer systemd tersendiri (deploy/rejonik-kedaluwarsa.timer), bukan loop di
lifecycle aplikasi web. Aplikasi web tidak pernah mengimpor modul ini.

Perintahnya adalah DAFTAR LANGKAH (`LANGKAH`) yang dijalankan berurutan. Menambah pekerjaan harian baru (mis. pemeriksaan
konsistensi di P14) cukup dengan satu fungsi baru di bawah langkah snapshot:

    @langkah("periksa-konsistensi")
    def periksa_konsistensi(konteks: Konteks) -> str:
        ...                      # kembalikan ringkasan satu baris; lempar galat bila langkah gagal
        return "buku dan stok cocok"

Aturan langkah:
- IDEMPOTEN: perintah boleh dijalankan berkali-kali pada hari yang sama (timer, catch-up setelah server hidup lagi, dan
  tangan manusia), dan dua proses boleh berjalan bersamaan.
- Memakai `konteks.sekarang` / `konteks.hari_ini` (dibaca SEKALI di awal lewat `waktu.sekarang_utc()`), bukan membaca jam
  sendiri, supaya semua langkah satu run sepakat soal "kapan" dan tes bisa membekukan waktu.
- Satu langkah yang gagal TIDAK menghentikan langkah lain (galatnya dicatat dan kode keluar perintah menjadi 1, jadi
  systemd menandai unitnya gagal). Tiap langkah mengurus transaksinya sendiri.
- Hasil yang dibutuhkan langkah sesudahnya dititipkan di `konteks.data[nama_langkah]`.
"""
import logging
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy import func, inspect, text
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.exc import OperationalError

from app import waktu
from app.database import SessionLocal, engine
from app.models import Pengaturan, Produk, ProdukVarian, SnapshotStok

logger = logging.getLogger(__name__)

# Baris snapshot disebut SUSULAN bila diambil lebih dari ini setelah hari yang bersangkutan berakhir. Jadwal normal
# 00.05 WIB (lima menit sesudah hari berakhir) dan catch-up segera setelah server hidup lagi masih "tepat waktu"; lebih
# lambat dari ini, stok yang dibaca sudah bukan stok akhir hari itu lagi.
TOLERANSI_TEPAT_WAKTU = timedelta(hours=1)

# Tanggal WIB terakhir yang sudah selesai ditutup (ISO, mis. 2026-11-22), di tabel `pengaturan`. Dicatat walau katalog
# kosong pada hari itu, supaya varian yang dibuat KEMUDIAN tidak ikut masuk ke hari-hari yang sudah lewat. Ditulis satu
# transaksi dengan foto-fotonya.
KUNCI_TERAKHIR_DITUTUP = "tutup_hari_terakhir"

UKURAN_POTONGAN = 500  # baris per INSERT
KODE_KEBUNTUAN, KODE_TUNGGU_HABIS = 1213, 1205  # galat MySQL: deadlock, lock wait timeout
PERCOBAAN_MAKS = 3

TABEL_WAJIB = (
    "snapshot_stok", "pengaturan", "produk_varian", "produk", "hasil_pemeriksaan", "rekap_bulanan",
    "penjualan", "penjualan_item", "orders", "riwayat_status_order",
)


# ---------------------------------------------------------------- kerangka langkah
@dataclass
class Konteks:
    """Keadaan satu kali jalan. `sekarang` dibaca sekali di awal dan dipakai semua langkah."""

    sekarang: datetime  # UTC naif tanpa mikrodetik (waktu.sekarang_utc())
    hari_ini: date  # tanggal WIB dari `sekarang`; hari ini BELUM berakhir, jadi tidak pernah ditutup
    data: dict = field(default_factory=dict)  # titipan hasil antar langkah, kunci = nama langkah

    @property
    def kemarin(self) -> date:
        return self.hari_ini - timedelta(days=1)


@dataclass(frozen=True)
class Langkah:
    nama: str
    fungsi: Callable[[Konteks], str]


@dataclass
class HasilLangkah:
    nama: str
    berhasil: bool
    ringkasan: str


LANGKAH: list[Langkah] = []  # urutan jalan = urutan didaftarkan (urutan definisi di berkas ini)


def langkah(nama: str):
    """Pembungkus: daftarkan fungsi `fungsi(konteks) -> str` sebagai langkah tutup-hari."""

    def hias(fungsi: Callable[[Konteks], str]):
        LANGKAH.append(Langkah(nama, fungsi))
        return fungsi

    return hias


def buat_konteks() -> Konteks:
    sekarang = waktu.sekarang_utc()
    return Konteks(sekarang=sekarang, hari_ini=waktu.tanggal_wib(sekarang))


def jalankan_semua(konteks: Konteks | None = None, daftar: Sequence[Langkah] | None = None) -> list[HasilLangkah]:
    """Jalankan semua langkah berurutan. Langkah yang gagal dicatat dan tidak menghentikan langkah berikutnya."""
    konteks = konteks or buat_konteks()
    hasil = []
    for l in LANGKAH if daftar is None else daftar:
        try:
            hasil.append(HasilLangkah(l.nama, True, l.fungsi(konteks)))
        except Exception as e:
            logger.exception("Langkah tutup-hari '%s' gagal", l.nama)
            hasil.append(HasilLangkah(l.nama, False, f"{type(e).__name__}: {str(e).splitlines()[0][:200] if str(e) else ''}"))
    return hasil


def tabel_yang_kurang() -> list[str]:
    """Tabel yang dibutuhkan tutup-hari tetapi belum ada (database belum dimigrasi: `python manage.py siapkan`)."""
    ada = inspect(engine)
    return [t for t in TABEL_WAJIB if not ada.has_table(t)]


# ---------------------------------------------------------------- langkah 1: snapshot stok harian
@dataclass
class HasilSnapshot:
    hari: list[date]  # hari yang ditutup pada run ini (urut naik, bisa kosong)
    susulan: list[date]  # bagian dari `hari` yang ditandai susulan (selalu awalan dari `hari`)
    varian: int  # jumlah varian yang difoto
    baris_baru: int  # baris yang benar-benar ditulis run ini
    baris_sudah_ada: int  # baris yang diabaikan INSERT IGNORE (sudah ditulis proses lain)
    terakhir_sebelumnya: date | None  # hari terakhir yang tertutup sebelum run ini


def terakhir_ditutup(db) -> date | None:
    """Hari WIB terakhir yang sudah ditutup, atau None bila belum pernah.

    Sumber kebenarannya penanda di `pengaturan`: ia ditulis dalam SATU transaksi dengan foto-fotonya, jadi penanda = "semua
    varian pada hari-hari sampai tanggal ini sudah difoto". Foto terakhir hanya cadangan bila penanda hilang/rusak. Sengaja
    BUKAN "yang terbaru dari keduanya": satu baris foto yang tertulis sendirian (mis. disisipkan tangan) tidak boleh membuat
    harinya dianggap tertutup dan varian lain tidak pernah difoto."""
    catatan = db.get(Pengaturan, KUNCI_TERAKHIR_DITUTUP)
    if catatan is not None and catatan.nilai:
        try:
            return date.fromisoformat(catatan.nilai.strip())
        except ValueError:
            pass  # penanda rusak: jatuh ke foto terakhir
    return db.query(func.max(SnapshotStok.tanggal_wib)).scalar()


def hari_yang_ditutup(terakhir: date | None, hari_ini: date) -> list[date]:
    """Hari yang belum diproses sejak run terakhir yang berhasil (`terakhir`), sampai KEMARIN (hari ini belum berakhir).

    Belum pernah ada run: hanya kemarin. Hari sebelum tutup-hari pertama tidak pernah dikarang: stoknya memang tidak
    tercatat di mana pun."""
    kemarin = hari_ini - timedelta(days=1)
    mulai = kemarin if terakhir is None else terakhir + timedelta(days=1)
    jumlah = (kemarin - mulai).days + 1
    return [mulai + timedelta(days=i) for i in range(jumlah)] if jumlah > 0 else []


def _susulan(hari: date, sekarang: datetime) -> bool:
    akhir_hari = waktu.awal_hari_wib_ke_utc(hari + timedelta(days=1))  # 00.00 WIB hari berikutnya, dalam UTC naif
    return sekarang > akhir_hari + TOLERANSI_TEPAT_WAKTU


def _geser_penanda(db, hari: date) -> None:
    """Majukan penanda 'terakhir ditutup' (tidak pernah mundur, aman bila dua proses menulis serentak). Tanggal ISO
    sebanding secara urutan huruf. Parameter dipakai dua kali (bukan VALUES()) supaya jalan di MySQL maupun MariaDB."""
    db.execute(
        text(
            "INSERT INTO pengaturan (kunci, nilai) VALUES (:kunci, :nilai) "
            "ON DUPLICATE KEY UPDATE nilai = IF(nilai IS NULL OR nilai < :nilai, :nilai, nilai)"
        ),
        {"kunci": KUNCI_TERAKHIR_DITUTUP, "nilai": hari.isoformat()},
    )


def _tutup_sekali(konteks: Konteks) -> HasilSnapshot:
    with SessionLocal() as db:
        terakhir_sebelumnya = terakhir_ditutup(db)
        hari = hari_yang_ditutup(terakhir_sebelumnya, konteks.hari_ini)
        if not hari:
            return HasilSnapshot([], [], 0, 0, 0, terakhir_sebelumnya)

        # Satu SELECT = satu pandangan stok yang konsisten. `produk_varian.stok` boleh NULL di database, sedangkan kolom foto
        # NOT NULL: diubah jadi 0 di sini secara eksplisit (INSERT IGNORE pun akan mengubahnya jadi 0, tetapi diam-diam
        # dan bergantung pada mode SQL server; jangan menyandarkan datanya pada itu).
        daftar = (
            db.query(ProdukVarian.id, Produk.nama, ProdukVarian.berat, ProdukVarian.harga, ProdukVarian.stok)
            .join(Produk, Produk.id == ProdukVarian.produk_id)
            .order_by(ProdukVarian.id)
            .all()
        )
        susulan = [h for h in hari if _susulan(h, konteks.sekarang)]
        penanda_susulan = set(susulan)

        baru = diharapkan = 0
        for h in hari:  # urutan tanggal lalu id varian tetap: dua proses serentak mengunci baris dengan urutan sama
            baris = [
                dict(
                    tanggal_wib=h, produk_varian_id=v_id, nama_produk=nama, berat_kg=berat, harga=harga,
                    stok=int(stok or 0), diambil_pada=konteks.sekarang, susulan=h in penanda_susulan,
                )
                for v_id, nama, berat, harga, stok in daftar
            ]
            diharapkan += len(baris)
            for awal in range(0, len(baris), UKURAN_POTONGAN):
                potongan = baris[awal : awal + UKURAN_POTONGAN]
                # INSERT IGNORE + UNIQUE (tanggal_wib, produk_varian_id): baris yang sudah ada (run sebelumnya, atau proses
                # lain yang menulis lebih dulu) dilewati tanpa galat dan tanpa mengubah baris aslinya.
                hasil = db.execute(mysql_insert(SnapshotStok.__table__).prefix_with("IGNORE").values(potongan))
                baru += max(hasil.rowcount, 0)
        _geser_penanda(db, hari[-1])  # satu transaksi dengan foto-fotonya: penanda tidak pernah mendahului datanya
        db.commit()
    return HasilSnapshot(hari, susulan, len(daftar), baru, diharapkan - baru, terakhir_sebelumnya)


def _ulang_bila_kebuntuan(fungsi: Callable[[], HasilSnapshot]) -> HasilSnapshot:
    """Dua proses yang menulis baris yang sama bisa saling menunggu (deadlock/lock wait). Seluruh langkah aman diulang."""
    for percobaan in range(1, PERCOBAAN_MAKS + 1):
        try:
            return fungsi()
        except OperationalError as e:
            kode = e.orig.args[0] if e.orig is not None and e.orig.args else None
            if kode not in (KODE_KEBUNTUAN, KODE_TUNGGU_HABIS) or percobaan == PERCOBAAN_MAKS:
                raise
            logger.warning("snapshot-stok: galat MySQL %s, mengulang (percobaan %s)", kode, percobaan)
            time.sleep(0.2 * percobaan)
    raise AssertionError("tidak tercapai")  # pragma: no cover


def _rentang(hari: list[date]) -> str:
    return hari[0].isoformat() if len(hari) == 1 else f"{hari[0].isoformat()} s.d. {hari[-1].isoformat()} ({len(hari)} hari)"


def _ringkas(h: HasilSnapshot) -> str:
    if not h.hari:
        akhir = h.terakhir_sebelumnya.isoformat() if h.terakhir_sebelumnya else "-"
        return f"tidak ada hari yang perlu ditutup (hari terakhir yang tertutup: {akhir})"
    teks = f"ditutup {_rentang(h.hari)}: {h.varian} varian, {h.baris_baru} baris baru"
    if h.baris_sudah_ada:
        teks += f", {h.baris_sudah_ada} baris sudah ada (ditulis proses lain)"
    if h.susulan:
        teks += f". SUSULAN {_rentang(h.susulan)}: stoknya stok saat diambil, bukan stok akhir hari itu (perkiraan)"
    return teks


@langkah("snapshot-stok")
def snapshot_stok_harian(konteks: Konteks) -> str:
    """Foto stok akhir tiap hari yang belum diproses (lihat `SnapshotStok` untuk arti kolomnya).

    Hari yang ditutup = hari setelah penanda terakhir sampai KEMARIN (WIB). Normalnya hanya kemarin, diambil sekitar 00.05
    WIB hari ini. Hari yang terlewat (server mati, tugas gagal) ikut dikejar pada run berikutnya dan ditandai `susulan`
    bila diambil lebih dari `TOLERANSI_TEPAT_WAKTU` setelah hari itu berakhir; `diambil_pada` selalu waktu sebenarnya.
    """
    hasil = _ulang_bila_kebuntuan(lambda: _tutup_sekali(konteks))
    konteks.data["snapshot-stok"] = hasil
    return _ringkas(hasil)


# ---------------------------------------------------------------- langkah 2: tujuh pemeriksaan konsistensi P14
@langkah("pemeriksaan-konsistensi")
def pemeriksaan_konsistensi_harian(konteks: Konteks) -> str:
    """Periksa buku, pembayaran, stok, snapshot, dan trigger setelah snapshot hari-hari tertutup diperbarui.

    Hasil temuan disimpan dan ditampilkan pada lencana Laporan; temuan bukan galat eksekusi tugas. Kesalahan teknis tetap
    dilempar agar `manage.py tutup-hari` mengembalikan kode 1. Satu transaksi pemeriksaan menggunakan waktu/tanggal konteks
    yang sama dengan langkah snapshot (dibaca sekali dari waktu.sekarang_utc()).
    """
    from app import pemeriksaan

    with SessionLocal() as db:
        hasil = pemeriksaan.jalankan(db, konteks.sekarang, konteks.hari_ini)
    jumlah = {status: sum(1 for h in hasil if h.status == status) for status in ("lulus", "temuan", "dilewati")}
    konteks.data["pemeriksaan-konsistensi"] = hasil
    return (
        f"{jumlah['lulus']} lulus, {jumlah['temuan']} temuan, {jumlah['dilewati']} dilewati "
        f"({len(hasil)} pemeriksaan)"
    )
