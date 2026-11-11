import json
import logging
import mimetypes
import shutil
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import konten_skema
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
            db.add(ProdukVarian(produk_id=produk.id, berat=v["berat"], harga=v["harga"], stok=v["stok"]))
        dibuat += 1

    _simpan_catatan(db, KUNCI_KATALOG, "terisi")
    db.commit()
    return dibuat


def _ambil_kunci(db: Session) -> bool:
    sekarang = datetime.now(UTC)
    try:
        db.add(Pengaturan(kunci=KUNCI_KUNCI, nilai=sekarang.isoformat()))
        db.commit()
        return True
    except IntegrityError:
        db.rollback()
    baris = db.get(Pengaturan, KUNCI_KUNCI)
    if baris is None:
        return False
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


def isi_awal() -> dict:
    if not inspect(engine).has_table("pengaturan"):
        raise RuntimeError("Tabel 'pengaturan' belum ada. Jalankan migrasi dulu: alembic upgrade head (atau python manage.py siapkan)")
    with SessionLocal() as db:
        if not _ambil_kunci(db):
            logger.info("Proses lain sedang mengisi konten bawaan; dilewati")
            return {"konten": 0, "produk": 0}
        try:
            konten = isi_konten(db)
            produk = isi_katalog(db)
        finally:
            _lepas_kunci(db)
    if konten or produk:
        logger.info("Konten bawaan diisi: %s item konten, %s produk contoh", konten, produk)
    return {"konten": konten, "produk": produk}
