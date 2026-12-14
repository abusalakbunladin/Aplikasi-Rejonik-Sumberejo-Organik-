import re
from datetime import date, datetime, timezone
from typing import Annotated, Literal, Optional
from pydantic import BaseModel, model_validator, BeforeValidator, ConfigDict, Field, field_validator, PlainSerializer, computed_field

from app.buku_penjualan import ALASAN_PEMBATALAN
from app.status_order import tahap_order

def _tandai_utc(v):
    if isinstance(v, datetime) and v.tzinfo is None:
        return v.replace(tzinfo=timezone.utc)
    return v

WaktuUTC = Annotated[datetime, BeforeValidator(_tandai_utc)]

# Angka kg/berat di respons dibulatkan 6 desimal supaya ekor float (0.30000000000000004) tidak ikut terkirim.
Kg = Annotated[float, PlainSerializer(lambda v: round(v, 6) + 0.0, return_type=float)]

INT_MAX = 2_147_483_647
MAKS_HARGA = 10_000_000
MAKS_STOK = 1_000_000
MAKS_JUMLAH_ORDER = 1_000
MAKS_ITEM_ORDER = 50
MAKS_HAPUS_MASSAL = 500
MAKS_ONGKIR = 10_000_000

class TutupBulanRequest(BaseModel):
    checksum: str = Field(..., min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")
    konfirmasi_perkiraan: bool = False


class KategoriCreate(BaseModel):
    nama: str = Field(..., min_length=1, max_length=75, description="Nama kategori tidak boleh kosong")

    @field_validator("nama")
    @classmethod
    def nama_tidak_boleh_kosong(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Nama kategori tidak boleh kosong atau hanya berisi spasi")
        return v

class KategoriResponse(BaseModel):
    id: int
    nama: str
    model_config = ConfigDict(from_attributes=True)


class ProdukVarianCreate(BaseModel):
    produk_id: int
    berat: float = Field(..., gt=0, le=1000, allow_inf_nan=False, description="Berat dalam kg, misal 1.0, 2.5, 5.0")
    harga: int = Field(..., gt=0, le=MAKS_HARGA, description="Harga harus lebih dari 0")
    stok: int = Field(0, ge=0, le=MAKS_STOK, description="Stok tidak boleh negatif")

class ProdukVarianResponse(BaseModel):
    id: int
    produk_id: int
    berat: Kg
    harga: int
    stok: int
    model_config = ConfigDict(from_attributes=True)


class ProdukCreate(BaseModel):
    nama: str = Field(..., min_length=1, max_length=100, description="Nama produk tidak boleh kosong")
    kategori_id: Optional[int] = None
    deskripsi: Optional[str] = Field(None, max_length=5000, description="Deskripsi produk, opsional")
    gambar_id: Optional[int] = Field(None, description="ID dari POST /media, opsional")

    @field_validator("nama")
    @classmethod
    def nama_tidak_boleh_kosong(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Nama produk tidak boleh kosong atau hanya berisi spasi")
        return v
    
    @field_validator("deskripsi")
    @classmethod
    def deskripsi_kosong_jadi_none(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return v.strip() or None

class VarianUnggulanResponse(BaseModel):
    """Varian yang paling banyak terjual bersih; pilihan awal dipakai bila belum ada riwayat penjualan."""
    id: int
    berat: Kg
    harga: int
    jumlah_terjual: int = 0
    berdasarkan_pesanan: bool = False


class ProdukResponse(BaseModel):
    id: int
    nama: str
    kategori_id: Optional[int]
    deskripsi: Optional[str] = None
    gambar_id: Optional[int] = None
    gambar_url: Optional[str] = None
    gambar_alt: Optional[str] = None
    varian: list[ProdukVarianResponse] = []
    varian_terlaris: Optional[VarianUnggulanResponse] = None
    model_config = ConfigDict(from_attributes=True)

class DokumenResponse(BaseModel):
    id: int
    nama_asli: str
    mime: str
    ukuran_byte: int
    tanggal: WaktuUTC
    url_unduh: str


class MediaResponse(BaseModel):
    id: int
    nama_asli: Optional[str]
    mime: str
    ukuran_byte: int
    alt_text: Optional[str]
    tanggal: WaktuUTC
    url: str
    jumlah_dipakai: int = 0
    dipakai_di: list[str] = Field(default_factory=list)
    model_config = ConfigDict(from_attributes=True)


class MediaNamaUpdate(BaseModel):
    nama_asli: str = Field(..., min_length=1, max_length=255)


HalamanSitus = Literal["umum", "home", "produk", "keunggulan", "sertifikasi", "tentang", "kontak", "faq"]

MAKS_KUNCI_DATA = 30
MAKS_PANJANG_DATA = 2000

def _bersihkan_data(v):
    """Kolom tambahan `data`: kunci huruf kecil/angka/_, nilai teks. Nilai kosong dibuang."""
    if v is None:
        return {}
    if not isinstance(v, dict):
        raise ValueError("data harus berupa objek {kunci: teks}")
    if len(v) > MAKS_KUNCI_DATA:
        raise ValueError(f"data maksimal {MAKS_KUNCI_DATA} kolom")
    hasil = {}
    for kunci, nilai in v.items():
        if not isinstance(kunci, str) or not re.fullmatch(r"[a-z0-9_]{1,50}", kunci):
            raise ValueError(f"Nama kolom data '{kunci}' tidak valid (huruf kecil, angka, garis bawah)")
        if nilai is None:
            continue
        if not isinstance(nilai, str):
            raise ValueError(f"Nilai kolom data '{kunci}' harus teks")
        nilai = nilai.strip()
        if len(nilai) > MAKS_PANJANG_DATA:
            raise ValueError(f"Kolom data '{kunci}' maksimal {MAKS_PANJANG_DATA} karakter")
        if nilai:
            hasil[kunci] = nilai
    return hasil

class KontenCreate(BaseModel):
    halaman: HalamanSitus
    bagian: str = Field(..., min_length=1, max_length=50, pattern=r"^[a-z0-9_]+$", description="Nama bagian di halaman (lihat GET /konten/skema), misal: hero, keunggulan")
    urutan: int = Field(0, ge=0, le=10_000, description="Urutan tampil dalam satu bagian, kecil tampil duluan")
    judul: Optional[str] = Field(None, max_length=150)
    subjudul: Optional[str] = Field(None, max_length=150)
    deskripsi: Optional[str] = Field(None, max_length=5000)
    gambar_id: Optional[int] = Field(None, description="ID dari POST /media, opsional")
    gambar2_id: Optional[int] = Field(None, description="Gambar kedua (ID dari POST /media), opsional")
    dokumen_id: Optional[int] = Field(None, description="ID dokumen dari POST /dokumen, opsional")
    data: dict = Field(default_factory=dict, description="Kolom tambahan bernama, mis. {\"tautan\": \"https://...\"}")
    aktif: bool = True

    @field_validator("judul", "subjudul", "deskripsi")
    @classmethod
    def kosong_jadi_none(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return v.strip() or None

    @field_validator("data", mode="before")
    @classmethod
    def data_bersih(cls, v):
        return _bersihkan_data(v)

    @model_validator(mode="after")
    def minimal_satu_isi(self):
        if (
            self.judul is None and self.subjudul is None and self.deskripsi is None
            and self.gambar_id is None and self.gambar2_id is None and self.dokumen_id is None and not self.data
        ):
            raise ValueError("Isi minimal salah satu: judul, subjudul, deskripsi, gambar, dokumen, atau kolom tambahan")
        return self

class KontenResponse(BaseModel):
    id: int
    halaman: str
    bagian: str
    urutan: int
    judul: Optional[str]
    subjudul: Optional[str]
    deskripsi: Optional[str]
    gambar_id: Optional[int]
    gambar_url: Optional[str]
    gambar_alt: Optional[str]
    gambar2_id: Optional[int] = None
    gambar2_url: Optional[str] = None
    gambar2_alt: Optional[str] = None
    dokumen_id: Optional[int] = None
    dokumen_url: Optional[str] = None
    dokumen_nama: Optional[str] = None
    dokumen_mime: Optional[str] = None
    dokumen_ukuran: Optional[int] = None
    data: dict = Field(default_factory=dict)
    aktif: bool
    model_config = ConfigDict(from_attributes=True)

    @field_validator("data", mode="before")
    @classmethod
    def data_tidak_none(cls, v):
        return v or {}

class UrutanItem(BaseModel):
    id: int
    urutan: int = Field(..., ge=0, le=10_000)

class KontenUrutanUpdate(BaseModel):
    urutan: list[UrutanItem] = Field(..., min_length=1, max_length=500)


KONTAK_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]{2,}")
KONTAK_HP = re.compile(r"(\+62|62|0)8[1-9][0-9]{6,10}")

class PesanKontakCreate(BaseModel):
    nama: str = Field(..., min_length=1, max_length=100)
    kontak: str = Field(..., min_length=1, max_length=100, description="Email atau nomor HP/WA yang bisa dihubungi")
    subjek: Optional[str] = Field(None, max_length=150)
    pesan: str = Field(..., min_length=5, max_length=3000)
    # Kolom jebakan untuk bot: manusia tidak melihatnya (disembunyikan di halaman), bot cenderung mengisinya.
    situs_web: Optional[str] = Field(None, max_length=200)

    @field_validator("nama", "pesan")
    @classmethod
    def tidak_boleh_kosong(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Field ini tidak boleh kosong atau hanya berisi spasi")
        return v

    @field_validator("subjek")
    @classmethod
    def subjek_kosong_jadi_none(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return v.strip() or None

    @field_validator("kontak")
    @classmethod
    def kontak_email_atau_hp(cls, v: str) -> str:
        v = v.strip()
        ringkas = v.replace(" ", "").replace("-", "")
        if KONTAK_EMAIL.fullmatch(v):
            return v
        if KONTAK_HP.fullmatch(ringkas):
            return ringkas
        raise ValueError("Isi dengan email yang valid atau nomor HP/WA Indonesia, contoh: nama@email.com atau 081234567890")

class PesanKontakResponse(BaseModel):
    id: int
    nama: str
    kontak: str
    subjek: Optional[str]
    pesan: str
    tanggal: WaktuUTC
    sudah_dibaca: bool
    model_config = ConfigDict(from_attributes=True)

class PesanKontakBaca(BaseModel):
    sudah_dibaca: bool

class PemasokCreate(BaseModel):
    nama: str = Field(..., min_length=1, max_length=100, description="Nama pemasok tidak boleh kosong")
    kontak: str = Field(..., min_length=1, max_length=20, description="Kontak tidak boleh kosong")

    @field_validator("nama", "kontak")
    @classmethod
    def tidak_boleh_kosong(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Field ini tidak boleh kosong atau hanya berisi spasi")
        return v

class PemasokResponse(BaseModel):
    id: int
    nama: str
    kontak: str
    model_config = ConfigDict(from_attributes=True)


class PenerimaanCreate(BaseModel):
    pemasok_id: int
    produk_id: int = Field(..., description="Produk jadi yang akan dihasilkan dari bahan baku ini")
    berat_kg: float = Field(..., gt=0, le=1_000_000, allow_inf_nan=False, description="Berat bahan baku yang diterima, dalam kg")
    harga_per_kg: Optional[int] = Field(None, ge=0, le=INT_MAX, description="Harga beli per kg, opsional")
    catatan: Optional[str] = Field(None, max_length=250)

class PenerimaanMutuUpdate(BaseModel):
    status_mutu: Literal["lolos", "retur"]
    catatan: Optional[str] = Field(None, max_length=250)

class PenerimaanResponse(BaseModel):
    id: int
    pemasok_id: int
    produk_id: int
    berat_kg: Kg
    harga_per_kg: Optional[int]
    status_mutu: str
    catatan: Optional[str]
    tanggal: WaktuUTC
    berat_sudah_digiling: Kg
    berat_sisa_kg: Kg
    model_config = ConfigDict(from_attributes=True)


class PenggilinganCreate(BaseModel):
    penerimaan_id: int
    berat_masuk_kg: float = Field(..., gt=0, le=1_000_000, allow_inf_nan=False, description="Berat bahan baku yang digiling, dalam kg")
    berat_hasil_kg: float = Field(..., gt=0, le=1_000_000, allow_inf_nan=False, description="Berat hasil giling, dalam kg")

class PenggilinganResponse(BaseModel):
    id: int
    penerimaan_id: int
    berat_masuk_kg: Kg
    berat_hasil_kg: Kg
    tanggal: WaktuUTC
    susut_kg: Kg
    rendemen: Kg
    model_config = ConfigDict(from_attributes=True)


class PengemasanCreate(BaseModel):
    produk_varian_id: int
    jumlah_pcs: int = Field(..., gt=0, le=1_000_000, description="Jumlah kemasan yang dihasilkan")

class PengemasanResponse(BaseModel):
    id: int
    produk_varian_id: int
    jumlah_pcs: int
    tanggal: WaktuUTC
    berat_terpakai_kg: Kg
    model_config = ConfigDict(from_attributes=True)


class HasilGilingResponse(BaseModel):
    produk_id: int
    nama_produk: str
    total_digiling_kg: Kg
    sudah_dikemas_kg: Kg
    sisa_kg: Kg


class OrderItemCreate(BaseModel):
    produk_varian_id: int
    jumlah: int = Field(..., gt=0, le=MAKS_JUMLAH_ORDER, description="Jumlah order harus lebih dari 0")


def _normalisasi_telepon_pelanggan(v: str) -> str:
    v = re.sub(r"[ -]", "", v.strip())
    if not re.fullmatch(r"(\+62|62|0)8[1-9][0-9]{6,10}", v):
        raise ValueError("Masukkan nomor HP Indonesia yang valid")
    if v.startswith("+62"):
        return "0" + v[3:]
    if v.startswith("62"):
        return "0" + v[2:]
    return v


class PelangganDaftar(BaseModel):
    nama: str = Field(..., min_length=1, max_length=60)
    no_telepon: str = Field(..., min_length=10, max_length=25)
    password: str = Field(..., min_length=8, max_length=72)

    @field_validator("nama")
    @classmethod
    def nama_pelanggan_valid(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Nama tidak boleh kosong")
        return v

    @field_validator("no_telepon")
    @classmethod
    def telepon_pelanggan_valid(cls, v: str) -> str:
        return _normalisasi_telepon_pelanggan(v)

    @field_validator("password")
    @classmethod
    def kata_sandi_maksimal_72_byte(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Kata sandi maksimal 72 byte")
        return v


class PelangganMasuk(BaseModel):
    no_telepon: str = Field(..., min_length=10, max_length=25)
    password: str = Field(..., min_length=1, max_length=72)

    @field_validator("no_telepon")
    @classmethod
    def telepon_pelanggan_valid(cls, v: str) -> str:
        return _normalisasi_telepon_pelanggan(v)

    @field_validator("password")
    @classmethod
    def kata_sandi_maksimal_72_byte(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Kata sandi maksimal 72 byte")
        return v


class PermintaanResetKataSandi(BaseModel):
    no_telepon: str = Field(..., min_length=10, max_length=25)
    model_config = ConfigDict(extra="forbid")

    @field_validator("no_telepon")
    @classmethod
    def telepon_reset_valid(cls, v: str) -> str:
        return _normalisasi_telepon_pelanggan(v)


class ResetKataSandi(BaseModel):
    no_telepon: str = Field(..., min_length=10, max_length=25)
    kode_reset: str = Field(..., min_length=20, max_length=100)
    password: str = Field(..., min_length=8, max_length=72)
    model_config = ConfigDict(extra="forbid")

    @field_validator("no_telepon")
    @classmethod
    def telepon_reset_valid(cls, v: str) -> str:
        return _normalisasi_telepon_pelanggan(v)

    @field_validator("kode_reset")
    @classmethod
    def kode_reset_rapi(cls, v: str) -> str:
        return v.strip()

    @field_validator("password")
    @classmethod
    def kata_sandi_reset_maksimal_72_byte(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Kata sandi maksimal 72 byte")
        return v


class PelangganProfilUpdate(BaseModel):
    no_telepon: str = Field(..., min_length=10, max_length=25)
    password_lama: Optional[str] = Field(None, max_length=72)
    provinsi: Optional[str] = Field(None, max_length=100)
    kota: Optional[str] = Field(None, max_length=100)
    kecamatan: Optional[str] = Field(None, max_length=100)
    kode_pos: Optional[str] = Field(None, max_length=10)
    nama_jalan: Optional[str] = Field(None, max_length=250)
    detail_lainnya: Optional[str] = Field(None, max_length=250)

    @field_validator("no_telepon")
    @classmethod
    def telepon_profil_valid(cls, v: str) -> str:
        return _normalisasi_telepon_pelanggan(v)

    @field_validator("password_lama")
    @classmethod
    def kata_sandi_lama_maksimal_72_byte(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and len(v.encode("utf-8")) > 72:
            raise ValueError("Kata sandi maksimal 72 byte")
        return v

    @field_validator("provinsi", "kota", "kecamatan", "kode_pos", "nama_jalan", "detail_lainnya", mode="before")
    @classmethod
    def rapikan_alamat(cls, v):
        if isinstance(v, str):
            return v.strip() or None
        return v

    @field_validator("kode_pos")
    @classmethod
    def kode_pos_profil_valid(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not re.fullmatch(r"\d{5}", v):
            raise ValueError("Kode pos harus 5 digit angka")
        return v

    @model_validator(mode="after")
    def alamat_lengkap_atau_kosong(self):
        bagian = (self.provinsi, self.kota, self.kecamatan, self.kode_pos, self.nama_jalan, self.detail_lainnya)
        wajib = (self.provinsi, self.kota, self.kecamatan, self.kode_pos, self.nama_jalan)
        if any(bagian) and not all(wajib):
            raise ValueError("Alamat tersimpan harus memuat provinsi, kabupaten/kota, kecamatan, kode pos, dan nama jalan")
        return self


class PelangganResponse(BaseModel):
    id: int
    nama: str
    no_telepon: str
    provinsi: Optional[str] = None
    kota: Optional[str] = None
    kecamatan: Optional[str] = None
    kode_pos: Optional[str] = None
    nama_jalan: Optional[str] = None
    detail_lainnya: Optional[str] = None

    @classmethod
    def dari_model(cls, pelanggan):
        return cls(
            id=pelanggan.id,
            nama=pelanggan.nama,
            no_telepon=pelanggan.no_telepon,
            provinsi=pelanggan.provinsi,
            kota=pelanggan.kota,
            kecamatan=pelanggan.kecamatan,
            kode_pos=pelanggan.kode_pos,
            nama_jalan=pelanggan.nama_jalan,
            detail_lainnya=pelanggan.detail_lainnya,
        )

class OrderItemResponse(BaseModel):
    id: int
    produk_varian_id: int
    jumlah: int
    harga_saat_itu: int
    model_config = ConfigDict(from_attributes=True)


class OrderCekRequest(BaseModel):
    """Pencarian riwayat pesanan publik: cukup nomor telepon/WhatsApp yang dipakai saat memesan.

    Field lain (mis. `nomor_pesanan` dari frontend lama yang masih tersimpan di cache peramban) diabaikan.
    """
    no_telepon: str = Field(..., min_length=1, max_length=25)

    @field_validator("no_telepon")
    @classmethod
    def telepon_indonesia_valid(cls, v: str) -> str:
        v = v.strip().replace(" ", "").replace("-", "")
        if not re.fullmatch(r"(\+62|62|0)8[1-9][0-9]{6,10}", v):
            raise ValueError("Masukkan nomor HP Indonesia yang valid")
        return v


class OrderCekItemResponse(BaseModel):
    nama_produk: str
    berat: Optional[Kg] = None
    jumlah: int
    harga_saat_itu: int


class OrderCekResponse(BaseModel):
    """Daftar putih data minimal yang aman ditampilkan pada pencarian riwayat berdasarkan nomor telepon."""
    id: int
    tanggal: WaktuUTC
    tahap: str
    metode: str
    total: int  # total yang dibayar pembeli: subtotal produk + ongkir
    ongkir: int
    items: list[OrderCekItemResponse]

class OrderCreate(BaseModel):
    nama_pembeli: str = Field(..., min_length=1, max_length=60, description="Nama pembeli tidak boleh kosong")
    no_telepon: str = Field(..., min_length=1, max_length=25, description="Nomor telepon tidak boleh kosong")

    provinsi: Optional[str] = Field(None, max_length=100)
    kota: Optional[str] = Field(None, max_length=100)
    kecamatan: Optional[str] = Field(None, max_length=100)
    kode_pos: Optional[str] = Field(None, max_length=10)
    nama_jalan: Optional[str] = Field(None, max_length=250)
    detail_lainnya: Optional[str] = Field(None, max_length=250, description="Opsional, misal patokan/blok/no rumah")

    metode: Literal["kirim", "ambil"] = "kirim"
    items: list[OrderItemCreate] = Field(..., min_length=1, max_length=MAKS_ITEM_ORDER, description="Order harus punya minimal 1 item")

    @field_validator("nama_pembeli", "no_telepon", "provinsi", "kota", "kecamatan", "kode_pos", "nama_jalan")
    @classmethod
    def tidak_boleh_kosong(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("Field ini tidak boleh kosong atau hanya berisi spasi")
        return v

    @field_validator("kode_pos")
    @classmethod
    def kode_pos_harus_angka(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if not re.fullmatch(r"\d{5}", v):
            raise ValueError("Kode pos harus 5 digit angka, contoh: 12345")
        return v

    @field_validator("detail_lainnya")
    @classmethod
    def detail_kosong_jadi_none(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return v.strip() or None

    @field_validator("no_telepon")
    @classmethod
    def no_telepon_harus_nomor_indonesia(cls, v: str) -> str:
        v = v.replace(" ", "").replace("-", "")
        if not re.fullmatch(r"(\+62|62|0)8[1-9][0-9]{6,10}", v):
            raise ValueError("Nomor HP/WA harus nomor Indonesia yang valid, contoh: 081234567890 atau +6281234567890")
        return v

    @model_validator(mode="after")
    def alamat_wajib_jika_kirim(self):
        if self.metode == "kirim" and not all([self.provinsi, self.kota, self.kecamatan, self.kode_pos, self.nama_jalan]):
            raise ValueError("Alamat lengkap wajib diisi untuk pengiriman")
        return self

    @model_validator(mode="after")
    def jumlah_per_varian_maksimal(self):
        jumlah_per_varian: dict[int, int] = {}
        for item in self.items:
            jumlah_per_varian[item.produk_varian_id] = jumlah_per_varian.get(item.produk_varian_id, 0) + item.jumlah
            if jumlah_per_varian[item.produk_varian_id] > MAKS_JUMLAH_ORDER:
                batas_teks = f"{MAKS_JUMLAH_ORDER:,}".replace(",", ".")
                raise ValueError(f"Maksimum {batas_teks} kemasan per varian dalam satu pesanan")
        return self

class OrderKonfirmasiUpdate(BaseModel):
    status_konfirmasi: Literal["dikonfirmasi", "ditolak"]
    ongkir: int = Field(0, ge=0, le=MAKS_ONGKIR, description="Ongkos kirim, isi 0 kalau pembeli ambil sendiri")


class OrderPembayaranUpdate(BaseModel):
    status_pembayaran: Literal["dikonfirmasi", "ditolak"]


class OrderBatalkanPenjualan(BaseModel):
    """Body POST /order/{id}/batalkan-penjualan.

    - `alasan_kode`: pilihan baku (kunci `buku_penjualan.ALASAN_PEMBATALAN`), boleh kosong untuk klien lama (tersimpan NULL).
    - `alasan`: keterangan bebas, 3-250 karakter setelah spasi di tepi dibuang. WAJIB bila `alasan_kode` kosong atau
      "lainnya". Bila admin memilih kode lain tanpa keterangan, `alasan` diisi teks baku kode itu (jadi `penjualan.alasan`
      pada pembatalan tidak pernah kosong).
    - `kembalikan_stok`: boolean; disimpan di buku sebagai `penjualan.stok_dikembalikan`.
    """
    alasan: str | None = Field(None, max_length=250, description="Keterangan pembatalan (3-250 karakter); wajib bila alasan_kode kosong atau 'lainnya'")
    alasan_kode: str | None = Field(None, description="barang_rusak | salah_kirim | pembeli_membatalkan | pembayaran_bermasalah | lainnya")
    kembalikan_stok: bool = Field(False, description="True: stok varian ditambah sebesar jumlah pesanan (barang kembali ke gudang)")

    @field_validator("alasan", mode="before")
    @classmethod
    def buang_spasi_tepi(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("alasan_kode", mode="before")
    @classmethod
    def kode_dikenal(cls, v):
        if isinstance(v, str):
            v = v.strip()
        if v in (None, ""):
            return None
        if v not in ALASAN_PEMBATALAN:
            raise ValueError("Kode alasan tidak dikenal; pilih salah satu: " + ", ".join(ALASAN_PEMBATALAN))
        return v

    @model_validator(mode="after")
    def lengkapi_alasan(self):
        if not self.alasan:  # kosong atau hanya spasi
            if self.alasan_kode is None:
                raise ValueError("Alasan pembatalan wajib diisi (3-250 karakter)")
            if self.alasan_kode == "lainnya":
                raise ValueError("Pilihan 'Lainnya' wajib disertai keterangan (3-250 karakter)")
            self.alasan = ALASAN_PEMBATALAN[self.alasan_kode]
        elif len(self.alasan) < 3:
            raise ValueError("Alasan pembatalan minimal 3 karakter")
        return self


class PengemasanHapusMassal(BaseModel):
    ids: list[Annotated[int, Field(ge=1, le=INT_MAX)]] = Field(min_length=1, max_length=MAKS_HAPUS_MASSAL)
    # Jika stok tersedia lebih kecil dari total pcs catatan terpilih, ambil hanya stok yang benar-benar ada.
    paksa_selisih_stok: bool = False


class ProdukVarianHapusMassal(BaseModel):
    ids: list[Annotated[int, Field(ge=1, le=INT_MAX)]] = Field(min_length=1, max_length=MAKS_HAPUS_MASSAL)
    hapus_pengemasan: bool = False
    hapus_pesanan: bool = False
    hapus_penyesuaian_stok: bool = False
    # Hanya untuk pesanan yang alamatnya sudah dikonfirmasi tetapi belum dibayar (belum menjadi penjualan).
    # Pesanan dengan pembayaran terverifikasi tidak pernah ikut terhapus, apa pun opsinya (server menjawab 409).
    termasuk_dikonfirmasi: bool = False
    # Izinkan penghapusan catatan pengemasan walau ada pcs yang tidak lagi tersedia di stok.
    paksa_selisih_stok: bool = False
    hapus_produk_kosong: bool = False

class OrderHapusMassal(BaseModel):
    ids: list[Annotated[int, Field(ge=1, le=INT_MAX)]] = Field(min_length=1, max_length=MAKS_HAPUS_MASSAL, description="Nomor pesanan yang dihapus")
    # Tidak lagi didukung: pesanan terverifikasi tidak boleh dihapus, jadi True ditolak server (409). Field dibiarkan ada
    # agar klien lama menerima pesan galat yang jelas, bukan 422. Gunakan POST /order/{id}/batalkan-penjualan.
    termasuk_dikonfirmasi: bool = False


class OrderResponse(BaseModel):
    id: int
    nama_pembeli: str
    no_telepon: Optional[str]
    provinsi: Optional[str]
    kota: Optional[str]
    kecamatan: Optional[str]
    kode_pos: Optional[str]
    nama_jalan: Optional[str]
    detail_lainnya: Optional[str]
    tanggal: WaktuUTC
    total: int
    status_konfirmasi: str
    status_pembayaran: str = "menunggu"
    ongkir: int
    metode: str = "kirim"
    items: list[OrderItemResponse]
    model_config = ConfigDict(from_attributes=True)

    @computed_field
    @property
    def tahap(self) -> str:
        """menunggu_alamat | menunggu_pembayaran | dikonfirmasi | ditolak | dibatalkan | kedaluwarsa (lihat app/status_order.py)."""
        return tahap_order(self.status_konfirmasi, self.status_pembayaran)

class OrderCreateResponse(OrderResponse):
    wa_link: Optional[str] = None
    # Hanya terisi pada jawaban POST /order: token rahasia untuk melacak pesanan ini (header X-Token-Lacak).
    token_lacak: Optional[str] = None


class PengingatPembayaranItem(BaseModel):
    """Satu pesanan di daftar "perlu diingatkan" (admin). Tanpa nomor telepon mentah: tombol WhatsApp memakai `wa_link`."""
    id: int
    nama_pembeli: str
    metode: str
    total_dibayar: int  # subtotal produk + ongkir
    dibuat_pada: WaktuUTC
    # Waktu alamat disetujui. None = tidak tercatat (pesanan disetujui sebelum riwayat ada): `perlu_ditinjau` bernilai true,
    # pesanan ini TIDAK dikedaluwarsakan otomatis dan admin yang memutuskan. Dalam kasus itu `jam_menunggu` dihitung sejak
    # pesanan dibuat (batas atas waktu menunggu yang sebenarnya).
    disetujui_pada: Optional[WaktuUTC] = None
    batas_bayar: Optional[WaktuUTC] = None  # saat pesanan dikedaluwarsakan otomatis; None bila disetujui_pada tidak tercatat
    jam_menunggu: int  # dibulatkan ke bawah, dihitung di server
    perlu_ditinjau: bool
    wa_link: Optional[str] = None  # tautan wa.me ke pembeli berisi teks pengingat; None bila nomornya tidak valid


class PengingatPembayaranResponse(BaseModel):
    jam_pengingat: float
    jam_kedaluwarsa: float
    daftar: list[PengingatPembayaranItem]


class OrderRingkasanResponse(BaseModel):
    """Jumlah pesanan per tahap (tanpa isi pesanan), untuk lencana menu, dashboard, dan hitungan di tab admin."""
    total: int
    per_tahap: dict[str, int]

class PenyesuaianStokCreate(BaseModel):
    produk_varian_id: int
    jumlah: int = Field(..., gt=0, le=INT_MAX, description="Jumlah barang yang dikurangi dari stok")
    alasan: str = Field(..., min_length=1, max_length=50, description="Contoh: rusak, expired, hilang, lainnya")
    keterangan: Optional[str] = Field(None, max_length=250)

    @field_validator("alasan")
    @classmethod
    def alasan_tidak_boleh_kosong(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Alasan tidak boleh kosong atau hanya berisi spasi")
        return v

class PenyesuaianStokResponse(BaseModel):
    id: int
    produk_varian_id: int
    jumlah: int
    alasan: str
    keterangan: Optional[str]
    tanggal: WaktuUTC
    model_config = ConfigDict(from_attributes=True)


class LaporanPenjualanItem(BaseModel):
    """Satu baris per varian, dari BUKU penjualan (bukan tabel orders). Rupiah dan pcs bilangan bulat.

    `pembatalan_pcs` dan `pembatalan` bernilai NEGATIF (atau 0): pembatalan dicatat sebagai baris negatif pada tanggal pembatalan.
    `total_terjual` dan `total_pendapatan` adalah field LAMA (Dashboard dan halaman Laporan lama masih membacanya sampai P11);
    isinya kini = `terjual_bersih_pcs` dan `penjualan_bersih`.
    """
    produk_varian_id: int
    nama_produk: str
    berat: Kg
    terjual_pcs: int
    pembatalan_pcs: int
    terjual_bersih_pcs: int
    penjualan: int
    pembatalan: int
    penjualan_bersih: int
    kontribusi_persen: float | None  # None ("—") bila total penjualan bersih seluruh baris <= 0
    total_terjual: int
    total_pendapatan: int
    model_config = ConfigDict(from_attributes=True)


class LaporanPembanding(BaseModel):
    """Periode pembanding. `nilai` = penjualan bersih periode itu; `perubahan_persen` = perubahan `bersih` periode ini terhadap `nilai`
    (satu desimal; None bila `nilai` = 0). `perkiraan` = periode pembanding memuat data isi ulang."""
    dari: date
    sampai: date
    nilai: int
    perubahan_persen: float | None
    perkiraan: bool


class LaporanRingkasan(BaseModel):
    """Ringkasan satu periode dari buku penjualan. Definisi metrik: docs/PANDUAN.md (7.10).

    `penjualan` = penjualan produk (jumlah x harga satuan item baris penjualan); `pembatalan` NEGATIF; `bersih` = penjualan + pembatalan
    (boleh negatif); `total_diterima` = bersih + ongkir. `rata_rata_per_pesanan` None bila tidak ada pesanan terjual.
    `perkiraan` = periode memuat data isi ulang tahap 1. `berjalan` = periode belum selesai (memuat hari ini atau sesudahnya).
    """
    periode: str
    dari: date
    sampai: date
    bandingkan: str
    berjalan: bool
    penjualan: int
    pembatalan: int
    bersih: int
    ongkir: int
    total_diterima: int
    pesanan_terjual: int
    pesanan_dibatalkan: int
    pcs_bersih: int
    rata_rata_per_pesanan: int | None
    perkiraan: bool
    pembanding: LaporanPembanding
    diperbarui_pada: str

class LaporanStokRendah(BaseModel):
    """Satu varian pada laporan stok (`GET /api/laporan/stok-rendah`). Lima field pertama adalah bentuk LAMA (sebelum P10) dan tetap
    ada dengan arti yang sama; sisanya tambahan P10. Definisi: app/stok_laporan.py dan docs/PANDUAN.md bagian 7.12."""

    id: int  # id varian
    nama: str  # nama produk
    berat: Kg
    stok: int  # stok siap jual (sudah dipotong pesanan yang belum dibayar)
    status: Literal["habis", "rendah", "aman"]  # habis: stok <= 0; rendah: stok <= batas; aman: selain itu (hanya dengan semua=true)
    produk_id: int
    batas: int  # batas yang dipakai untuk status baris ini
    batas_sumber: Literal["varian", "bawaan", "permintaan"]  # varian: diatur admin; bawaan: pengaturan; permintaan: parameter ?batas=
    batas_stok: Optional[int]  # nilai yang TERSIMPAN pada varian (None = pakai bawaan)
    tertahan: int  # pcs pada pesanan tahap menunggu_alamat dan menunggu_pembayaran
    fisik_gudang: int  # perkiraan stok fisik = stok + tertahan
    terjual_30_hari: int  # pcs terjual BERSIH (penjualan - pembatalan) 30 hari terakhir menurut buku
    transaksi_30_hari: int  # jumlah pesanan terjual yang memuat varian ini dalam 30 hari terakhir
    perkiraan_habis_hari: Optional[int]  # None bila tidak bisa diperkirakan; lihat perkiraan_habis_status
    perkiraan_habis_status: Literal["ada", "data_kurang", "tidak_ada_penjualan"]
    curah_sisa_kg: Kg  # sisa hasil giling produk ini yang belum dikemas (dipakai bersama semua varian produk yang sama)
    curah_siap_kemas_pcs: int  # sisa curah dibagi berat varian, dibulatkan ke bawah
    terjual_7_hari: int  # pcs terjual bersih 7 hari terakhir (dasar saran batas)
    saran_batas: Optional[int]  # saran batas dari penjualan 7 hari terakhir; None bila tidak ada penjualan
    model_config = ConfigDict(from_attributes=True)


class BatasStokUpdate(BaseModel):
    """Body PATCH /api/produk-varian/{id}/batas-stok. `batas_stok` WAJIB ada; null mengembalikan varian ke batas bawaan."""

    batas_stok: Optional[Annotated[int, Field(strict=True, ge=0, le=MAKS_STOK)]] = Field(
        ..., description="Batas stok menipis (pcs), 0 sampai 1.000.000; null = pakai batas bawaan"
    )


class BatasStokResponse(BaseModel):
    id: int
    produk_id: int
    batas_stok: Optional[int]
    batas: int
    batas_sumber: Literal["varian", "bawaan"]
    stok: int
    status: Literal["habis", "rendah", "aman"]


class LogAktivitasItem(BaseModel):
    """Satu baris log aktivitas. `waktu` = ISO 8601 dengan offset WIB (+07:00). Tanpa data pribadi (lihat app/log_aktivitas.py)."""
    id: int
    waktu: str
    oleh: str
    aksi: str
    objek: str | None
    ringkasan: str


class LogAktivitasHalaman(BaseModel):
    """Satu halaman log, terbaru lebih dulu. `total` = jumlah baris yang cocok dengan filter (bukan hanya halaman ini)."""
    total: int
    halaman: int
    per_halaman: int
    item: list[LogAktivitasItem]
