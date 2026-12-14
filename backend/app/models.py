from sqlalchemy import Boolean, CheckConstraint, Column, Date, Integer, String, Double, ForeignKey, DateTime, Index, JSON, Text, UniqueConstraint, event, inspect, select
from sqlalchemy.orm import relationship
from app import waktu
from app.database import Base
from app.storage import url_media


def _sekarang():
    """Nilai bawaan kolom waktu: UTC naif tanpa mikrodetik, lewat `waktu.sekarang_utc()`.

    Sengaja dibungkus fungsi (bukan `default=waktu.sekarang_utc`): fungsinya dicari lewat modul SETIAP dipanggil, jadi tes yang
    membekukan waktu dengan `monkeypatch.setattr(waktu, "sekarang_utc", ...)` ikut memengaruhi kolom tanggal. Tanpa mikrodetik
    karena DATETIME MySQL tanpa pecahan detik MEMBULATKAN (bukan memotong) nilai yang dikirim.
    """
    return waktu.sekarang_utc()

# Peran akun panel admin (P16). Pemilik boleh semuanya; admin tidak boleh tindakan yang dibatasi untuk pemilik (Batalkan penjualan,
# ekspor, Tutup bulan, Hapus data pembeli, laba, dan membaca log aktivitas). Penegakannya di server: deps.butuh_pemilik.
PERAN_PEMILIK = "pemilik"
PERAN_ADMIN = "admin"
PERAN_SAH = (PERAN_ADMIN, PERAN_PEMILIK)


class PemilikTerakhirError(RuntimeError):
    """Sistem tidak boleh sampai tanpa pemilik: pemilik terakhir tidak boleh diturunkan atau dihapus."""


class User(Base):
    """Akun panel admin. `peran` bawaan akun baru adalah "admin" (hak paling sedikit); akun pertama sebuah sistem yang belum
    punya pemilik dibuat sebagai "pemilik" oleh `app.peran.peran_akun_baru`. Kolom ini dibaca dari database pada SETIAP permintaan
    (bukan disimpan di token), jadi perubahan peran berlaku seketika."""
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    peran = Column(String(10), nullable=False, default=PERAN_ADMIN, server_default=PERAN_ADMIN)

    __table_args__ = (CheckConstraint("peran IN ('admin', 'pemilik')", name="ck_users_peran"),)


class Pelanggan(Base):
    """Akun pelanggan situs publik. Terpisah dari akun admin dan tidak memiliki akses panel."""
    __tablename__ = "pelanggan"
    id = Column(Integer, primary_key=True, index=True)
    nama = Column(String(60), nullable=False)
    no_telepon = Column(String(20), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    aktif = Column(Boolean, nullable=False, default=True, server_default="1")
    versi_sesi = Column(Integer, nullable=False, default=0, server_default="0")
    provinsi = Column(String(100), nullable=True)
    kota = Column(String(100), nullable=True)
    kecamatan = Column(String(100), nullable=True)
    kode_pos = Column(String(10), nullable=True)
    nama_jalan = Column(String(255), nullable=True)
    detail_lainnya = Column(String(255), nullable=True)


class PermintaanResetKataSandi(Base):
    """Permintaan reset sandi pembeli yang harus diverifikasi admin sebelum kode sekali pakai diterbitkan."""
    __tablename__ = "permintaan_reset_kata_sandi"
    id = Column(Integer, primary_key=True)
    pelanggan_id = Column(Integer, ForeignKey("pelanggan.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(16), nullable=False, default="menunggu", server_default="menunggu")
    diminta_pada = Column(DateTime, nullable=False, default=_sekarang)
    ditinjau_pada = Column(DateTime, nullable=True)
    ditinjau_oleh = Column(String(50), nullable=True)
    kode_hash = Column(String(64), nullable=True)
    kode_kedaluwarsa = Column(DateTime, nullable=True)
    selesai_pada = Column(DateTime, nullable=True)

    __table_args__ = (
        CheckConstraint(
            "status IN ('menunggu', 'disetujui', 'ditolak', 'selesai', 'kedaluwarsa')",
            name="ck_permintaan_reset_status",
        ),
        Index("ix_permintaan_reset_status_diminta", "status", "diminta_pada"),
    )

class Kategori(Base):
    __tablename__ = "kategori"
    id = Column(Integer, primary_key=True, index=True)
    nama = Column(String(100), unique=True, nullable=False)

    produk = relationship("Produk", back_populates="kategori")

class Media(Base):
    """File gambar yang diupload admin. File aslinya ada di disk (UPLOAD_DIR), di sini cuma metadata."""
    __tablename__ = "media"
    id = Column(Integer, primary_key=True, index=True)
    nama_file = Column(String(100), unique=True, nullable=False)
    nama_asli = Column(String(255), nullable=True)
    mime = Column(String(50), nullable=False)
    ukuran_byte = Column(Integer, nullable=False)
    alt_text = Column(String(255), nullable=True)
    tanggal = Column(DateTime, default=_sekarang)

    @property
    def url(self) -> str:
        return url_media(self.nama_file)


class Dokumen(Base):
    """Berkas PDF/foto untuk diunduh dari konten publik; terpisah dari galeri Media (Gambar)."""
    __tablename__ = "dokumen"
    id = Column(Integer, primary_key=True, index=True)
    nama_file = Column(String(100), unique=True, nullable=False)
    nama_asli = Column(String(255), nullable=False)
    mime = Column(String(50), nullable=False)
    ukuran_byte = Column(Integer, nullable=False)
    tanggal = Column(DateTime, default=_sekarang)

class Pengaturan(Base):
    """Catatan internal berbentuk kunci-nilai, mis. bagian konten bawaan mana yang sudah pernah diisi."""
    __tablename__ = "pengaturan"
    kunci = Column(String(50), primary_key=True)
    nilai = Column(Text, nullable=True)

class KontenSitus(Base):
    """Satu blok teks/gambar di halaman publik. Daftar bagian yang sah ada di app/konten_bawaan.json."""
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
    dokumen_id = Column(Integer, ForeignKey("dokumen.id"), nullable=True)
    data = Column(JSON, nullable=True)
    aktif = Column(Boolean, nullable=False, default=True, server_default="1")

    gambar = relationship("Media", foreign_keys=[gambar_id])
    gambar2 = relationship("Media", foreign_keys=[gambar2_id])
    dokumen = relationship("Dokumen", foreign_keys=[dokumen_id])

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

    @property
    def dokumen_url(self) -> str | None:
        return f"/api/dokumen/{self.dokumen.id}/unduh" if self.dokumen else None

    @property
    def dokumen_nama(self) -> str | None:
        return self.dokumen.nama_asli if self.dokumen else None

    @property
    def dokumen_mime(self) -> str | None:
        return self.dokumen.mime if self.dokumen else None

    @property
    def dokumen_ukuran(self) -> int | None:
        return self.dokumen.ukuran_byte if self.dokumen else None

class CaptchaTerpakai(Base):
    """Nonce CAPTCHA yang sudah dicoba; disimpan lintas worker dan dibersihkan saat verifikasi berikutnya."""
    __tablename__ = "captcha_terpakai"
    nonce = Column(String(64), primary_key=True)
    kedaluwarsa = Column(DateTime, nullable=False)
    __table_args__ = (Index("ix_captcha_terpakai_kedaluwarsa", "kedaluwarsa"),)


class PesanKontak(Base):
    """Pesan dari formulir Kontak di situs publik."""
    __tablename__ = "pesan_kontak"
    id = Column(Integer, primary_key=True, index=True)
    nama = Column(String(100), nullable=False)
    kontak = Column(String(100), nullable=False)
    subjek = Column(String(150), nullable=True)
    pesan = Column(Text, nullable=False)
    tanggal = Column(DateTime, default=_sekarang)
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
    # Batas stok menipis (pcs) khusus varian ini, diatur admin di Laporan > Stok (P10). NULL = pakai batas bawaan
    # (baris `batas_stok_bawaan` di tabel pengaturan; lihat app/stok_laporan.py). Sengaja TIDAK ada di ProdukVarianResponse:
    # daftar varian itu publik, dan kebijakan stok internal tidak boleh ikut terkirim ke pengunjung situs.
    batas_stok = Column(Integer, nullable=True)

    produk = relationship("Produk", back_populates="varian")

class Pemasok(Base):
    __tablename__ = "pemasok"
    id = Column(Integer, primary_key=True, index=True)
    nama = Column(String(150), nullable=False)
    kontak = Column(String(100), nullable=False)

class PenerimaanBahanBaku(Base):
    """Bahan baku (gabah) yang masuk dari pemasok, dicatat dalam kg."""
    __tablename__ = "penerimaan_bahan_baku"
    id = Column(Integer, primary_key=True, index=True)
    pemasok_id = Column(Integer, ForeignKey("pemasok.id"), nullable=False)
    produk_id = Column(Integer, ForeignKey("produk.id"), nullable=False)
    berat_kg = Column(Double, nullable=False)
    harga_per_kg = Column(Integer, nullable=True)
    status_mutu = Column(String(20), nullable=False, default="menunggu", server_default="menunggu")
    catatan = Column(String(255), nullable=True)
    tanggal = Column(DateTime, default=_sekarang)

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
    tanggal = Column(DateTime, default=_sekarang)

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
    tanggal = Column(DateTime, default=_sekarang)

    varian = relationship("ProdukVarian")

    @property
    def berat_terpakai_kg(self) -> float:
        return self.jumlah_pcs * self.varian.berat

class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("pelanggan.id", ondelete="SET NULL"), nullable=True, index=True)
    nama_pembeli = Column(String(100), nullable=False)
    no_telepon = Column(String(20), nullable=True)

    provinsi = Column(String(100), nullable=True)
    kota = Column(String(100), nullable=True)
    kecamatan = Column(String(100), nullable=True)
    kode_pos = Column(String(10), nullable=True)
    nama_jalan = Column(String(255), nullable=True)
    detail_lainnya = Column(String(255), nullable=True)

    tanggal = Column(DateTime, default=_sekarang)
    total = Column(Integer, default=0)

    status_konfirmasi = Column(String(20), nullable=False, default="menunggu", server_default="menunggu")
    # Tahap kedua: pembayaran baru dianggap penjualan setelah diverifikasi admin.
    status_pembayaran = Column(String(20), nullable=False, default="menunggu", server_default="menunggu")

    ongkir = Column(Integer, nullable=False, default=0, server_default="0")
    metode = Column(String(10), nullable=False, default="kirim", server_default="kirim")
    # Waktu admin memverifikasi pembayaran (UTC naif). Kosong untuk pesanan yang belum/tidak pernah dibayar. Untuk
    # pesanan lama yang diisi ulang oleh migrasi buku penjualan, nilainya = `tanggal` (waktu verifikasi aslinya tidak tercatat).
    dibayar_pada = Column(DateTime, nullable=True)

    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan", order_by="OrderItem.id")

    __table_args__ = (
        Index("ix_orders_status_pembayaran_dibayar_pada", "status_pembayaran", "dibayar_pada"),
        Index("ix_orders_tanggal", "tanggal"),
    )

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
    tanggal = Column(DateTime, default=_sekarang)

    varian = relationship("ProdukVarian")


class Penjualan(Base):
    """Buku penjualan: satu baris per KEJADIAN (penjualan terverifikasi atau pembatalannya). Hanya bertambah.

    Semua angka laporan dibaca dari sini, bukan dari `orders`, supaya riwayat tidak berubah bila pesanan atau varian
    dihapus atau produk diganti namanya. Aplikasi tidak pernah UPDATE/DELETE tabel ini (dijaga di bawah oleh event ORM).
    `nomor_order` sengaja BUKAN foreign key: pesanannya boleh hilang, bukunya tetap. Buku ini tidak memuat nama,
    telepon, atau alamat pembeli. `subtotal` dan `ongkir` bernilai negatif pada pembatalan.

    Kolom tambahan P1 (semuanya boleh NULL; diisi saat kejadian oleh `buku_penjualan.catat_*`, baris lama diperkaya sekali
    oleh migrasi e8b2d4f6a1c3): `provinsi` dan `kota` (wilayah pengiriman, TANPA alamat jalan), `dipesan_pada` (salinan
    `orders.tanggal`, UTC naif), `alasan_kode` (pilihan alasan pembatalan), dan `stok_dikembalikan` (apakah stok kembali
    saat pembatalan; NULL pada baris `penjualan`).
    """
    __tablename__ = "penjualan"
    id = Column(Integer, primary_key=True)
    jenis = Column(String(12), nullable=False)  # "penjualan" | "pembatalan"
    nomor_order = Column(Integer, nullable=False)
    waktu = Column(DateTime, nullable=False)  # UTC naif
    tanggal_wib = Column(Date, nullable=False)  # tanggal WIB dari `waktu`, diisi saat tulis (kolom ini yang dikelompokkan)
    metode = Column(String(10), nullable=False)
    subtotal = Column(Integer, nullable=False)
    ongkir = Column(Integer, nullable=False, default=0, server_default="0")
    alasan = Column(String(255), nullable=True)  # wajib untuk pembatalan (dijaga di endpoint)
    catatan = Column(String(255), nullable=True)
    dibuat_oleh = Column(String(50), nullable=True)
    provinsi = Column(String(100), nullable=True)
    kota = Column(String(100), nullable=True)
    dipesan_pada = Column(DateTime, nullable=True)  # salinan orders.tanggal, UTC naif
    alasan_kode = Column(String(30), nullable=True)  # barang_rusak | salah_kirim | pembeli_membatalkan | pembayaran_bermasalah | lainnya
    stok_dikembalikan = Column(Boolean, nullable=True)  # hanya bermakna pada pembatalan; NULL pada penjualan dan pembatalan lama tanpa catatan

    items = relationship("PenjualanItem", back_populates="penjualan", order_by="PenjualanItem.id")

    __table_args__ = (
        UniqueConstraint("nomor_order", "jenis", name="uq_penjualan_nomor_order_jenis"),
        Index("ix_penjualan_tanggal_wib", "tanggal_wib"),
    )


class PenjualanItem(Base):
    """Isi satu baris buku penjualan. SALINAN (nama produk, berat, harga) pada saat kejadian, bukan rujukan ke
    produk: `produk_varian_id` bukan foreign key. `jumlah` negatif pada pembatalan. `kategori` = salinan nama kategori produk
    pada saat kejadian; ia milik ITEM (bukan baris penjualan) karena satu pesanan bisa berisi produk berkategori berbeda.
    NULL bila produknya tidak berkategori atau (pada baris lama) kategorinya sudah tidak dapat ditelusuri."""
    __tablename__ = "penjualan_item"
    id = Column(Integer, primary_key=True)
    penjualan_id = Column(Integer, ForeignKey("penjualan.id"), nullable=False)
    produk_varian_id = Column(Integer, nullable=False)
    nama_produk = Column(String(150), nullable=False)
    berat_kg = Column(Double, nullable=False)
    harga_satuan = Column(Integer, nullable=False)
    jumlah = Column(Integer, nullable=False)
    kategori = Column(String(100), nullable=True)

    penjualan = relationship("Penjualan", back_populates="items")

    __table_args__ = (Index("ix_penjualan_item_penjualan_id", "penjualan_id"),)


class MutasiStok(Base):
    """Buku mutasi stok yang hanya bertambah.

    `produk_varian_id` sengaja tanpa foreign key agar jejak tetap ada sesudah varian dihapus. `jumlah` adalah perubahan
    stok bertanda (+/-), sedangkan `stok_sesudah` adalah saldo varian tepat setelah kejadian dalam transaksi yang sama.
    Semua penulisan dilakukan oleh `app.mutasi_stok.ubah_stok`.
    """
    __tablename__ = "mutasi_stok"
    id = Column(Integer, primary_key=True)
    waktu = Column(DateTime, nullable=False)  # UTC naif
    tanggal_wib = Column(Date, nullable=False)
    produk_varian_id = Column(Integer, nullable=False)  # bukan foreign key
    jenis = Column(String(40), nullable=False)
    jumlah = Column(Integer, nullable=False)  # perubahan saldo; angka negatif tetap angka
    stok_sesudah = Column(Integer, nullable=False)
    rujukan_jenis = Column(String(40), nullable=True)
    rujukan_id = Column(Integer, nullable=True)  # bukan foreign key
    oleh = Column(String(50), nullable=False)

    __table_args__ = (
        Index("ix_mutasi_stok_varian_waktu", "produk_varian_id", "waktu", "id"),
        Index("ix_mutasi_stok_tanggal_wib", "tanggal_wib"),
    )


class RekapBulanan(Base):
    """Bukti beku penutupan bulan dari buku penjualan. Hanya bertambah dan tidak pernah dibersihkan.

    Angka pada tabel ini tidak dipakai menggantikan laporan hitung-ulang; checksum dibandingkan setiap laporan dibuka.
    Tidak memiliki foreign key ke buku karena buku dan rekap sama-sama merupakan catatan permanen.
    """
    __tablename__ = "rekap_bulanan"
    bulan = Column(String(7), primary_key=True)  # YYYY-MM
    penjualan = Column(Integer, nullable=False)
    pembatalan = Column(Integer, nullable=False)  # bertanda negatif, sama dengan buku
    bersih = Column(Integer, nullable=False)
    ongkir = Column(Integer, nullable=False)  # bertanda sesuai baris buku
    total_diterima = Column(Integer, nullable=False)
    pesanan_terjual = Column(Integer, nullable=False)
    pesanan_dibatalkan = Column(Integer, nullable=False)
    pcs_bersih = Column(Integer, nullable=False)
    jumlah_baris_buku = Column(Integer, nullable=False)
    id_buku_terakhir = Column(Integer, nullable=True)
    checksum = Column(String(64), nullable=False)
    ditutup_oleh = Column(String(50), nullable=False)
    ditutup_pada = Column(DateTime, nullable=False)  # UTC naif


def _rekap_bulanan_hanya_bertambah(mapper, connection, target):
    raise RuntimeError("Rekap bulanan hanya bertambah: bukti penutupan tidak boleh diubah atau dihapus.")


event.listen(RekapBulanan, "before_update", _rekap_bulanan_hanya_bertambah)
event.listen(RekapBulanan, "before_delete", _rekap_bulanan_hanya_bertambah)


class HasilPemeriksaan(Base):
    """Hasil tujuh pemeriksaan konsistensi harian (P14).

    `tanggal_wib` ditambahkan sebagai kunci idempotensi: satu hasil per nama cek per hari. Run ulang pada hari yang sama
    memperbarui hasil hari itu, bukan menggandakan catatan. `detail` berisi ID internal dan ringkasan teknis, tanpa data
    pribadi pembeli.
    """
    __tablename__ = "hasil_pemeriksaan"
    id = Column(Integer, primary_key=True)
    waktu = Column(DateTime, nullable=False)  # UTC naif
    tanggal_wib = Column(Date, nullable=False)
    nama_cek = Column(String(60), nullable=False)
    status = Column(String(16), nullable=False)  # lulus | temuan | dilewati
    detail = Column(Text, nullable=False)

    __table_args__ = (
        UniqueConstraint("tanggal_wib", "nama_cek", name="uq_hasil_pemeriksaan_tanggal_nama"),
        Index("ix_hasil_pemeriksaan_tanggal_wib", "tanggal_wib"),
    )


class SnapshotStok(Base):
    """Foto stok akhir hari: satu baris per (tanggal WIB, varian). Hanya bertambah.

    Stok di `produk_varian` hanya satu angka yang berubah terus, jadi "stok akhir Oktober" tidak bisa dihitung ulang
    kemudian. Tabel ini merekamnya. `manage.py tutup-hari` (dijalankan SEKALI per hari oleh timer systemd, bukan oleh
    worker uvicorn) mengisinya lewat `app/tutup_hari.py`.

    `tanggal_wib` adalah hari yang DITUTUP: baris tanggal 31 Okt = stok akhir 31 Okt, yang diambil beberapa menit sesudah
    hari itu berakhir (biasanya 00.05 WIB). `diambil_pada` mencatat waktu pengambilan APA ADANYA (UTC naif), bukan tengah
    malam. `susulan` = true bila baris dibuat jauh terlambat (server mati atau tugas gagal): nilai `stok` di baris susulan
    adalah stok PADA `diambil_pada`, bukan stok akhir hari itu, dan harus ditampilkan sebagai perkiraan. Foto yang
    terlewat tidak bisa dibuat ulang dengan benar.

    Nama produk, berat, dan harga adalah SALINAN pada saat pengambilan. `produk_varian_id` sengaja BUKAN foreign key
    (seperti di buku penjualan): varian boleh dihapus tanpa menghapus atau menghalangi riwayatnya. Tidak memuat data pembeli.
    Aplikasi tidak pernah UPDATE/DELETE tabel ini (dijaga event ORM di bawah); baris ditulis dengan INSERT IGNORE.
    """
    __tablename__ = "snapshot_stok"
    id = Column(Integer, primary_key=True)
    tanggal_wib = Column(Date, nullable=False)  # hari yang ditutup (stok AKHIR hari ini)
    produk_varian_id = Column(Integer, nullable=False)  # bukan foreign key
    nama_produk = Column(String(150), nullable=False)  # salinan produk.nama saat diambil
    berat_kg = Column(Double, nullable=False)
    harga = Column(Integer, nullable=False)
    stok = Column(Integer, nullable=False)
    diambil_pada = Column(DateTime, nullable=False)  # UTC naif, waktu pengambilan sebenarnya
    susulan = Column(Boolean, nullable=False, default=False, server_default="0")

    __table_args__ = (UniqueConstraint("tanggal_wib", "produk_varian_id", name="uq_snapshot_stok_tanggal_varian"),)


def _buku_hanya_bertambah(mapper, connection, target):
    raise RuntimeError(
        "Buku penjualan hanya bertambah: baris penjualan/pembatalan tidak boleh diubah atau dihapus. "
        "Koreksi dicatat sebagai baris pembatalan baru."
    )


for _kelas in (Penjualan, PenjualanItem):
    event.listen(_kelas, "before_update", _buku_hanya_bertambah)
    event.listen(_kelas, "before_delete", _buku_hanya_bertambah)


class RiwayatHarga(Base):
    """Riwayat perubahan harga varian (P2). Satu baris per perubahan, ditulis saat harga berubah oleh `riwayat.catat_harga`.

    Pola yang sama dengan buku penjualan: HANYA BERTAMBAH (dijaga event ORM di bawah), `produk_varian_id` sengaja BUKAN
    foreign key (varian boleh dihapus, riwayatnya tetap), tanpa data pembeli, dan ditulis dalam transaksi yang sama dengan
    perubahan harganya. `harga_lama` NULL berarti baris pembuatan varian. Tidak ada riwayat untuk harga sebelum P2 dipasang
    (tidak dikarang). `waktu` UTC naif tanpa mikrodetik: untuk urutan kejadian yang tepat pakai `id`, bukan `waktu`.
    `oleh` = username admin.
    """
    __tablename__ = "riwayat_harga"
    id = Column(Integer, primary_key=True)
    produk_varian_id = Column(Integer, nullable=False)
    harga_lama = Column(Integer, nullable=True)  # NULL = varian baru dibuat
    harga_baru = Column(Integer, nullable=False)
    waktu = Column(DateTime, nullable=False)  # UTC naif
    oleh = Column(String(50), nullable=False)

    __table_args__ = (Index("ix_riwayat_harga_varian_waktu", "produk_varian_id", "waktu"),)


class RiwayatStatusOrder(Base):
    """Riwayat tahap pesanan (P2). Satu baris per perpindahan tahap, ditulis oleh `riwayat.catat_status`.

    `dari_tahap` dan `ke_tahap` memakai nama tahap rangkuman `status_order.tahap_order` (menunggu_alamat, menunggu_pembayaran,
    dikonfirmasi, ditolak, dibatalkan, kedaluwarsa) ditambah `dihapus` saat pesanan dihapus. `dari_tahap` NULL = pesanan baru
    dibuat. Pembatalan penjualan dan pembatalan oleh pembeli sama-sama `ke_tahap = dibatalkan`; yang membedakan `dari_tahap`
    (dikonfirmasi vs menunggu_alamat) dan `oleh`.

    HANYA BERTAMBAH, `nomor_order` sengaja BUKAN foreign key (pesanan boleh dihapus, riwayatnya tetap), tanpa data pembeli,
    dan ditulis dalam transaksi yang sama dengan perpindahan tahapnya. `oleh` = username admin, "pembeli", atau "sistem"
    (tindakan otomatis). Tidak ada riwayat untuk pesanan sebelum P2 dipasang (tidak dikarang). `waktu` UTC naif tanpa
    mikrodetik: untuk urutan kejadian yang tepat pakai `id`, bukan `waktu`.
    """
    __tablename__ = "riwayat_status_order"
    id = Column(Integer, primary_key=True)
    nomor_order = Column(Integer, nullable=False)
    dari_tahap = Column(String(30), nullable=True)  # NULL = pesanan baru dibuat
    ke_tahap = Column(String(30), nullable=False)
    waktu = Column(DateTime, nullable=False)  # UTC naif
    oleh = Column(String(50), nullable=False)

    __table_args__ = (Index("ix_riwayat_status_order_nomor_order_waktu", "nomor_order", "waktu"),)


def _riwayat_hanya_bertambah(mapper, connection, target):
    raise RuntimeError(
        "Riwayat hanya bertambah: baris riwayat harga/status pesanan tidak boleh diubah atau dihapus. "
        "Koreksi dicatat sebagai baris riwayat baru."
    )


for _kelas in (RiwayatHarga, RiwayatStatusOrder):
    event.listen(_kelas, "before_update", _riwayat_hanya_bertambah)
    event.listen(_kelas, "before_delete", _riwayat_hanya_bertambah)

def _snapshot_hanya_bertambah(mapper, connection, target):
    raise RuntimeError(
        "snapshot_stok hanya bertambah: foto stok harian tidak boleh diubah atau dihapus lewat ORM. "
        "Foto yang terlewat tidak bisa dibuat ulang dengan benar."
    )


def _mutasi_stok_hanya_bertambah(mapper, connection, target):
    raise RuntimeError(
        "mutasi_stok hanya bertambah: catatan perubahan stok tidak boleh diubah atau dihapus. "
        "Koreksi harus ditulis sebagai mutasi stok baru."
    )


event.listen(SnapshotStok, "before_update", _snapshot_hanya_bertambah)
event.listen(SnapshotStok, "before_delete", _snapshot_hanya_bertambah)
event.listen(MutasiStok, "before_update", _mutasi_stok_hanya_bertambah)
event.listen(MutasiStok, "before_delete", _mutasi_stok_hanya_bertambah)


class LogAktivitas(Base):
    """Log aktivitas (P16): satu baris per tindakan penting admin. Hanya bertambah (dijaga di bawah oleh event ORM, seperti buku
    penjualan), ditulis dalam transaksi yang SAMA dengan tindakannya oleh `app.log_aktivitas.catat`: tindakan gagal = lognya ikut batal.

    `waktu` UTC naif (tanggal WIB dihitung saat dibaca). `oleh` = username pelaku (`manage.py` bila lewat perintah server). `aksi` salah
    satu `log_aktivitas.AKSI_SAH`. `objek` = penunjuk singkat ("pesanan:12", "varian:3", "akun:budi"). `ringkasan` = kalimat pendek
    yang disusun KODE dari angka dan kode baku. TANPA data pribadi: tidak ada nama, telepon, alamat pembeli, dan tidak ada teks bebas
    yang diketik admin (alasan bebas pembatalan tetap hanya di buku penjualan)."""
    __tablename__ = "log_aktivitas"
    id = Column(Integer, primary_key=True)
    waktu = Column(DateTime, nullable=False, default=_sekarang)
    oleh = Column(String(50), nullable=False)
    aksi = Column(String(40), nullable=False)
    objek = Column(String(100), nullable=True)
    ringkasan = Column(String(500), nullable=False)

    __table_args__ = (
        Index("ix_log_aktivitas_waktu", "waktu"),
        Index("ix_log_aktivitas_aksi_waktu", "aksi", "waktu"),
    )


def _log_hanya_bertambah(mapper, connection, target):
    raise RuntimeError("Log aktivitas hanya bertambah: barisnya tidak boleh diubah atau dihapus.")


event.listen(LogAktivitas, "before_update", _log_hanya_bertambah)
event.listen(LogAktivitas, "before_delete", _log_hanya_bertambah)


class PenghapusanData(Base):
    """Audit anonimisasi P17. Tidak menyimpan PII; hanya pelaku, kode alasan, dan ID order/pesan untuk replay."""
    __tablename__ = "penghapusan_data"
    id = Column(Integer, primary_key=True)
    waktu = Column(DateTime, nullable=False, default=_sekarang)
    oleh = Column(String(50), nullable=False)
    alasan = Column(String(40), nullable=False)
    # JSON array ID pesanan, disimpan sebagai TEXT agar kompatibel dengan MySQL dan proses pemulihan lintas versi.
    nomor_order_yang_terdampak = Column(Text, nullable=False)
    # ID pesan kontak disimpan tanpa isi/nama/telepon agar anonimisasi bisa diterapkan ulang setelah pemulihan cadangan.
    pesan_kontak_yang_terdampak = Column(Text, nullable=False, default="[]", server_default="[]")

    __table_args__ = (Index("ix_penghapusan_data_waktu", "waktu"),)


def _penghapusan_data_hanya_bertambah(mapper, connection, target):
    raise RuntimeError("Audit anonimisasi hanya bertambah: barisnya tidak boleh diubah atau dihapus.")


event.listen(PenghapusanData, "before_update", _penghapusan_data_hanya_bertambah)
event.listen(PenghapusanData, "before_delete", _penghapusan_data_hanya_bertambah)


def _pastikan_ada_pemilik_lain(connection, user_id) -> None:
    """Kunci SEMUA baris pemilik (urut id, supaya dua penurunan serentak antre dan bukan saling menunggu) lalu pastikan ada pemilik
    selain `user_id`. Pembacaan berkunci melihat data terbaru yang sudah di-commit, jadi dua orang yang menurunkan dua pemilik
    berbeda secara bersamaan tidak bisa membuat sistem tanpa pemilik: yang kedua menunggu, lalu ditolak."""
    pemilik = connection.execute(
        select(User.id).where(User.peran == PERAN_PEMILIK).order_by(User.id).with_for_update()
    ).scalars().all()
    if not any(p != user_id for p in pemilik):
        raise PemilikTerakhirError(
            "Akun ini satu-satunya pemilik, jadi tidak boleh diturunkan atau dihapus. Angkat akun lain menjadi pemilik dulu "
            "(python manage.py atur-peran USERNAME pemilik)."
        )


def _jaga_pemilik_diubah(mapper, connection, target):
    riwayat = inspect(target).attrs.peran.history
    if riwayat.has_changes() and PERAN_PEMILIK in riwayat.deleted and target.peran != PERAN_PEMILIK:
        _pastikan_ada_pemilik_lain(connection, target.id)


def _jaga_pemilik_dihapus(mapper, connection, target):
    if target.peran == PERAN_PEMILIK:
        _pastikan_ada_pemilik_lain(connection, target.id)


event.listen(User, "before_update", _jaga_pemilik_diubah)
event.listen(User, "before_delete", _jaga_pemilik_dihapus)
