from datetime import datetime, UTC
from sqlalchemy import Boolean, Column, Integer, String, Double, ForeignKey, DateTime, Index, JSON, Text
from sqlalchemy.orm import relationship
from app.database import Base
from app.storage import url_media

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)

class Kategori(Base):
    __tablename__ = "kategori"
    id = Column(Integer, primary_key=True, index=True)
    nama = Column(String(100), unique=True, nullable=False)

    produk = relationship("Produk", back_populates="kategori")

class Media(Base):
    __tablename__ = "media"
    id = Column(Integer, primary_key=True, index=True)
    nama_file = Column(String(100), unique=True, nullable=False)
    nama_asli = Column(String(255), nullable=True)
    mime = Column(String(50), nullable=False)
    ukuran_byte = Column(Integer, nullable=False)
    alt_text = Column(String(255), nullable=True)
    tanggal = Column(DateTime, default=lambda: datetime.now(UTC))

    @property
    def url(self) -> str:
        return url_media(self.nama_file)

class Pengaturan(Base):
    __tablename__ = "pengaturan"
    kunci = Column(String(50), primary_key=True)
    nilai = Column(Text, nullable=True)

class KontenSitus(Base):
    __tablename__ = "konten_situs"
    id = Column(Integer, primary_key=True, index=True)
    halaman = Column(String(30), nullable=False)
    bagian = Column(String(50), nullable=False)
    urutan = Column(Integer, nullable=False, default=0, server_default="0")
    judul = Column(String(150), nullable=True)
    subjudul = Column(String(150), nullable=True)
    deskripsi = Column(Text, nullable=True)
    gambar_id = Column(Integer, ForeignKey("media.id"), nullable=True)
    gambar2_id = Column(Integer, ForeignKey("media.id"), nullable=True)
    data = Column(JSON, nullable=True)
    aktif = Column(Boolean, nullable=False, default=True, server_default="1")

    gambar = relationship("Media", foreign_keys=[gambar_id])
    gambar2 = relationship("Media", foreign_keys=[gambar2_id])

    __table_args__ = (Index("ix_konten_situs_halaman_bagian", "halaman", "bagian"),)

    @property
    def gambar_url(self) -> str | None:
        return self.gambar.url if self.gambar else None

    @property
    def gambar_alt(self) -> str | None:
        return self.gambar.alt_text if self.gambar else None

    @property
    def gambar2_url(self) -> str | None:
        return self.gambar2.url if self.gambar2 else None

    @property
    def gambar2_alt(self) -> str | None:
        return self.gambar2.alt_text if self.gambar2 else None

class PesanKontak(Base):
    __tablename__ = "pesan_kontak"
    id = Column(Integer, primary_key=True, index=True)
    nama = Column(String(100), nullable=False)
    kontak = Column(String(100), nullable=False)
    subjek = Column(String(150), nullable=True)
    pesan = Column(Text, nullable=False)
    tanggal = Column(DateTime, default=lambda: datetime.now(UTC))
    sudah_dibaca = Column(Boolean, nullable=False, default=False, server_default="0")

class Produk(Base):
    __tablename__ = "produk"
    id = Column(Integer, primary_key=True, index=True)
    nama = Column(String(150), nullable=False)
    kategori_id = Column(Integer, ForeignKey("kategori.id"), nullable=True)
    deskripsi = Column(Text, nullable=True)
    gambar_id = Column(Integer, ForeignKey("media.id"), nullable=True)

    kategori = relationship("Kategori", back_populates="produk")
    varian = relationship("ProdukVarian", back_populates="produk", cascade="all, delete-orphan", order_by="(ProdukVarian.berat, ProdukVarian.id)")
    gambar = relationship("Media")

    @property
    def gambar_url(self) -> str | None:
        return self.gambar.url if self.gambar else None

    @property
    def gambar_alt(self) -> str | None:
        return self.gambar.alt_text if self.gambar else None


class ProdukVarian(Base):
    __tablename__ = "produk_varian"
    id = Column(Integer, primary_key=True, index=True)
    produk_id = Column(Integer, ForeignKey("produk.id"), nullable=False)
    berat = Column(Double, nullable=False)
    harga = Column(Integer, nullable=False)
    stok = Column(Integer, default=0)

    produk = relationship("Produk", back_populates="varian")

class Pemasok(Base):
    __tablename__ = "pemasok"
    id = Column(Integer, primary_key=True, index=True)
    nama = Column(String(150), nullable=False)
    kontak = Column(String(100), nullable=False)

class PenerimaanBahanBaku(Base):
    __tablename__ = "penerimaan_bahan_baku"
    id = Column(Integer, primary_key=True, index=True)
    pemasok_id = Column(Integer, ForeignKey("pemasok.id"), nullable=False)
    produk_id = Column(Integer, ForeignKey("produk.id"), nullable=False)
    berat_kg = Column(Double, nullable=False)
    harga_per_kg = Column(Integer, nullable=True)
    status_mutu = Column(String(20), nullable=False, default="menunggu", server_default="menunggu")
    catatan = Column(String(255), nullable=True)
    tanggal = Column(DateTime, default=lambda: datetime.now(UTC))

    pemasok = relationship("Pemasok")
    produk = relationship("Produk")
    penggilingan = relationship("Penggilingan", back_populates="penerimaan", cascade="all, delete-orphan", order_by="Penggilingan.id")

    @property
    def berat_sudah_digiling(self) -> float:
        return round(sum(g.berat_masuk_kg for g in self.penggilingan), 6)
    
    @property
    def berat_sisa_kg(self) -> float:
        return round(self.berat_kg - self.berat_sudah_digiling, 6)

class Penggilingan(Base):
    __tablename__ = "penggilingan"
    id = Column(Integer, primary_key=True, index=True)
    penerimaan_id = Column(Integer, ForeignKey("penerimaan_bahan_baku.id"), nullable=False)
    berat_masuk_kg = Column(Double, nullable=False)
    berat_hasil_kg = Column(Double, nullable=False)
    tanggal = Column(DateTime, default=lambda: datetime.now(UTC))

    penerimaan = relationship("PenerimaanBahanBaku", back_populates="penggilingan")

    @property
    def susut_kg(self) -> float:
        return round(self.berat_masuk_kg - self.berat_hasil_kg, 6)

    @property
    def rendemen(self) -> float:
        if not self.berat_masuk_kg:
            return 0.0
        return self.berat_hasil_kg / self.berat_masuk_kg

class Pengemasan(Base):
    __tablename__ = "pengemasan"
    id = Column(Integer, primary_key=True, index=True)
    produk_varian_id = Column(Integer, ForeignKey("produk_varian.id"), nullable=False)
    jumlah_pcs = Column(Integer, nullable=False)
    tanggal = Column(DateTime, default=lambda: datetime.now(UTC))

    varian = relationship("ProdukVarian")

    @property
    def berat_terpakai_kg(self) -> float:
        return self.jumlah_pcs * self.varian.berat

class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True, index=True)
    nama_pembeli = Column(String(100), nullable=False)
    no_telepon = Column(String(20), nullable=True)

    provinsi = Column(String(100), nullable=True)
    kota = Column(String(100), nullable=True)
    kecamatan = Column(String(100), nullable=True)
    kode_pos = Column(String(10), nullable=True)
    nama_jalan = Column(String(255), nullable=True)
    detail_lainnya = Column(String(255), nullable=True)

    tanggal = Column(DateTime, default=lambda: datetime.now(UTC))
    total = Column(Integer, default=0)

    status_konfirmasi = Column(String(20), nullable=False, default="menunggu", server_default="menunggu")

    ongkir = Column(Integer, nullable=False, default=0, server_default="0")
    metode = Column(String(10), nullable=False, default="kirim", server_default="kirim")

    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan", order_by="OrderItem.id")

class OrderItem(Base):
    __tablename__ = "order_items"
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    produk_varian_id = Column(Integer, ForeignKey("produk_varian.id"), nullable=False)
    jumlah = Column(Integer, nullable=False)
    harga_saat_itu = Column(Integer, nullable=False)

    order = relationship("Order", back_populates="items")
    varian = relationship("ProdukVarian")

class PenyesuaianStok(Base):
    __tablename__ = "penyesuaian_stok"
    id = Column(Integer, primary_key=True, index=True)
    produk_varian_id = Column(Integer, ForeignKey("produk_varian.id"), nullable=False)
    jumlah = Column(Integer, nullable=False)
    alasan = Column(String(50), nullable=False)
    keterangan = Column(String(255), nullable=True)
    tanggal = Column(DateTime, default=lambda: datetime.now(UTC))

    varian = relationship("ProdukVarian")
