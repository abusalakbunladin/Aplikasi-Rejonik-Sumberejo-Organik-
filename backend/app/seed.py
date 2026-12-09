"""Mengisi konten situs dan katalog contoh saat pertama kali dijalankan.

Semua teks dan gambar halaman publik disimpan di database + folder uploads (bukan di kode frontend). Berkas
konten_bawaan.json dan folder seed_media/ menyimpan isi awalnya, yaitu persis tampilan situs sebelum dipindah
ke backend. Setelah terisi, admin yang memegang kendali lewat menu "Konten Halaman" dan "Media".

Aturan penting: isi bawaan HANYA ditambahkan, tidak pernah menimpa. Setiap bagian dicatat di tabel `pengaturan`
setelah diisi, jadi bila admin menghapus semua isi sebuah daftar (mis. FAQ), isinya tidak muncul lagi saat restart.
"""
import json
import logging
import mimetypes
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import konten_skema, mutasi_stok
from app.database import SessionLocal, engine
from app.models import Kategori, KontenSitus, Media, Pengaturan, Produk, ProdukVarian
from app.storage import UPLOAD_DIR

logger = logging.getLogger(__name__)

FOLDER_SEED_MEDIA = Path(__file__).with_name("seed_media")
KUNCI_KONTEN = "konten_terisi"
KUNCI_KATALOG = "katalog_terisi"
KUNCI_KUNCI = "seed_kunci"
BATAS_KUNCI_DETIK = 120


def _baca_catatan(db: Session, kunci: str):
    baris = db.get(Pengaturan, kunci)
    return None if baris is None or baris.nilai is None else json.loads(baris.nilai)


def _simpan_catatan(db: Session, kunci: str, nilai) -> None:
    teks = json.dumps(nilai, ensure_ascii=False)
    baris = db.get(Pengaturan, kunci)
    if baris is None:
        db.add(Pengaturan(kunci=kunci, nilai=teks))
    else:
        baris.nilai = teks


def _media_bawaan(db: Session, nama_seed: str | None, cache: dict) -> Media | None:
    """Pastikan gambar bawaan ada di folder uploads dan tercatat di tabel media."""
    if not nama_seed:
        return None
    if nama_seed in cache:
        return cache[nama_seed]

    sumber = FOLDER_SEED_MEDIA / nama_seed
    if not sumber.is_file():
        logger.warning("Gambar bawaan '%s' tidak ada di %s, dilewati", nama_seed, FOLDER_SEED_MEDIA)
        cache[nama_seed] = None
        return None

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    tujuan = UPLOAD_DIR / nama_seed
    if not tujuan.exists():
        shutil.copyfile(sumber, tujuan)

    media = db.query(Media).filter(Media.nama_file == nama_seed).first()
    if media is None:
        info = konten_skema.muat().get("media", {}).get(nama_seed, {})
        media = Media(
            nama_file=nama_seed,
            nama_asli=(info.get("asli") or nama_seed)[:255],
            mime=mimetypes.guess_type(nama_seed)[0] or "application/octet-stream",
            ukuran_byte=sumber.stat().st_size,
            alt_text=(info.get("alt") or None),
        )
        db.add(media)
        db.flush()
    cache[nama_seed] = media
    return media


def isi_konten(db: Session) -> int:
    """Tambahkan isi bawaan untuk setiap bagian yang belum pernah diisi. Mengembalikan jumlah item baru."""
    terisi = set(_baca_catatan(db, KUNCI_KONTEN) or [])
    cache: dict = {}
    dibuat = 0

    for b in konten_skema.daftar_bagian():
        kunci = f"{b['halaman']}/{b['nama']}"
        if kunci in terisi:
            continue
        sudah_ada = db.query(KontenSitus.id).filter(KontenSitus.halaman == b["halaman"], KontenSitus.bagian == b["nama"]).first()
        if sudah_ada is None:
            for urutan, item in enumerate(b["item"]):
                gambar = _media_bawaan(db, item.get("gambar"), cache)
                gambar2 = _media_bawaan(db, item.get("gambar2"), cache)
                db.add(KontenSitus(
                    halaman=b["halaman"], bagian=b["nama"], urutan=urutan,
                    judul=item.get("judul"), subjudul=item.get("subjudul"), deskripsi=item.get("deskripsi"),
                    gambar_id=gambar.id if gambar else None, gambar2_id=gambar2.id if gambar2 else None,
                    data=item.get("data") or None, aktif=True,
                ))
                dibuat += 1
        terisi.add(kunci)

    _simpan_catatan(db, KUNCI_KONTEN, sorted(terisi))
    db.commit()
    return dibuat


def isi_katalog(db: Session) -> int:
    """Buat contoh produk bila database belum punya produk sama sekali. Mengembalikan jumlah produk baru."""
    if _baca_catatan(db, KUNCI_KATALOG) is not None:
        return 0
    katalog = konten_skema.katalog_bawaan()
    if db.query(Produk.id).first() is not None or not katalog:
        _simpan_catatan(db, KUNCI_KATALOG, "dilewati")
        db.commit()
        return 0

    kategori = db.query(Kategori).filter(Kategori.nama == katalog["kategori"]).first()
    if kategori is None:
        kategori = Kategori(nama=katalog["kategori"])
        db.add(kategori)
        db.flush()

    cache: dict = {}
    dibuat = 0
    for p in katalog["produk"]:
        gambar = _media_bawaan(db, p.get("gambar"), cache)
        produk = Produk(nama=p["nama"], kategori_id=kategori.id, deskripsi=p.get("deskripsi"), gambar_id=gambar.id if gambar else None)
        db.add(produk)
        db.flush()
        for v in p["varian"]:
            varian = ProdukVarian(produk_id=produk.id, berat=v["berat"], harga=v["harga"])
            db.add(varian)
            db.flush()
            mutasi_stok.ubah_stok(
                db, varian.id, int(v["stok"]), "saldo_awal",
                rujukan_jenis="seed", rujukan_id=varian.id, oleh="seed",
            )
        dibuat += 1

    _simpan_catatan(db, KUNCI_KATALOG, "terisi")
    db.commit()
    return dibuat


def _ambil_kunci(db: Session) -> bool:
    """Hanya satu proses yang boleh mengisi pada satu waktu (server produksi menjalankan beberapa worker uvicorn
    yang start bersamaan). Kunci = satu baris di tabel pengaturan; kunci yang menggantung >2 menit dianggap basi."""
    sekarang = datetime.now(UTC)
    try:
        db.add(Pengaturan(kunci=KUNCI_KUNCI, nilai=sekarang.isoformat()))
        db.commit()
        return True
    except IntegrityError:
        db.rollback()
    baris = db.get(Pengaturan, KUNCI_KUNCI)
    if baris is None:
        return False  # dilepas tepat saat ini: proses lain baru selesai, tidak ada lagi yang perlu diisi
    try:
        umur = (sekarang - datetime.fromisoformat(baris.nilai)).total_seconds()
    except (TypeError, ValueError):
        umur = BATAS_KUNCI_DETIK + 1
    if umur <= BATAS_KUNCI_DETIK:
        return False
    baris.nilai = sekarang.isoformat()
    db.commit()
    return True


def _lepas_kunci(db: Session) -> None:
    db.rollback()
    baris = db.get(Pengaturan, KUNCI_KUNCI)
    if baris is not None:
        db.delete(baris)
        db.commit()


def produk_contoh_aktif() -> bool:
    """Produk contoh (Original, Aromatik, Merah) HANYA dibuat bila diminta eksplisit: ISI_PRODUK_CONTOH=true.

    Berbeda dengan teks dan gambar situs (tanpa itu halaman publik kosong), produk contoh bukan data sungguhan:
    harganya palsu dan bisa tampil ke pelanggan di toko yang sebenarnya. Karena itu bawaannya mati.
    """
    return (os.getenv("ISI_PRODUK_CONTOH") or "false").strip().lower() == "true"


def setel_ulang_bagian(db: Session, halaman: str, nama: str) -> int:
    """Kembalikan SATU bagian halaman ke isi bawaan (konten_bawaan.json). Isi yang ada di bagian itu DIHAPUS lalu
    diisi ulang. Untuk pengembang yang mengubah konten_bawaan.json: isi bawaan biasa tidak pernah menimpa data.
    Mengembalikan jumlah item yang diisi."""
    bagian = konten_skema.cari_bagian(halaman, nama)
    if bagian is None:
        raise ValueError(f"Bagian '{halaman}/{nama}' tidak ada di konten_bawaan.json (lihat: python manage.py konten-bawaan --daftar)")
    db.query(KontenSitus).filter(KontenSitus.halaman == halaman, KontenSitus.bagian == nama).delete(synchronize_session=False)
    cache: dict = {}
    for urutan, item in enumerate(bagian["item"]):
        gambar = _media_bawaan(db, item.get("gambar"), cache)
        gambar2 = _media_bawaan(db, item.get("gambar2"), cache)
        db.add(KontenSitus(
            halaman=halaman, bagian=nama, urutan=urutan,
            judul=item.get("judul"), subjudul=item.get("subjudul"), deskripsi=item.get("deskripsi"),
            gambar_id=gambar.id if gambar else None, gambar2_id=gambar2.id if gambar2 else None,
            data=item.get("data") or None, aktif=True,
        ))
    terisi = set(_baca_catatan(db, KUNCI_KONTEN) or [])
    terisi.add(f"{halaman}/{nama}")
    _simpan_catatan(db, KUNCI_KONTEN, sorted(terisi))
    db.commit()
    return len(bagian["item"])


def isi_awal(produk_contoh: bool | None = None) -> dict:
    """Dipanggil saat server start dan oleh `python manage.py siapkan`.

    Teks dan gambar situs selalu dilengkapi (hanya menambah). Produk contoh hanya bila `produk_contoh` True, atau
    (bila tidak diisi) ISI_PRODUK_CONTOH=true."""
    if produk_contoh is None:
        produk_contoh = produk_contoh_aktif()
    if not inspect(engine).has_table("pengaturan"):
        raise RuntimeError("Tabel 'pengaturan' belum ada. Jalankan migrasi dulu: alembic upgrade head (atau python manage.py siapkan)")
    with SessionLocal() as db:
        if not _ambil_kunci(db):
            logger.info("Proses lain sedang mengisi konten bawaan; dilewati")
            return {"konten": 0, "produk": 0}
        try:
            konten = isi_konten(db)
            produk = isi_katalog(db) if produk_contoh else 0
        finally:
            _lepas_kunci(db)
    if konten or produk:
        logger.info("Konten bawaan diisi: %s item konten, %s produk contoh", konten, produk)
    return {"konten": konten, "produk": produk}
