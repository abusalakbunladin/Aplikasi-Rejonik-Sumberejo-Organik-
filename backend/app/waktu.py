"""Waktu untuk kode laporan dan buku penjualan.

Database menyimpan waktu sebagai DateTime NAIF yang isinya UTC (lihat models.py). WIB = UTC+7 TETAP (Indonesia
tidak memakai waktu musim panas), jadi cukup `timezone(timedelta(hours=7))`; sengaja TIDAK memakai zoneinfo/tzdata
karena mesin dev Windows dan requirements.txt tidak memuatnya.

Dua aturan yang dipegang kode baru:
- Panggil `waktu.sekarang_utc()` lewat modulnya (`from app import waktu`), bukan `from app.waktu import sekarang_utc`,
  supaya tes bisa membekukan waktu dengan `monkeypatch.setattr(waktu, "sekarang_utc", lambda: ...)`.
- Batas periode memakai `>= awal` dan `< akhir` yang dihitung dari tanggal WIB ke UTC naif (`batas_hari_wib_ke_utc`);
  jangan membungkus kolom dengan fungsi zona di WHERE, karena indeks tidak akan terpakai.
"""
import calendar
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, timezone

WIB = timezone(timedelta(hours=7))
_SELISIH_WIB = timedelta(hours=7)


def sekarang_utc() -> datetime:
    """Waktu sekarang sebagai UTC naif, tanpa mikrodetik.

    Mikrodetik dibuang karena kolom DATETIME MySQL tanpa pecahan detik MEMBULATKAN (bukan memotong) nilai yang dikirim:
    23:59:59.7 WIB akan tersimpan 00:00:00 hari berikutnya, sementara `tanggal_wib` yang dihitung di Python masih hari
    sebelumnya. Dengan detik bulat, waktu yang tersimpan selalu sama dengan yang dipakai menghitung tanggal.
    """
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


def ke_wib(waktu_utc_naif: datetime) -> datetime:
    """UTC naif (isi kolom database) -> waktu dinding WIB, juga naif."""
    return waktu_utc_naif + _SELISIH_WIB


def tanggal_wib(waktu_utc_naif: datetime) -> date:
    """Tanggal kalender WIB dari UTC naif. 00.00-06.59 WIB masih tanggal WIB yang bersangkutan, bukan hari sebelumnya."""
    return ke_wib(waktu_utc_naif).date()


def awal_hari_wib_ke_utc(hari: date) -> datetime:
    """Awal hari WIB (00.00.00) sebagai UTC naif: batas `>=` untuk kueri."""
    return datetime.combine(hari, time.min) - _SELISIH_WIB


def batas_hari_wib_ke_utc(dari: date, sampai: date) -> tuple[datetime, datetime]:
    """Rentang tanggal WIB yang INKLUSIF di kedua ujung -> (awal, akhir) UTC naif untuk `>= awal` dan `< akhir`."""
    return awal_hari_wib_ke_utc(dari), awal_hari_wib_ke_utc(sampai + timedelta(days=1))


# ---------------------------------------------------------------- periode laporan (P5)
# Semua perhitungan periode memakai TANGGAL WIB (kolom `penjualan.tanggal_wib`), bukan jam peramban: "hari ini" ditentukan
# server dari `sekarang_utc()`. Rentang selalu INKLUSIF di kedua ujung; kueri memakai `>= dari` dan `< sampai + 1 hari`.
PRESET_PERIODE = ("hari-ini", "7-hari", "bulan-ini", "bulan-lalu", "tahun-ini")
PERIODE_BAWAAN = "bulan-ini"
PERIODE_KUSTOM = "kustom"
MAKS_HARI_PERIODE = 366
# Batas wajar tanggal masukan: mencegah OverflowError (tanggal terkecil/terbesar) saat menghitung pembanding atau `sampai + 1 hari`.
TANGGAL_TERAWAL = date(2000, 1, 1)
TANGGAL_TERAKHIR = date(2100, 12, 31)

# Nilai `bandingkan` pada respons ringkasan: cara pembanding dibentuk.
BANDING_TANGGAL_SAMA_BULAN_LALU = "tanggal-sama-bulan-lalu"
BANDING_TANGGAL_SAMA_TAHUN_LALU = "tanggal-sama-tahun-lalu"
BANDING_BULAN_SEBELUMNYA = "bulan-sebelumnya"
BANDING_PERIODE_SEBELUMNYA = "periode-sebelumnya"


@dataclass(frozen=True)
class Rentang:
    """Rentang tanggal WIB yang INKLUSIF di kedua ujung. `nama` = nama preset atau "kustom"."""

    nama: str
    dari: date
    sampai: date

    @property
    def jumlah_hari(self) -> int:
        return (self.sampai - self.dari).days + 1

    @property
    def sampai_berikutnya(self) -> date:
        """Batas atas EKSKLUSIF untuk kueri: `tanggal_wib < sampai_berikutnya`."""
        return self.sampai + timedelta(days=1)


def _hari_dalam_bulan(tahun: int, bulan: int) -> int:
    return calendar.monthrange(tahun, bulan)[1]


def _bulan_sebelumnya(hari: date) -> tuple[int, int]:
    return (hari.year - 1, 12) if hari.month == 1 else (hari.year, hari.month - 1)


def rentang_preset(nama: str, hari_ini: date) -> Rentang:
    """Terjemahkan preset ke rentang tanggal WIB. `hari_ini` = tanggal WIB menurut server (`tanggal_wib(sekarang_utc())`; pemanggil
    membaca jam SEKALI supaya seluruh respons konsisten).

    - hari-ini: hari ini saja.
    - 7-hari: tujuh hari kalender berakhir hari ini (hari ini dan enam hari sebelumnya).
    - bulan-ini: tanggal 1 sampai HARI INI (bulan berjalan; hari yang belum terjadi tidak ikut).
    - bulan-lalu: tanggal 1 sampai tanggal terakhir bulan sebelumnya.
    - tahun-ini: 1 Januari sampai hari ini.
    """
    h = hari_ini
    if nama == "hari-ini":
        return Rentang(nama, h, h)
    if nama == "7-hari":
        return Rentang(nama, h - timedelta(days=6), h)
    if nama == "bulan-ini":
        return Rentang(nama, h.replace(day=1), h)
    if nama == "bulan-lalu":
        tahun, bulan = _bulan_sebelumnya(h)
        return Rentang(nama, date(tahun, bulan, 1), date(tahun, bulan, _hari_dalam_bulan(tahun, bulan)))
    if nama == "tahun-ini":
        return Rentang(nama, date(h.year, 1, 1), h)
    raise ValueError(f"Periode tidak dikenal: {nama!r}. Pilihan: {', '.join(PRESET_PERIODE)}.")


def rentang_kustom(dari: date, sampai: date) -> Rentang:
    """Rentang buatan pemakai. ValueError (pesannya siap ditampilkan) bila tidak sah: dari setelah sampai,
    lebih dari 366 hari, atau tanggal di luar 2000-2100."""
    if dari > sampai:
        raise ValueError("Tanggal `dari` tidak boleh setelah `sampai`.")
    if dari < TANGGAL_TERAWAL or sampai > TANGGAL_TERAKHIR:
        raise ValueError(f"Tanggal harus antara {TANGGAL_TERAWAL.isoformat()} dan {TANGGAL_TERAKHIR.isoformat()}.")
    rentang = Rentang(PERIODE_KUSTOM, dari, sampai)
    if rentang.jumlah_hari > MAKS_HARI_PERIODE:
        raise ValueError(f"Rentang maksimum {MAKS_HARI_PERIODE} hari (diminta {rentang.jumlah_hari} hari).")
    return rentang


def rentang_pembanding(rentang: Rentang) -> tuple[str, Rentang]:
    """Rentang pembanding beserta nama caranya (nilai `bandingkan`).

    - bulan-ini: tanggal yang sama bulan lalu (1 sampai tanggal yang sama; dipotong ke tanggal terakhir bila bulan lalu lebih pendek,
      mis. 31 Maret dibanding 1-28 Februari).
    - 7-hari, hari-ini, dan kustom: rentang sama panjang TEPAT sebelumnya.
    - bulan-lalu: bulan kalender sebelumnya (utuh).
    - tahun-ini: 1 Januari sampai tanggal yang sama tahun lalu (29 Februari menjadi 28 Februari).
    """
    if rentang.nama == "bulan-ini":
        tahun, bulan = _bulan_sebelumnya(rentang.sampai)
        akhir = min(rentang.sampai.day, _hari_dalam_bulan(tahun, bulan))
        return BANDING_TANGGAL_SAMA_BULAN_LALU, Rentang("bulan-lalu", date(tahun, bulan, 1), date(tahun, bulan, akhir))
    if rentang.nama == "bulan-lalu":
        tahun, bulan = _bulan_sebelumnya(rentang.dari)
        return BANDING_BULAN_SEBELUMNYA, Rentang("bulan-lalu", date(tahun, bulan, 1), date(tahun, bulan, _hari_dalam_bulan(tahun, bulan)))
    if rentang.nama == "tahun-ini":
        tahun = rentang.sampai.year - 1
        akhir = date(tahun, rentang.sampai.month, min(rentang.sampai.day, _hari_dalam_bulan(tahun, rentang.sampai.month)))
        return BANDING_TANGGAL_SAMA_TAHUN_LALU, Rentang("tahun-ini", date(tahun, 1, 1), akhir)
    n = rentang.jumlah_hari
    sebelum = rentang.dari - timedelta(days=1)
    return BANDING_PERIODE_SEBELUMNYA, Rentang(rentang.nama, sebelum - timedelta(days=n - 1), sebelum)


def iso_wib(waktu_utc_naif: datetime) -> str:
    """UTC naif -> teks ISO 8601 dengan offset, mis. `2026-11-21T09:24:00+07:00` (untuk `diperbarui_pada`)."""
    return ke_wib(waktu_utc_naif).replace(tzinfo=WIB).isoformat()
