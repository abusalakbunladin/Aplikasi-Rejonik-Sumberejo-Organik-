import re
from datetime import datetime, timezone
from typing import Annotated, Literal, Optional
from pydantic import BaseModel, model_validator, BeforeValidator, ConfigDict, Field, field_validator, PlainSerializer

def _tandai_utc(v):
    if isinstance(v, datetime) and v.tzinfo is None:
        return v.replace(tzinfo=timezone.utc)
    return v

WaktuUTC = Annotated[datetime, BeforeValidator(_tandai_utc)]

Kg = Annotated[float, PlainSerializer(lambda v: round(v, 6) + 0.0, return_type=float)]

INT_MAX = 2_147_483_647
MAKS_HARGA = 10_000_000
MAKS_STOK = 1_000_000
MAKS_JUMLAH_ORDER = 1_000
MAKS_ITEM_ORDER = 50
MAKS_ONGKIR = 10_000_000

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

class ProdukResponse(BaseModel):
    id: int
    nama: str
    kategori_id: Optional[int]
    deskripsi: Optional[str] = None
    gambar_id: Optional[int] = None
    gambar_url: Optional[str] = None
    gambar_alt: Optional[str] = None
    varian: list[ProdukVarianResponse] = []
    model_config = ConfigDict(from_attributes=True)

class MediaResponse(BaseModel):
    id: int
    nama_asli: Optional[str]
    mime: str
    ukuran_byte: int
    alt_text: Optional[str]
    tanggal: WaktuUTC
    url: str
    model_config = ConfigDict(from_attributes=True)


HalamanSitus = Literal["umum", "home", "produk", "keunggulan", "sertifikasi", "tentang", "kontak", "faq"]

MAKS_KUNCI_DATA = 30
MAKS_PANJANG_DATA = 2000

def _bersihkan_data(v):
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
            and self.gambar_id is None and self.gambar2_id is None and not self.data
        ):
            raise ValueError("Isi minimal salah satu: judul, subjudul, deskripsi, gambar, atau kolom tambahan")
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
    catatan: Optional[str] = Field(None, max_length=255)

class PenerimaanMutuUpdate(BaseModel):
    status_mutu: Literal["lolos", "retur"]
    catatan: Optional[str] = Field(None, max_length=255)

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

class OrderItemResponse(BaseModel):
    id: int
    produk_varian_id: int
    jumlah: int
    harga_saat_itu: int
    model_config = ConfigDict(from_attributes=True)

class OrderCreate(BaseModel):
    nama_pembeli: str = Field(..., min_length=1, max_length=60, description="Nama pembeli tidak boleh kosong")
    no_telepon: str = Field(..., min_length=1, max_length=25, description="Nomor telepon tidak boleh kosong")

    provinsi: Optional[str] = Field(None, max_length=100)
    kota: Optional[str] = Field(None, max_length=100)
    kecamatan: Optional[str] = Field(None, max_length=100)
    kode_pos: Optional[str] = Field(None, max_length=10)
    nama_jalan: Optional[str] = Field(None, max_length=255)
    detail_lainnya: Optional[str] = Field(None, max_length=255, description="Opsional, misal patokan/blok/no rumah")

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

class OrderKonfirmasiUpdate(BaseModel):
    status_konfirmasi: Literal["dikonfirmasi", "ditolak"]
    ongkir: int = Field(0, ge=0, le=MAKS_ONGKIR, description="Ongkos kirim, isi 0 kalau pembeli ambil sendiri")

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
    ongkir: int
    metode: str = "kirim"
    items: list[OrderItemResponse]
    model_config = ConfigDict(from_attributes=True)

class OrderCreateResponse(OrderResponse):
    wa_link: Optional[str] = None

class PenyesuaianStokCreate(BaseModel):
    produk_varian_id: int
    jumlah: int = Field(..., gt=0, le=INT_MAX, description="Jumlah barang yang dikurangi dari stok")
    alasan: str = Field(..., min_length=1, max_length=50, description="Contoh: rusak, expired, hilang, lainnya")
    keterangan: Optional[str] = Field(None, max_length=255)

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
    produk_varian_id: int
    nama_produk: str
    berat: Kg
    total_terjual: int
    total_pendapatan: int
    model_config = ConfigDict(from_attributes=True)

class LaporanStokRendah(BaseModel):
    id: int
    nama: str
    berat: Kg
    stok: int
    status: Literal["habis", "rendah"]
    model_config = ConfigDict(from_attributes=True)
