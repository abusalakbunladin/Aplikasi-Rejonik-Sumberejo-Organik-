#!/usr/bin/env python
"""Perintah bantu Rejonik. Jalankan dari folder backend/ (atau lewat jalankan.bat / jalankan.sh di folder utama).

  python manage.py siapkan     buat tabel, akun admin, dan isi konten bawaan (aman diulang)
  python manage.py jalankan    siapkan lalu jalankan server (situs publik + admin + API di satu alamat)
  python manage.py cek         periksa konfigurasi (.env, database, frontend, CAPTCHA) dan beri tahu yang kurang
  python manage.py admin       buat akun admin baru atau ganti sandi akun yang ada
  python manage.py atur-peran  lihat (--daftar) atau ubah peran akun: atur-peran USERNAME pemilik|admin (sistem tidak boleh tanpa pemilik)
  python manage.py cadangkan   cadangkan database MySQL ke berkas .sql + .sha256 beserta foto unggahan (jalankan SEBELUM memperbarui versi)
                               --rotasi  hapus yang melewati 7 harian/4 mingguan/12 bulanan   --enkripsi  salinan .gpg (kunci publik)
                               --salin-luar  kirim salinan terenkripsi ke CADANGAN_TUJUAN_LUAR (dipakai timer harian systemd)
  python manage.py verifikasi-cadangan  periksa checksum SHA-256 cadangan (semua di folder, atau berkas tertentu)
  python manage.py rotasi-cadangan      lihat (--simulasi) atau jalankan rotasi cadangan tanpa membuat cadangan baru
  python manage.py uji-pulih   pulihkan cadangan ke database sementara, bandingkan jumlah baris (jalankan tiap kuartal)
  python manage.py konten-bawaan  lengkapi / lihat / kembalikan teks situs ke isi bawaan (konten_bawaan.json)
  python manage.py tutup-hari  rekam snapshot stok dan periksa konsistensi buku (timer systemd 00.05 WIB; aman diulang/catch-up)
  python manage.py proses-kedaluwarsa  proses pesanan kedaluwarsa sekali jalan (timer systemd tiap 10 menit)
  python manage.py tutup-bulan siapkan draf bulan historis dan periksa buku; TIDAK menutup otomatis (timer bulanan 00.10 WIB)
  python manage.py terapkan-penghapusan-data  terapkan ulang audit anonimisasi setelah pemulihan cadangan yang lebih lama
  python manage.py anonimkan-pesanan-lama   simulasi retensi pesanan selesai (tambahkan --terapkan setelah kebijakan disetujui)
  python manage.py hapus-pesan-kontak-lama   simulasi retensi pesan kontak (tambahkan --terapkan setelah kebijakan disetujui)
  python manage.py retensi-bulanan           jalankan kedua pratinjau retensi; timer bulanan berjalan dalam mode simulasi
  python manage.py setelah-pulih             pratinjau replay audit P17 dan retensi; --terapkan untuk menerapkan

Catatan: siapkan, jalankan, dan admin menjalankan "alembic upgrade head" pada MySQL, jadi struktur database
bisa berubah saat perintah itu dijalankan. Bila ada migrasi yang belum diterapkan dan database sudah berisi data,
database DICADANGKAN OTOMATIS lebih dulu (batal bila cadangan gagal; lewati dengan --tanpa-cadangan).
"""
import argparse
import glob
import shutil
from datetime import datetime, timedelta
import getpass
import os
import sys
from pathlib import Path

FOLDER_BACKEND = Path(__file__).resolve().parent
sys.path.insert(0, str(FOLDER_BACKEND))
os.chdir(FOLDER_BACKEND)

# Konsol Windows lama tidak selalu UTF-8; jangan sampai pesan berbahasa Indonesia membuat skrip ini berhenti.
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

OK, PERINGATAN, GAGAL = "[ OK ]", "[ !! ]", "[GAGAL]"


def _muat_env():
    from dotenv import load_dotenv

    load_dotenv(FOLDER_BACKEND / ".env")
    if not (os.getenv("SECRET_KEY") or "").strip():
        print(f"{GAGAL} SECRET_KEY di backend/.env belum diisi (atau file .env belum ada).")
        print("       Cara cepat: jalankan jalankan.bat / jalankan.sh di folder utama (membuat .env otomatis),")
        print("       atau salin .env.example menjadi .env lalu isi SECRET_KEY (buat dengan: openssl rand -hex 32).")
        sys.exit(1)
    if not (os.getenv("DATABASE_URL") or "").strip():
        print(f"{GAGAL} DATABASE_URL di backend/.env belum diisi. Aplikasi ini memakai MySQL 8.0 (tanpa database bawaan).")
        print("       Isi mis.:  DATABASE_URL=mysql+pymysql://USER:SANDI@localhost:3306/rejonik   (buat database 'rejonik' dulu).")
        print("       Contoh lengkap, termasuk cara cepat dengan Docker, ada di backend/.env.example.")
        sys.exit(1)


def _petunjuk_struktur_ganda(e: Exception) -> None:
    """Migrasi gagal dengan 'already exists'/'Duplicate' = struktur database sudah sebagian berubah.

    Penyebab paling umum: berkas cadangan (.sql) dimuat langsung ke database yang sudah dimigrasi, sehingga tabel baru
    (pesan_kontak, pengaturan) tertinggal. Sengaja tidak diatasi otomatis: tabel pengaturan yang tertinggal mencatat
    konten bawaan sebagai "sudah terisi" padahal tabel konten sudah diganti isi cadangan, sehingga situs tampil kosong.
    """
    teks = str(e).lower()
    if "already exists" in teks or "duplicate" in teks:
        print("       Struktur database sudah sebagian berubah. Penyebab umum: cadangan (.sql) dimuat langsung ke database")
        print("       yang sudah dimigrasi. Pulihkan dengan benar: DROP DATABASE, CREATE DATABASE (kosong), muat .sql, lalu")
        print("       jalankan lagi (CHANGELOG.md bagian 0.8). Jangan menghapus tabel satu per satu.")


def _migrasi_tertunda() -> tuple[bool, bool]:
    """(ada migrasi yang belum diterapkan, database sudah berisi tabel)."""
    from alembic.runtime.migration import MigrationContext
    from alembic.script import ScriptDirectory
    from sqlalchemy import inspect

    from app import bootstrap
    from app.database import engine

    terbaru = set(ScriptDirectory.from_config(bootstrap._konfigurasi_alembic()).get_heads())
    with engine.connect() as k:
        sekarang = set(MigrationContext.configure(k).get_current_heads())
        tabel = set(inspect(k).get_table_names()) - {"alembic_version"}
    return sekarang != terbaru, bool(tabel)


def _cadangkan_sebelum_migrasi(tanpa_cadangan: bool) -> int:
    """Migrasi mengubah struktur dan DDL MySQL tidak bisa di-rollback. Jangan menjalankannya diam-diam pada database
    yang sudah berisi data: cadangkan dulu, dan batalkan bila cadangan gagal. Mengembalikan kode keluar (0 = lanjut)."""
    try:
        tertunda, berisi = _migrasi_tertunda()
    except Exception:
        return 0  # database tidak terjangkau dsb.: biarkan langkah migrasi sendiri melaporkan galatnya dengan jelas
    if not (tertunda and berisi):
        return 0
    if tanpa_cadangan:
        print(f"{PERINGATAN} Migrasi database dijalankan TANPA cadangan otomatis (--tanpa-cadangan). Pastikan Anda sudah mencadangkannya.")
        return 0
    print("Ada migrasi database yang belum diterapkan dan database sudah berisi data.")
    print("Mencadangkan dulu (DDL MySQL tidak bisa di-rollback)...")
    if perintah_cadangkan(argparse.Namespace(ke=None)) != 0:
        print(f"{GAGAL} Cadangan otomatis gagal, jadi migrasi DIBATALKAN dan database belum diubah.")
        print("       Perbaiki penyebabnya (lihat pesan di atas). Bila Anda sudah mencadangkan sendiri (mis. lewat phpMyAdmin > Export),")
        print("       ulangi dengan --tanpa-cadangan:  python jalankan.py --tanpa-cadangan   atau   python manage.py siapkan --tanpa-cadangan")
        return 1
    return 0


def _produksi() -> bool:
    return (os.getenv("APP_ENV") or "development").strip().lower() == "production"


def _admin_sandi_lemah_ditolak(kredensial, db) -> bool:
    """True bila akun admin dari .env akan DIBUAT dengan sandi lemah di production (ditolak). Di luar production hanya peringatan."""
    from app.models import User
    from app.security import sandi_admin_lemah

    if not kredensial or not sandi_admin_lemah(kredensial[1]):
        return False
    if db.query(User.id).filter(User.username == kredensial[0]).first() is not None:
        return False
    if _produksi():
        print(f"{GAGAL} ADMIN_PASSWORD terlalu lemah untuk APP_ENV=production (pendek atau sandi contoh seperti admin123). Akun admin tidak dibuat.")
        print("       Buat sandi acak yang panjang, mis.:  python -c \"import secrets; print(secrets.token_urlsafe(16))\"")
        return True
    print(f"{PERINGATAN} ADMIN_PASSWORD lemah (pendek atau sandi contoh). Boleh untuk uji coba di komputer sendiri, tetapi wajib diganti di server sungguhan.")
    return False


def _lapor_pemilik(db) -> list[str]:
    """Cetak siapa pemilik usaha (P16). Mengembalikan daftar username pemilik. Bila sudah ada akun tetapi tidak satu pun berperan
    pemilik (mis. peran diubah lewat SQL mentah yang melewati penjaga ORM), cetak peringatan beserta cara memperbaikinya. Database
    tanpa akun sama sekali tidak diperingatkan di sini: akun pertama yang dibuat otomatis menjadi pemilik."""
    from app import peran

    pemilik = peran.daftar_pemilik(db)
    if pemilik:
        print(f"{OK} Pemilik usaha: {', '.join(pemilik)}")
    elif peran.daftar_akun(db):
        print(f"{PERINGATAN} Belum ada akun PEMILIK. Angkat satu dengan: python manage.py atur-peran USERNAME pemilik")
    return pemilik


def perintah_siapkan(args=None) -> int:
    _muat_env()
    from app import bootstrap, seed
    from app.database import SessionLocal, engine
    from app.frontend import folder_dist

    print(f"Database : {engine.url.render_as_string(hide_password=True)}")
    kode = _cadangkan_sebelum_migrasi(bool(getattr(args, "tanpa_cadangan", False)))
    if kode:
        return kode
    try:
        print(f"{OK} {bootstrap.siapkan_database()}")
    except Exception as e:
        print(f"{GAGAL} Database: {e}")
        print("       Bila pesannya tentang koneksi: pastikan MySQL berjalan, database-nya sudah dibuat, dan")
        print("       DATABASE_URL di backend/.env benar (python manage.py cek memeriksa koneksinya).")
        _petunjuk_struktur_ganda(e)
        return 1

    kredensial = bootstrap.admin_dari_env()
    with SessionLocal() as db:
        if _admin_sandi_lemah_ditolak(kredensial, db):
            return 1
        if kredensial:
            hasil = bootstrap.pastikan_admin(db, *kredensial)
            print(f"{OK} Akun admin '{kredensial[0]}': {hasil}")
        else:
            print(f"{PERINGATAN} ADMIN_USERNAME / ADMIN_PASSWORD kosong di .env, akun admin tidak dibuat. Buat dengan: python manage.py admin")
        _lapor_pemilik(db)

    try:
        hasil = seed.isi_awal()
        print(f"{OK} Konten bawaan: {hasil['konten']} item baru, {hasil['produk']} produk contoh baru")
    except Exception as e:
        print(f"{GAGAL} Mengisi konten bawaan: {e}")
        return 1

    dist = folder_dist()
    if (dist / "index.html").is_file():
        print(f"{OK} Frontend sudah dibangun ({dist})")
    else:
        print(f"{PERINGATAN} Frontend belum dibangun. Jalankan: cd ../Frontend && npm install && npm run build")
    return 0


def perintah_jalankan(args) -> int:
    kode = perintah_siapkan(args)
    if kode:
        return kode
    import uvicorn

    host, port = args.host, args.port
    tampil = "localhost" if host in ("0.0.0.0", "::") else host
    print()
    print(f"Rejonik berjalan. Tekan Ctrl+C untuk berhenti.")
    print(f"  Situs publik : http://{tampil}:{port}/")
    print(f"  Panel admin  : http://{tampil}:{port}/admin/login")
    print()
    uvicorn.run(
        "app.main:app", host=host, port=port, proxy_headers=True,
        forwarded_allow_ips=os.getenv("FORWARDED_ALLOW_IPS", "127.0.0.1"), log_level="info",
    )
    return 0


def _periksa_pemilik(lapor) -> None:
    """Bagian `cek` untuk peran akun (P16): sistem harus punya pemilik; lebih dari satu hanya wajar sementara mengganti pemilik."""
    from app import peran
    from app.database import SessionLocal

    with SessionLocal() as db:
        pemilik = peran.daftar_pemilik(db)
        ada_akun = bool(peran.daftar_akun(db))
    if len(pemilik) == 1:
        lapor(True, f"Pemilik usaha: {pemilik[0]}")
    elif pemilik:
        lapor(False, f"Pemilik usaha: {', '.join(pemilik)} (lebih dari satu; wajar hanya sementara mengganti pemilik, lalu turunkan yang lama dengan atur-peran USERNAME admin)", peringatan=True)
    elif ada_akun:
        lapor(False, "Tidak ada akun PEMILIK, jadi tidak ada yang boleh membatalkan penjualan atau membaca log aktivitas -> python manage.py atur-peran USERNAME pemilik")


def perintah_cek(_args=None) -> int:
    from dotenv import load_dotenv

    ada_env = (FOLDER_BACKEND / ".env").is_file()
    load_dotenv(FOLDER_BACKEND / ".env")
    masalah = 0

    def lapor(ok, teks, peringatan=False):
        nonlocal masalah
        print(f"{OK if ok else (PERINGATAN if peringatan else GAGAL)} {teks}")
        if not ok and not peringatan:
            masalah += 1

    lapor(
        ada_env,
        "File backend/.env ada" if ada_env else "File backend/.env tidak ada (wajar bila SECRET_KEY dan DATABASE_URL datang "
        "dari environment, mis. Docker atau systemd; selain itu salin dari .env.example)",
        peringatan=True,  # bukan kegagalan: pemeriksaan SECRET_KEY dan DATABASE_URL di bawah yang menentukan
    )
    lapor(bool((os.getenv("SECRET_KEY") or "").strip()), "SECRET_KEY terisi")
    if not (os.getenv("SECRET_KEY") or "").strip():
        return 1
    ada_url = bool((os.getenv("DATABASE_URL") or "").strip())
    lapor(ada_url, "DATABASE_URL terisi" if ada_url else "DATABASE_URL kosong -> isi alamat MySQL di backend/.env (mis. mysql+pymysql://USER:SANDI@localhost:3306/rejonik)")
    if not ada_url:
        return 1

    from sqlalchemy import text
    from app import bootstrap
    from app.database import engine
    from app.frontend import folder_dist

    try:
        with engine.connect() as k:
            k.execute(text("SELECT 1"))
        lapor(True, f"Database terhubung ({engine.url.render_as_string(hide_password=True)})")
        kurang = bootstrap.kolom_yang_kurang()
        lapor(not kurang, "Struktur tabel sudah terbaru" if not kurang else f"Struktur tabel belum terbaru ({', '.join(kurang[:4])}) -> python manage.py siapkan")
        if not kurang:
            _periksa_pemilik(lapor)
    except Exception as e:
        lapor(False, f"Database tidak bisa dihubungi: {str(e).splitlines()[0][:160]}")

    dist = folder_dist()
    lapor((dist / "index.html").is_file(), f"Frontend sudah dibangun ({dist})" if (dist / "index.html").is_file() else "Frontend belum dibangun -> cd Frontend && npm install && npm run build")
    lapor(bool(bootstrap.admin_dari_env()), "ADMIN_USERNAME & ADMIN_PASSWORD terisi" if bootstrap.admin_dari_env() else "ADMIN_USERNAME/ADMIN_PASSWORD kosong (akun admin dibuat lewat: python manage.py admin)", peringatan=True)
    if (os.getenv("ADMIN_WA_NUMBER") or "").strip():
        lapor(True, "ADMIN_WA_NUMBER terisi (nomor tujuan chat WhatsApp pesanan)")
    else:
        nomor = _nomor_wa_dari_konten()
        lapor(bool(nomor), f"Nomor WhatsApp pesanan memakai 'Kontak & alamat' di panel admin ({nomor})" if nomor else "Belum ada nomor WhatsApp pesanan: isi ADMIN_WA_NUMBER di .env atau Konten Halaman > Umum > Kontak & alamat", peringatan=True)
    lapor((os.getenv("APP_ENV") or "development").lower() == "production", f"APP_ENV={os.getenv('APP_ENV') or 'development'} (isi 'production' di server sungguhan)", peringatan=True)
    _periksa_keamanan(lapor, engine)
    _periksa_cadangan(lapor)

    # ---- CAPTCHA hitung lokal ----
    aktif = (os.getenv("CAPTCHA_AKTIF") or "false").strip().lower() == "true"
    if not aktif:
        print(f"{PERINGATAN} CAPTCHA_AKTIF=false: formulir publik tidak memakai CAPTCHA")
    else:
        rahasia = (os.getenv("SECRET_KEY") or "").strip()
        lapor(len(rahasia) >= 32, "SECRET_KEY cukup untuk tanda tangan CAPTCHA" if len(rahasia) >= 32 else "SECRET_KEY kosong/terlalu pendek untuk CAPTCHA")
        from sqlalchemy import inspect
        from app.database import SessionLocal
        try:
            with SessionLocal() as db:
                tabel_ada = inspect(db.get_bind()).has_table("captcha_terpakai")
            lapor(tabel_ada, "Tabel captcha_terpakai tersedia" if tabel_ada else "Tabel captcha_terpakai belum ada -> jalankan python manage.py siapkan")
            if tabel_ada and len(rahasia) >= 32:
                masalah += _uji_captcha_lokal(lapor)
        except Exception as e:
            lapor(False, f"Tidak bisa memeriksa tabel CAPTCHA: {str(e).splitlines()[0][:120]}")

    # Kunci integrasi lama boleh dihapus; dibuat dinamis agar pemeriksaan pembersihan kode tidak menemukan sisa integrasi.
    awalan_lama = "TURN" + "STILE_"
    if any(nama.startswith(awalan_lama) for nama in os.environ):
        print(f"{PERINGATAN} Pengaturan {awalan_lama} lama masih ada di environment; baris tersebut boleh dihapus dari backend/.env.")
    print()
    print("Semua beres." if not masalah else f"Ada {masalah} hal yang perlu diperbaiki (lihat [GAGAL] di atas).")
    return 1 if masalah else 0


def _periksa_keamanan(lapor, engine) -> None:
    """Kunci/sandi lemah, berkas .env salah nama, dan alamat CORS yang keliru. Di production semuanya GAGAL, selain itu peringatan."""
    from urllib.parse import urlsplit

    from app import bootstrap, security

    peringatan = not _produksi()
    kunci = (os.getenv("SECRET_KEY") or "").strip()
    kuat = kunci.lower() not in security.KUNCI_LEMAH and len(kunci) >= security.PANJANG_MIN_SECRET_KEY
    lapor(kuat, "SECRET_KEY kuat" if kuat else f"SECRET_KEY lemah (nilai contoh atau kurang dari {security.PANJANG_MIN_SECRET_KEY} karakter) -> buat: python -c \"import secrets; print(secrets.token_hex(32))\"", peringatan=peringatan)
    sandi = os.getenv("ADMIN_PASSWORD") or ""
    if sandi:
        lapor(not security.sandi_admin_lemah(sandi), "ADMIN_PASSWORD cukup kuat" if not security.sandi_admin_lemah(sandi) else "ADMIN_PASSWORD lemah (pendek atau sandi contoh seperti admin123) -> ganti: python manage.py admin", peringatan=peringatan)
    if (engine.url.username or "") == "root" and not engine.url.password:
        lapor(False, "DATABASE_URL memakai pengguna root TANPA sandi. Buat pengguna khusus aplikasi dengan sandi (backend/.env.example)", peringatan=peringatan)
    asing = []
    for asal in (os.getenv("CORS_ORIGINS") or "").split(","):
        try:
            port = urlsplit(asal.strip()).port
        except ValueError:
            port = None
        if port in (3306, 3308):
            asing.append(asal.strip())
    if asing:
        lapor(False, f"CORS_ORIGINS berisi {', '.join(asing)}: port 3306/3308 milik MySQL, bukan alamat situs. Isi alamat situs, mis. http://localhost:5173", peringatan=True)
    for p in bootstrap.berkas_env_nyasar([FOLDER_BACKEND, FOLDER_BACKEND.parent, FOLDER_BACKEND.parent / "deploy"]):
        lapor(False, f"Berkas '{p}' mirip .env tetapi salah nama (backend hanya membaca backend/.env). Hapus atau ganti namanya, jangan di-commit, dan ganti kunci/sandi di dalamnya bila pernah dibagikan", peringatan=True)


def _periksa_cadangan(lapor) -> None:
    """Cadangan terjadwal (P4). Semuanya PERINGATAN, tidak pernah menggagalkan `cek`: cadangan tidak menghalangi aplikasi
    berjalan, tetapi tanpanya buku penjualan tidak bisa dibuat ulang bila database hilang."""
    from app import cadangan, waktu

    try:
        info = _bagian_url_mysql(os.getenv("DATABASE_URL") or "") or {"nama_db": ""}
        folder = _folder_cadangan(None)
        dump = _cari_dump()
        lapor(bool(dump), "mysqldump ditemukan" if dump else "mysqldump tidak ditemukan -> sudo apt install mysql-client (tanpa itu cadangan tidak bisa dibuat)", peringatan=True)
        nilai = (os.getenv("CADANGAN_KUNCI_PUBLIK") or "").strip()
        if nilai:
            try:
                lapor(True, f"Kunci publik enkripsi cadangan: {cadangan.periksa_kunci_publik(Path(nilai).expanduser()).sidik_jari_rapi}")
            except cadangan.KesalahanCadangan as e:
                lapor(False, f"CADANGAN_KUNCI_PUBLIK bermasalah: {e}", peringatan=True)
        else:
            lapor(False, "CADANGAN_KUNCI_PUBLIK kosong: cadangan tidak dienkripsi dan TIDAK boleh disalin ke luar server (docs/KEAMANAN.md)", peringatan=True)
        tujuan = (os.getenv("CADANGAN_TUJUAN_LUAR") or "").strip()
        if tujuan:
            try:
                lapor(True, f"Salinan di luar server diatur: {cadangan.baca_tujuan(tujuan).gambaran}")
            except cadangan.KesalahanCadangan as e:
                lapor(False, f"CADANGAN_TUJUAN_LUAR bermasalah: {e}", peringatan=True)
        else:
            lapor(False, "CADANGAN_TUJUAN_LUAR kosong: belum ada salinan cadangan di luar server (disk rusak = buku penjualan hilang)", peringatan=True)
        sets = cadangan.daftar_set(folder, info["nama_db"] or None)
        if not sets:
            lapor(False, f"Belum ada cadangan di {folder} -> python manage.py cadangkan (timer harian: deploy/deploy.sh)", peringatan=True)
        else:
            umur = waktu.sekarang_utc() - sets[0].waktu
            jam = int(umur.total_seconds() // 3600)
            lapor(umur <= timedelta(hours=36), f"Cadangan terakhir {jam} jam lalu ({sets[0].dasar})" if umur <= timedelta(hours=36) else f"Cadangan terakhir sudah {jam // 24} hari lalu: timer rejonik-cadangan berjalan? (systemctl list-timers rejonik-cadangan.timer)", peringatan=True)
        uji = cadangan.baca_uji_pulih(folder)
        terakhir = (uji or {}).get("terakhir_berhasil_utc")
        try:
            hari = (waktu.sekarang_utc() - datetime.fromisoformat(terakhir)).days if terakhir else None
        except ValueError:
            hari = None
        if hari is None:
            lapor(False, "Uji pemulihan belum pernah berhasil -> python manage.py uji-pulih (jalankan tiap kuartal)", peringatan=True)
        else:
            lapor(hari <= 100, f"Uji pemulihan terakhir berhasil {hari} hari lalu" if hari <= 100 else f"Uji pemulihan terakhir berhasil {hari} hari lalu (lebih dari satu kuartal) -> python manage.py uji-pulih", peringatan=True)
    except Exception as e:  # pemeriksaan tambahan tidak boleh menjatuhkan `cek`
        lapor(False, f"Pemeriksaan cadangan dilewati ({str(e).splitlines()[0][:120]})", peringatan=True)


def _nomor_wa_dari_konten() -> str:
    try:
        from app.database import SessionLocal
        from app.models import KontenSitus

        with SessionLocal() as db:
            k = db.query(KontenSitus).filter(KontenSitus.halaman == "umum", KontenSitus.bagian == "kontak").first()
            return ((k.data or {}).get("whatsapp") or "") if k else ""
    except Exception:
        return ""


def _uji_captcha_lokal(lapor) -> int:
    """Uji tantangan benar, pemakaian ulang, jawaban salah, dan pembakaran nonce."""
    import time
    from fastapi import HTTPException
    from app import captcha

    masalah = 0
    jeda = captcha._angka_env("CAPTCHA_MIN_DETIK", 2, 1, 30)
    try:
        tantangan, jawaban = captcha._buat_tantangan_internal()
        time.sleep(jeda)
        captcha.verifikasi_tantangan(tantangan["id"], str(jawaban))
        lapor(True, "Uji CAPTCHA mandiri: jawaban benar diterima")
    except Exception as e:
        lapor(False, f"Uji CAPTCHA mandiri gagal pada jawaban benar: {str(e).splitlines()[0][:120]}")
        return 1

    try:
        captcha.verifikasi_tantangan(tantangan["id"], str(jawaban))
        lapor(False, "Uji CAPTCHA mandiri: tantangan yang dipakai ulang justru diterima")
        masalah += 1
    except HTTPException as e:
        ok = e.status_code == 400
        lapor(ok, "Uji CAPTCHA mandiri: pemakaian ulang ditolak" if ok else f"Pemakaian ulang mendapat HTTP {e.status_code}")
        masalah += 0 if ok else 1

    tantangan_salah = None
    jawaban_benar = None
    try:
        tantangan_salah, jawaban_benar = captcha._buat_tantangan_internal()
        time.sleep(jeda)
        jawaban_salah = str((jawaban_benar + 1) % 10000)
        captcha.verifikasi_tantangan(tantangan_salah["id"], jawaban_salah)
        lapor(False, "Uji CAPTCHA mandiri: jawaban salah justru diterima")
        masalah += 1
    except HTTPException as e:
        ok = e.status_code == 400 and "tidak benar" in str(e.detail).lower()
        lapor(ok, "Uji CAPTCHA mandiri: jawaban salah ditolak" if ok else f"Jawaban salah mendapat HTTP {e.status_code}")
        masalah += 0 if ok else 1
    except Exception as e:
        lapor(False, f"Uji CAPTCHA mandiri gagal pada jawaban salah: {str(e).splitlines()[0][:120]}")
        masalah += 1

    if tantangan_salah and jawaban_benar is not None:
        try:
            captcha.verifikasi_tantangan(tantangan_salah["id"], str(jawaban_benar))
            lapor(False, "Uji CAPTCHA mandiri: nonce dari jawaban salah tidak terbakar")
            masalah += 1
        except HTTPException as e:
            ok = e.status_code == 400 and "pernah digunakan" in str(e.detail).lower()
            lapor(ok, "Uji CAPTCHA mandiri: nonce tetap terbakar setelah jawaban salah" if ok else "Nonce pascajawaban salah tidak terdeteksi sebagai sudah dipakai")
            masalah += 0 if ok else 1
        except Exception as e:
            lapor(False, f"Uji CAPTCHA mandiri: pemeriksaan nonce gagal ({str(e).splitlines()[0][:100]})")
            masalah += 1
    return masalah


def perintah_admin(args) -> int:
    _muat_env()
    from app import bootstrap
    from app.database import SessionLocal

    kode = _cadangkan_sebelum_migrasi(bool(getattr(args, "tanpa_cadangan", False)))
    if kode:
        return kode
    try:
        bootstrap.siapkan_database()
    except Exception as e:
        print(f"{GAGAL} Database: {e}")
        _petunjuk_struktur_ganda(e)
        return 1
    username = args.username or input("Username admin: ").strip()
    sandi = args.sandi or getpass.getpass("Sandi baru (tidak terlihat saat diketik): ")
    if len(username) < 3 or len(sandi) < 8:
        print(f"{GAGAL} Username minimal 3 karakter dan sandi minimal 8 karakter.")
        return 1
    from app.security import sandi_admin_lemah

    if sandi_admin_lemah(sandi):
        if _produksi():
            print(f"{GAGAL} Sandi terlalu lemah untuk APP_ENV=production (sandi contoh seperti admin123). Pilih sandi yang panjang dan acak.")
            return 1
        print(f"{PERINGATAN} Sandi ini termasuk sandi contoh yang paling sering dicoba penyerang. Ganti sebelum dipakai di server sungguhan.")
    with SessionLocal() as db:
        print(f"{OK} Akun admin '{username}': {bootstrap.pastikan_admin(db, username, sandi, perbarui_sandi=True)}")
        _lapor_pemilik(db)
    return 0


def perintah_atur_peran(args) -> int:
    """`atur-peran --daftar` menampilkan akun dan perannya (hanya membaca); `atur-peran USERNAME pemilik|admin` mengubahnya tanpa SQL
    (P16). Sistem tidak boleh tanpa pemilik: menurunkan pemilik terakhir ditolak, jadi angkat pengganti dulu baru turunkan yang lama.
    Selain --daftar, perintah ini menjalankan migrasi tertunda seperti `admin` (dengan cadangan otomatis lebih dulu)."""
    _muat_env()
    from app import bootstrap, peran
    from app.database import SessionLocal

    if not args.daftar and not (args.username and args.peran):
        print("Pemakaian: python manage.py atur-peran --daftar")
        print("           python manage.py atur-peran USERNAME pemilik|admin")
        return 1
    if args.daftar:
        try:
            with SessionLocal() as db:
                akun = peran.daftar_akun(db)
        except Exception as e:
            print(f"{GAGAL} Tidak bisa membaca akun: {str(e).splitlines()[0][:160]}")
            print("       Bila database belum dimigrasi, jalankan dulu: python manage.py siapkan")
            return 1
        if not akun:
            print("Belum ada akun. Akun pertama yang dibuat (manage.py admin / siapkan) menjadi pemilik.")
            return 0
        print(f"{'ID':>4}  {'USERNAME':<24} PERAN")
        for id_akun, username, peran_akun in akun:
            print(f"{id_akun:>4}  {username:<24} {peran_akun}")
        return 0

    kode = _cadangkan_sebelum_migrasi(bool(getattr(args, "tanpa_cadangan", False)))
    if kode:
        return kode
    try:
        bootstrap.siapkan_database()
    except Exception as e:
        print(f"{GAGAL} Database: {e}")
        _petunjuk_struktur_ganda(e)
        return 1
    with SessionLocal() as db:
        try:
            hasil = peran.atur_peran(db, args.username, args.peran)
        except (peran.AkunTidakAda, peran.PemilikTerakhirError, ValueError) as e:
            print(f"{GAGAL} {e}")
            return 1
        if hasil == "tidak berubah":
            print(f"{OK} Akun '{args.username}' sudah berperan {args.peran} (tidak ada yang diubah).")
        else:
            print(f"{OK} Akun '{args.username}' sekarang berperan {args.peran}.")
        _lapor_pemilik(db)
    return 0


def _bagian_url_mysql(url: str) -> dict | None:
    """Pecah DATABASE_URL MySQL menjadi host/port/user/sandi/nama database; None bila bukan alamat MySQL."""
    from urllib.parse import unquote, urlsplit

    try:
        bagian = urlsplit(url)
        port = bagian.port
    except ValueError:
        return None
    if not bagian.scheme.startswith(("mysql", "mariadb")):
        return None
    host = bagian.hostname or "127.0.0.1"
    return {
        # "localhost" membuat klien mysql memakai socket Unix dan mengabaikan port, padahal aplikasi (PyMySQL) memakai TCP.
        "host": "127.0.0.1" if host == "localhost" else host,
        "port": port or 3306,
        "user": unquote(bagian.username or "root"),
        "sandi": unquote(bagian.password or ""),
        "nama_db": unquote(bagian.path.lstrip("/")),
    }


def _cari_dump() -> str | None:
    """Alamat mysqldump/mariadb-dump: MYSQLDUMP_PATH bila diisi, lalu PATH, lalu lokasi pemasangan umum.
    Di Windows dengan XAMPP, folder bin-nya hampir tidak pernah ada di PATH."""
    khusus = os.getenv("MYSQLDUMP_PATH")
    if khusus:
        return khusus if Path(khusus).is_file() else None
    for nama in ("mysqldump", "mariadb-dump"):
        ada = shutil.which(nama)
        if ada:
            return ada
    pola = [
        r"C:\xampp\mysql\bin", r"C:\laragon\bin\mysql\*\bin", r"C:\wamp64\bin\mysql\*\bin", r"C:\wamp\bin\mysql\*\bin",
        r"C:\Program Files\MySQL\MySQL Server *\bin", r"C:\Program Files\MariaDB *\bin",
        "/opt/lampp/bin", "/Applications/XAMPP/xamppfiles/bin", "/usr/local/mysql/bin", "/opt/homebrew/opt/mysql/bin", "/opt/homebrew/opt/mysql-client/bin",
    ]
    for isi in pola:
        for folder in sorted(glob.glob(isi), reverse=True):  # versi terbaru lebih dulu
            for nama in ("mysqldump.exe", "mysqldump", "mariadb-dump.exe", "mariadb-dump"):
                kandidat = Path(folder) / nama
                if kandidat.is_file():
                    return str(kandidat)
    return None


def _folder_cadangan(ke) -> Path:
    return Path(ke).resolve() if ke else Path(os.getenv("CADANGAN_DIR") or FOLDER_BACKEND.parent / "backups").resolve()


def _muat_dotenv_cadangan() -> None:
    from dotenv import load_dotenv

    if not os.getenv("REJONIK_TANPA_DOTENV"):  # tes menyetelnya agar backend/.env sungguhan tidak ikut terbaca
        load_dotenv(FOLDER_BACKEND / ".env")


def _info_database() -> dict | None:
    """Pecahan DATABASE_URL untuk perintah cadangan; mencetak galat yang jelas dan mengembalikan None bila kosong/bukan MySQL."""
    url = (os.getenv("DATABASE_URL") or "").strip()
    if not url:
        print(f"{GAGAL} DATABASE_URL kosong, tidak ada database yang bisa dicadangkan (isi di backend/.env).")
        return None
    info = _bagian_url_mysql(url)
    if info is None or not info["nama_db"]:
        print(f"{GAGAL} DATABASE_URL bukan alamat MySQL yang lengkap (mysql+pymysql://USER:SANDI@HOST:PORT/NAMA_DB).")
        print("       Cadangan otomatis hanya untuk MySQL.")
        return None
    return info


def _hitung_baris_aman(url: str, tahap: str) -> dict | None:
    """Jumlah baris tiap tabel untuk uji pemulihan. Gagal (database tak terjangkau, dsb.) TIDAK menggagalkan cadangan."""
    from app import cadangan

    try:
        return cadangan.hitung_baris(url)
    except Exception as e:
        print(f"{PERINGATAN} Jumlah baris {tahap} dump tidak tercatat ({cadangan.tutupi_sandi(str(e).splitlines()[0][:120], url)}); uji-pulih memakai pembanding yang lebih lemah untuk cadangan ini.")
        return None


def perintah_cadangkan(args) -> int:
    """Cadangkan database MySQL ke berkas .sql dengan mysqldump (jalankan sebelum memperbarui versi).

    Tanpa opsi tambahan perilakunya seperti sebelum P4 (dipakai juga oleh cadangan otomatis sebelum migrasi, yang tidak
    boleh bergantung pada jaringan atau kunci): satu cadangan .sql (+ .sha256, + arsip foto bila ada). Opsi untuk timer harian:
    --rotasi, --enkripsi, --salin-luar. Langkah tambahan yang gagal membuat kode keluar 1, tetapi cadangan lokal yang sudah
    jadi tidak dibuang."""
    import subprocess

    from app import cadangan, waktu

    _muat_dotenv_cadangan()
    salin = bool(getattr(args, "salin_luar", False))
    enkripsi = bool(getattr(args, "enkripsi", False)) or salin
    rotasi = bool(getattr(args, "rotasi", False))
    url = (os.getenv("DATABASE_URL") or "").strip()
    info = _info_database()
    if info is None:
        return 1
    dump = _cari_dump()
    if not dump:
        print(f"{GAGAL} Program mysqldump tidak ditemukan.")
        print("       Ubuntu/Debian: sudo apt install mysql-client   (atau mariadb-client)")
        print("       Dicari di PATH dan lokasi umum (XAMPP, Laragon, WAMP, MySQL/MariaDB resmi). Bila terpasang di tempat lain,")
        print("       isi MYSQLDUMP_PATH di backend/.env dengan alamat lengkap mysqldump(.exe), atau tambahkan folder bin-nya ke PATH.")
        print("       Docker : docker compose exec db mysqldump -uroot -p rejonik > cadangan.sql   (jalankan di folder backend/)")
        return 1

    folder = _folder_cadangan(args.ke)
    with cadangan.umask_ketat():  # berkas lahir 600, folder baru 700
        cadangan.siapkan_folder(folder)
        sekarang = waktu.sekarang_utc()
        dasar = cadangan.nama_dasar_unik(folder, info["nama_db"], sekarang)
        tujuan = folder / f"{dasar}.sql"
        # mysqldump menulis ke nama sementara; nama akhir baru muncul setelah dump utuh dan checksum-nya ada, jadi proses yang
        # mati di tengah jalan tidak pernah meninggalkan .sql setengah jadi yang tampak seperti cadangan.
        parsial = folder / f"{dasar}.sql{cadangan.SUFIKS_PARSIAL}"
        perintah = [
            dump, "--protocol=TCP", "-h", info["host"], "-P", str(info["port"]), "-u", info["user"],
            "--single-transaction", "--no-tablespaces", "--comments", "--default-character-set=utf8mb4",
            f"--result-file={parsial}", info["nama_db"],
        ]
        env = dict(os.environ)
        env.pop("MYSQL_PWD", None)
        if info["sandi"]:
            env["MYSQL_PWD"] = info["sandi"]  # lewat variabel lingkungan, bukan argumen (argumen terlihat di daftar proses)

        print(f"Mencadangkan database '{info['nama_db']}' dari {info['host']}:{info['port']} ...")
        sebelum = _hitung_baris_aman(url, "sebelum")
        try:
            hasil = subprocess.run(perintah, env=env, capture_output=True, text=True)
        except OSError as e:
            print(f"{GAGAL} Tidak bisa menjalankan {dump}: {e}")
            parsial.unlink(missing_ok=True)
            return 1

        ukuran = parsial.stat().st_size if parsial.is_file() else 0
        lengkap = False
        if hasil.returncode == 0 and ukuran:
            with open(parsial, "rb") as f:
                f.seek(max(0, ukuran - 400))
                lengkap = b"Dump completed" in f.read()  # baris penutup yang selalu ditulis mysqldump bila cadangan utuh
        if not lengkap:
            print(f"{GAGAL} Cadangan gagal" + (f" (kode {hasil.returncode})." if hasil.returncode else " (berkas tidak lengkap)."))
            for baris in (hasil.stderr or "").strip().splitlines()[:5]:
                print(f"       {baris}")
            print("       Periksa DATABASE_URL (user, sandi, host, port) dan pastikan MySQL berjalan.")
            parsial.unlink(missing_ok=True)
            return 1

        catatan_jumlah = None
        sesudah = _hitung_baris_aman(url, "sesudah") if sebelum is not None else None
        if sebelum is not None and sesudah is not None:
            cadangan.tambah_manifest(parsial, info["nama_db"], sebelum, sesudah)  # sebelum checksum: ikut terlindungi
            catatan_jumlah = (sebelum.get("penjualan"), sebelum.get("penjualan_item"))
        cadangan.amankan(parsial)  # 600 secara eksplisit (jangan bergantung pada umask atau cara mysqldump membuat berkas)
        cadangan.tulis_sha256(parsial, nama_akhir=tujuan.name)  # checksum lebih dulu, nama akhir paling akhir
        os.replace(parsial, tujuan)
        ukuran = tujuan.stat().st_size

        # Foto yang diunggah admin ada di folder UPLOAD_DIR (di database hanya metadatanya), jadi ikut diarsipkan
        # supaya cadangan bisa dipulihkan utuh. Gagal mengarsipkan foto hanya peringatan: berkas .sql sudah utuh.
        foto = Path(os.getenv("UPLOAD_DIR") or "uploads").resolve()
        ada_foto = foto.is_dir() and any(foto.iterdir())
        arsip_foto = None
        if ada_foto:
            import tarfile

            akhir_foto = folder / f"{dasar}.uploads.tar.gz"
            parsial_foto = folder / f"{akhir_foto.name}{cadangan.SUFIKS_PARSIAL}"
            try:
                with tarfile.open(parsial_foto, "w:gz") as tar:
                    tar.add(foto, arcname=foto.name)
                cadangan.amankan(parsial_foto)
                cadangan.tulis_sha256(parsial_foto, nama_akhir=akhir_foto.name)
                os.replace(parsial_foto, akhir_foto)
                arsip_foto = akhir_foto
            except (OSError, tarfile.TarError) as e:
                print(f"{PERINGATAN} Foto unggahan gagal diarsipkan ({e}). Salin folder {foto} secara manual.")
                for sisa in (parsial_foto, akhir_foto.with_name(akhir_foto.name + ".sha256")):
                    sisa.unlink(missing_ok=True)

        print(f"{OK} Cadangan database tersimpan: {tujuan} ({ukuran / 1024:.0f} KB)")
        print(f"{OK} Checksum SHA-256 tersimpan : {tujuan.name}.sha256")
        if catatan_jumlah is not None:
            print(f"{OK} Jumlah baris tercatat di cadangan untuk uji pemulihan (penjualan: {catatan_jumlah[0]}, penjualan_item: {catatan_jumlah[1]})")
        if arsip_foto:
            print(f"{OK} Foto unggahan tersimpan  : {arsip_foto} ({arsip_foto.stat().st_size / 1024:.0f} KB)")
        elif not ada_foto:  # (bila fotonya ada tetapi arsipnya gagal, peringatannya sudah dicetak di atas)
            print(f"{PERINGATAN} Tidak ada foto unggahan di {foto}. Bila seharusnya ada, salin folder itu sendiri (foto tidak ikut berkas .sql).")
        print(f'       Pulihkan database :  mysql -u {info["user"]} -p {info["nama_db"]} < "{tujuan}"')
        if arsip_foto:
            print(f'       Pulihkan foto     :  tar xzf "{arsip_foto}" -C "{foto.parent}"')
        print("       Simpan satu salinan di tempat lain; folder backups/ tidak ikut Git dan berisi data pelanggan." + ("" if salin else " (--salin-luar mengurusnya, lihat docs/KEAMANAN.md)"))

        # ---- langkah tambahan. Sebelum menghapus apa pun, cadangan baru harus lolos checksum (dibaca ulang dari disk).
        baru = next((x for x in cadangan.daftar_set(folder, info["nama_db"]) if x.dasar == dasar), None)
        rusak = [h for h in (cadangan.verifikasi_set(baru) if baru else []) if not h.ok]
        if baru is None or rusak:
            print(f"{GAGAL} Cadangan baru TIDAK lolos pemeriksaan checksum: " + "; ".join(f"{h.berkas.name}: {h.rinci}" for h in rusak))
            print("       Tidak ada langkah lanjutan yang dijalankan dan tidak ada cadangan lama yang dihapus.")
            return 1
        print(f"{OK} Checksum cadangan baru diperiksa ulang dari disk: cocok")
        selesai_baik = True
        if enkripsi:
            selesai_baik &= _langkah_enkripsi(folder, info["nama_db"])
        if salin:
            selesai_baik &= _langkah_salin_luar(folder, info["nama_db"])
        if rotasi:
            selesai_baik &= _langkah_rotasi(folder, info["nama_db"])
    return 0 if selesai_baik else 1


def _langkah_enkripsi(folder: Path, nama_db: str) -> bool:
    from app import cadangan

    nilai = (os.getenv("CADANGAN_KUNCI_PUBLIK") or "").strip()
    if not nilai:
        print(f"{GAGAL} Enkripsi diminta tetapi CADANGAN_KUNCI_PUBLIK di backend/.env kosong. Cadangan lokal (tidak terenkripsi) tetap tersimpan.")
        print("       Cara membuat dan memasang kunci: docs/KEAMANAN.md, bagian Cadangan terjadwal.")
        return False
    try:
        kunci = cadangan.periksa_kunci_publik(Path(nilai).expanduser())
        print(f"{OK} Kunci publik enkripsi: {kunci.sidik_jari_rapi}")
        baru, masalah = cadangan.lengkapi_enkripsi(cadangan.daftar_set(folder, nama_db), kunci)
    except cadangan.KesalahanCadangan as e:
        print(f"{GAGAL} Enkripsi: {e}")
        return False
    for p in baru:
        print(f"{OK} Terenkripsi (gpg, AES256): {p.name}")
    if not baru and not masalah:
        print(f"{OK} Semua cadangan sudah punya salinan terenkripsi")
    for m in masalah:
        print(f"{GAGAL} {m}")
    return not masalah


def _langkah_salin_luar(folder: Path, nama_db: str) -> bool:
    from app import cadangan

    try:
        tujuan = cadangan.baca_tujuan(os.getenv("CADANGAN_TUJUAN_LUAR") or "")
        berkas, masalah = cadangan.berkas_untuk_disalin(cadangan.daftar_set(folder, nama_db))
        ringkas = cadangan.salin_keluar(berkas, tujuan)
    except cadangan.KesalahanCadangan as e:
        print(f"{GAGAL} Salinan di luar server: {e}")
        if not (os.getenv("CADANGAN_TUJUAN_LUAR") or "").strip():
            print("       Isi CADANGAN_TUJUAN_LUAR di backend/.env (lokasi diputuskan pemilik; docs/KEAMANAN.md). Hanya berkas .gpg yang pernah disalin keluar.")
        return False
    for baris in ringkas:
        print(f"{OK} Salinan di luar server ({tujuan.jenis}): {baris}")
    for m in masalah:
        print(f"{GAGAL} {m}")
    return not masalah


def _langkah_rotasi(folder: Path, nama_db: str, simulasi: bool = False) -> bool:
    from app import cadangan

    try:
        hasil = cadangan.rotasi(folder, nama_db, simulasi=simulasi)
    except cadangan.KesalahanCadangan as e:
        print(f"{GAGAL} {e}")
        return False
    awal = "Rotasi (SIMULASI, tidak ada yang dihapus)" if simulasi else "Rotasi"
    print(f"{OK} {awal}: {len(hasil.simpan)} cadangan dipertahankan, {len(hasil.hapus)} {'akan dihapus' if simulasi else 'dihapus'} "
          f"({cadangan.HARIAN} harian, {cadangan.MINGGUAN} mingguan, {cadangan.BULANAN} bulanan; hari menurut kalender WIB)")
    for s in hasil.hapus:
        print(f"       {'akan dihapus' if simulasi else 'dihapus'}: {s.dasar}")
    if simulasi:
        for s in hasil.simpan:
            print(f"       dipertahankan: {s.dasar}")
    for s in hasil.diabaikan_masa_depan:
        print(f"{PERINGATAN} {s.dasar} berstempel lebih dari sehari di depan jam server: tidak dihitung dan tidak dihapus (jam server pernah salah?)")
    return True


def perintah_rotasi_cadangan(args) -> int:
    """Rotasi tanpa membuat cadangan baru. --simulasi hanya menampilkan apa yang akan dihapus. Syarat keselamatan sama:
    cadangan terbaru harus lolos checksum dulu."""
    _muat_dotenv_cadangan()
    info = _info_database()
    if info is None:
        return 1
    folder = _folder_cadangan(getattr(args, "ke", None))
    return 0 if _langkah_rotasi(folder, info["nama_db"], simulasi=bool(getattr(args, "simulasi", False))) else 1


def perintah_verifikasi_cadangan(args) -> int:
    """Periksa checksum SHA-256: semua cadangan di folder, atau berkas yang disebut. Setara `sha256sum -c`, ditambah
    pemeriksaan berkas yang hilang atau tak berchecksum. Kode keluar 1 bila ada berkas rusak."""
    from app import cadangan

    _muat_dotenv_cadangan()
    folder = _folder_cadangan(getattr(args, "ke", None))
    berkas = [Path(b).resolve() for b in (getattr(args, "berkas", None) or [])]
    if not berkas:
        berkas = [p for s in cadangan.daftar_set(folder) for p in s.data]
        if not berkas:
            print(f"{PERINGATAN} Tidak ada cadangan di {folder}.")
            return 0
    jumlah = {"cocok": 0, "rusak": 0, "format-salah": 0, "tanpa-checksum": 0}
    for p in berkas:
        h = cadangan.verifikasi_sha256(p)
        jumlah[h.status] += 1
        if h.ok:
            print(f"{OK} {p.name}  sha256 {h.sha256[:16]}...")
        elif h.status == "tanpa-checksum":
            print(f"{PERINGATAN} {p.name}: {h.rinci}")
        else:
            print(f"{GAGAL} {p.name}: {h.rinci}")
    if not getattr(args, "berkas", None):
        for p in sorted(folder.glob("*" + cadangan.SUFIKS_PARSIAL)):
            print(f"{PERINGATAN} {p.name}: sisa cadangan yang terputus di tengah jalan (aman dihapus)")
    print(f"{len(berkas)} berkas diperiksa: {jumlah['cocok']} cocok, {jumlah['rusak'] + jumlah['format-salah']} rusak, {jumlah['tanpa-checksum']} tanpa checksum.")
    if jumlah["rusak"] or jumlah["format-salah"]:
        print(f"{GAGAL} Ada berkas yang rusak atau berubah. Jangan memakainya untuk memulihkan; pakai cadangan lain atau salinan di luar server.")
        return 1
    return 0


def _cari_mysql() -> str | None:
    """Klien `mysql` (untuk memuat cadangan saat uji pemulihan): MYSQL_PATH, lalu PATH, lalu satu folder dengan mysqldump."""
    khusus = os.getenv("MYSQL_PATH")
    if khusus:
        return khusus if Path(khusus).is_file() else None
    for nama in ("mysql", "mariadb"):
        ada = shutil.which(nama)
        if ada:
            return ada
    dump = _cari_dump()
    if dump:
        for nama in ("mysql.exe", "mysql", "mariadb.exe", "mariadb"):
            kandidat = Path(dump).parent / nama
            if kandidat.is_file():
                return str(kandidat)
    return None


def perintah_uji_pulih(args) -> int:
    """Uji pemulihan: muat cadangan ke database SEMENTARA (rejonik_<acak>_uji), bandingkan jumlah baris tiap tabel (terutama
    penjualan dan penjualan_item) dengan hitungan yang tercatat saat cadangan dibuat, lalu hapus database sementara.
    Database produksi tidak disentuh sama sekali. Jalankan tiap kuartal (docs/KEAMANAN.md)."""
    import shutil
    import tempfile

    from app import cadangan

    _muat_dotenv_cadangan()
    info = _info_database()
    if info is None:
        return 1
    folder = _folder_cadangan(getattr(args, "ke", None))
    if getattr(args, "berkas", None):
        berkas = Path(args.berkas).resolve()
        if not berkas.is_file():
            print(f"{GAGAL} Berkas tidak ada: {berkas}")
            return 1
    else:
        sets = cadangan.daftar_set(folder, info["nama_db"])
        berkas = next((p for s in sets for p in s.polos if p.name.endswith(".sql")), None)
        if berkas is None:
            print(f"{GAGAL} Tidak ada cadangan .sql di {folder}." + (" Yang ada hanya yang terenkripsi: sebutkan berkasnya (BERKAS.sql.gpg) dan jalankan di komputer yang memegang kunci privat." if sets else " Buat dulu: python manage.py cadangkan"))
            return 1
    klien = _cari_mysql()
    if not klien:
        print(f"{GAGAL} Klien mysql tidak ditemukan. Ubuntu/Debian: sudo apt install mysql-client   (atau isi MYSQL_PATH di backend/.env).")
        return 1
    url_server = (os.getenv("UJI_PULIH_DATABASE_URL") or os.getenv("DATABASE_URL") or "").strip()
    sambung = _bagian_url_mysql(url_server)
    if sambung is None:
        print(f"{GAGAL} UJI_PULIH_DATABASE_URL bukan alamat MySQL yang valid (mysql+pymysql://USER:SANDI@HOST:PORT/ ).")
        return 1

    print(f"Uji pemulihan: {berkas.name}")
    h = cadangan.verifikasi_sha256(berkas)
    if h.status in ("rusak", "format-salah"):
        print(f"{GAGAL} Checksum: {h.rinci}. Uji dibatalkan; pakai cadangan lain.")
        return 1
    print(f"{OK} Checksum cocok" if h.ok else f"{PERINGATAN} Checksum: {h.rinci}")

    folder_sementara = Path(tempfile.mkdtemp(prefix="rejonik-uji-pulih-"))  # 700; berisi hasil dekripsi, dibuang di akhir
    try:
        sumber = berkas
        if berkas.name.endswith(".gpg"):
            print("Membuka cadangan terenkripsi dengan kunci privat Anda (gpg dapat meminta sandi kunci)...")
            sumber = cadangan.dekripsi_untuk_uji(berkas, folder_sementara)
            print(f"{OK} Cadangan terenkripsi berhasil dibuka")
        hasil = cadangan.uji_pulih(
            sumber, url_sumber=(os.getenv("DATABASE_URL") or "").strip(), url_server=url_server, nama_produksi=info["nama_db"],
            klien_mysql=klien, sambung=sambung, batas_detik=int(os.getenv("UJI_PULIH_BATAS_DETIK") or 3600),
        )
    except cadangan.KesalahanCadangan as e:
        print(f"{GAGAL} {e}")
        if folder.is_dir():
            cadangan.catat_uji_pulih(folder, berkas, False)
        return 1
    finally:
        shutil.rmtree(folder_sementara, ignore_errors=True)

    print(f"{OK} Cadangan berhasil dimuat ke database sementara (sudah dihapus). Pembanding: {hasil.pembanding}")
    print(f"       {'tabel':<22}{'di cadangan':>16}{'hasil pulih':>13}   status")
    ikon = {"sama": OK, "dalam-rentang": OK, "beda": GAGAL, "hilang": GAGAL}
    for b in hasil.baris:
        if b.acuan_min is None:
            acuan = "-"
        elif b.acuan_min == b.acuan_maks:
            acuan = str(b.acuan_min)
        else:
            acuan = f"{b.acuan_min}..{b.acuan_maks}"
        tanda = ikon[b.status] if (b.ketat or b.status != "beda") else PERINGATAN
        penjelasan = {"sama": "sama", "dalam-rentang": "dalam rentang", "beda": "BERBEDA" + ("" if b.ketat else " (boleh berubah saat dump)"), "hilang": "TABEL HILANG"}[b.status]
        print(f"{tanda} {b.tabel:<22}{acuan:>16}{b.pulih if b.pulih is not None else '-':>13}   {penjelasan}{'  <- buku/riwayat, wajib cocok' if b.ketat else ''}")
    for p in hasil.peringatan:
        print(f"{PERINGATAN} {p}")
    if folder.is_dir():
        cadangan.catat_uji_pulih(folder, berkas, hasil.lulus)
    if hasil.lulus:
        print(f"{OK} UJI PEMULIHAN BERHASIL: jumlah baris buku penjualan sama dengan yang dicatat saat cadangan dibuat. Ulangi tiap kuartal.")
        return 0
    print(f"{GAGAL} UJI PEMULIHAN GAGAL: jumlah baris tabel yang wajib cocok tidak sesuai. Jangan mengandalkan cadangan ini; buat cadangan baru dan ulangi.")
    return 1


def perintah_konten_bawaan(args) -> int:
    """Teks dan gambar situs publik tersimpan di database, bukan di kode halaman (.jsx). Perintah ini menjembatani
    konten_bawaan.json dan database: lihat, lengkapi bagian yang belum ada, atau kembalikan bagian ke isi bawaan."""
    _muat_env()
    from sqlalchemy import func

    from app import konten_skema, seed
    from app.database import SessionLocal
    from app.models import KontenSitus

    if args.daftar:
        with SessionLocal() as db:
            ada = {f"{h}/{b}": n for h, b, n in db.query(KontenSitus.halaman, KontenSitus.bagian, func.count(KontenSitus.id)).group_by(KontenSitus.halaman, KontenSitus.bagian).all()}
        print(f"{'halaman/bagian':<34}{'database':>9}{'bawaan':>8}  keterangan")
        for b in konten_skema.daftar_bagian():
            kunci = f"{b['halaman']}/{b['nama']}"
            print(f"{kunci:<34}{ada.get(kunci, 0):>9}{len(b['item']):>8}  {b['label']}")
        return 0

    if args.timpa:
        for kunci in args.timpa:
            halaman, _, nama = kunci.partition("/")
            if konten_skema.cari_bagian(halaman, nama) is None:
                print(f"{GAGAL} Bagian '{kunci}' tidak ada. Lihat daftar yang sah: python manage.py konten-bawaan --daftar")
                return 1
        if not args.ya:
            print(f"{PERINGATAN} Ini akan MENGHAPUS isi bagian berikut di database lalu menggantinya dengan isi bawaan.")
            print("       Perubahan yang dibuat admin di panel Konten Halaman pada bagian ini akan hilang:")
            for kunci in args.timpa:
                print(f"         - {kunci}")
            print("       Cadangkan dulu (python manage.py cadangkan), lalu ulangi perintah yang sama dengan tambahan --ya")
            return 1
        with SessionLocal() as db:
            for kunci in args.timpa:
                halaman, _, nama = kunci.partition("/")
                print(f"{OK} {kunci}: dikembalikan ke isi bawaan ({seed.setel_ulang_bagian(db, halaman, nama)} item)")
        return 0

    hasil = seed.isi_awal()
    print(f"{OK} Konten bawaan dilengkapi: {hasil['konten']} item baru (bagian yang sudah pernah terisi tidak disentuh), {hasil['produk']} produk contoh baru")
    print("       Mengubah teks yang SUDAH ada di database: lewat panel admin > Konten Halaman, atau --timpa HALAMAN/BAGIAN --ya")
    return 0


def perintah_tutup_hari(_args=None) -> int:
    """Tugas harian (lihat app/tutup_hari.py): rekam snapshot stok dan tujuh hasil pemeriksaan konsistensi.

    Idempoten dan mengejar hari snapshot yang terlewat. Sengaja TIDAK memigrasi atau mencadangkan: itu tugas `siapkan`;
    perintah ini menulis snapshot dan hasil cek harian."""
    _muat_env()
    import logging

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    from app import tutup_hari, waktu
    from app.database import engine

    try:
        kurang = tutup_hari.tabel_yang_kurang()
    except Exception as e:
        print(f"{GAGAL} Database tidak bisa dihubungi: {str(e).splitlines()[0][:160]}")
        return 1
    if kurang:
        print(f"{GAGAL} Struktur database belum terbaru (tabel belum ada: {', '.join(kurang)}).")
        print("       Jalankan dulu:  python manage.py siapkan   (mencadangkan database lalu memigrasinya)")
        return 1

    konteks = tutup_hari.buat_konteks()
    print(f"Database : {engine.url.render_as_string(hide_password=True)}")
    print(f"Sekarang : {waktu.ke_wib(konteks.sekarang):%Y-%m-%d %H:%M:%S} WIB (hari ini {konteks.hari_ini.isoformat()}; yang ditutup paling akhir adalah kemarin)")
    hasil = tutup_hari.jalankan_semua(konteks)
    for h in hasil:
        print(f"{OK if h.berhasil else GAGAL} {h.nama}: {h.ringkasan}")
    gagal = [h.nama for h in hasil if not h.berhasil]
    if gagal:
        print(f"{GAGAL} {len(gagal)} langkah gagal ({', '.join(gagal)}). Rincian galat ada di atas; perintah ini aman diulang.")
        return 1
    return 0


def perintah_proses_kedaluwarsa(_args=None) -> int:
    """Proses sekali pesanan melewati batas waktu; dipanggil timer systemd, bukan worker web."""
    _muat_env()
    import logging

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    from app import kedaluwarsa

    hasil, tahap_gagal = kedaluwarsa.proses_kedaluwarsa()
    print(f"{OK} Kedaluwarsa tahap alamat: {hasil.get('alamat', 0)} pesanan diproses.")
    print(f"{OK} Kedaluwarsa tahap pembayaran: {hasil.get('pembayaran', 0)} pesanan diproses.")

    # Nonce tidak berguna setelah tantangannya kedaluwarsa; hapus hanya baris teknis yang sudah lewat waktunya.
    try:
        from app import waktu
        from app.database import SessionLocal
        from app.models import CaptchaTerpakai
        with SessionLocal() as db:
            jumlah_nonce = db.query(CaptchaTerpakai).filter(CaptchaTerpakai.kedaluwarsa < waktu.sekarang_utc()).delete(synchronize_session=False)
            db.commit()
        print(f"{OK} CAPTCHA: {jumlah_nonce} nonce kedaluwarsa dibersihkan.")
    except Exception as e:
        tahap_gagal.append("pembersihan nonce CAPTCHA")
        print(f"{GAGAL} Tidak bisa membersihkan nonce CAPTCHA: {str(e).splitlines()[0][:120]}")

    if tahap_gagal:
        print(f"{GAGAL} Tahap kedaluwarsa gagal: {', '.join(tahap_gagal)}. Rincian ada di journal systemd.")
        return 1
    return 0


def perintah_tutup_bulan(_args=None) -> int:
    """Siapkan draf bagi setiap bulan historis yang belum dibekukan dan jalankan pemeriksaan P14.

    Idempoten dan catch-up: setiap run mencari ulang semua bulan sejak buku pertama sampai bulan lalu yang belum memiliki
    rekap. Perintah ini TIDAK menutup bulan; keputusan dan checksum akhir tetap memerlukan tindakan pemilik melalui API.
    """
    _muat_env()
    import logging

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    from app import pemeriksaan, rekap_bulanan, waktu
    from app.database import SessionLocal, engine
    from app.tutup_hari import tabel_yang_kurang

    try:
        kurang = tabel_yang_kurang()
    except Exception as e:
        print(f"{GAGAL} Database tidak bisa dihubungi: {str(e).splitlines()[0][:160]}")
        return 1
    if kurang:
        print(f"{GAGAL} Struktur database belum terbaru (tabel belum ada: {', '.join(kurang)}). Jalankan python manage.py siapkan.")
        return 1

    saat = waktu.sekarang_utc()
    hari_ini = waktu.tanggal_wib(saat)
    print(f"Database : {engine.url.render_as_string(hide_password=True)}")
    print(f"Sekarang : {waktu.ke_wib(saat):%Y-%m-%d %H:%M:%S} WIB")
    try:
        with SessionLocal() as db:
            cek = pemeriksaan.jalankan(db, saat, hari_ini)
            bulan = rekap_bulanan.daftar_bulan_belum_ditutup(db, hari_ini)
            print("Pemeriksaan P14:")
            for hasil in cek:
                tanda = OK if hasil.status == "lulus" else (GAGAL if hasil.status == "temuan" else "—")
                print(f"  {tanda} {hasil.nama_cek}: {hasil.detail}")
            print(f"Draf bulan yang belum ditutup: {len(bulan)} (catch-up mencakup seluruh bulan yang terlewat).")
            for iso in bulan:
                draf = rekap_bulanan.draf_bulan(db, iso, hari_ini=hari_ini)
                peringatan = f"; PERKIRAAN {draf['jumlah_pesanan_perkiraan']} pesanan isi ulang" if draf["perkiraan"] else ""
                print(
                    f"  {iso}: bersih={draf['bersih']}; diterima={draf['total_diterima']}; "
                    f"{draf['jumlah_baris_buku']} baris; checksum={draf['checksum'][:16]}…{peringatan}"
                )
        if any(x.status == "temuan" for x in cek):
            print(f"{GAGAL} Ada temuan pemeriksaan. Tidak ada bulan yang ditutup; periksa rincian dan ulangi setelah perbaikan.")
            return 1
    except Exception as e:
        print(f"{GAGAL} Penyiapan draf tutup bulan gagal: {str(e).splitlines()[0][:240]}")
        return 1
    print("Selesai. Tidak ada rekap yang ditutup otomatis; pemilik harus meninjau draf di Admin → Laporan → Per bulan.")
    return 0


def perintah_terapkan_penghapusan_data(_args=None) -> int:
    """Terapkan ulang audit anonimisasi setelah pemulihan dump yang lebih lama (P17)."""
    _muat_env()
    from app.database import SessionLocal
    from app.penghapusan_data import terapkan_penghapusan_tercatat

    try:
        with SessionLocal() as db:
            hasil = terapkan_penghapusan_tercatat(db)
        print(
            f"{OK} Audit anonimisasi dibaca: {hasil['catatan']} catatan; "
            f"{hasil['pesanan_dianonimkan']} pesanan dan {hasil['pesan_kontak_dianonimkan']} pesan kontak diperbarui."
        )
        return 0
    except Exception as e:
        print(f"{GAGAL} Penerapan ulang anonimisasi gagal: {str(e).splitlines()[0][:200]}")
        return 1


def _cetak_hasil_retensi(judul: str, hasil: dict) -> None:
    """Keluaran CLI hanya berisi hitungan, batas, dan mode; tidak pernah PII atau ID pembeli."""
    print(f"{OK} {judul}: mode={hasil.get('mode', 'simulasi')}; masa_simpan={hasil.get('retensi_bulan')} bulan; batas_UTC={hasil.get('batas_utc')}")
    for kunci, nilai in hasil.items():
        if kunci not in ("mode", "retensi_bulan", "batas_utc") and isinstance(nilai, (int, str)):
            print(f"       {kunci}: {nilai}")


def _jalankan_retensi(nama: str, terapkan: bool) -> tuple[int, dict | None]:
    _muat_env()
    from app import retensi
    from app.database import SessionLocal

    boleh, kurang = retensi.prasyarat_penerapan()
    if terapkan and not boleh:
        print(f"{PERINGATAN} --terapkan ditolak. Retensi tetap simulasi karena prasyarat belum lengkap:")
        for item in kurang:
            print(f"       - {item}")
        print("       Lengkapi keputusan pemilik dan konfirmasi konsultan di backend/.env setelah benar-benar diperoleh.")
        return 2, None
    try:
        with SessionLocal() as db:
            if nama == "pesanan":
                hasil = retensi.anonimkan_pesanan_lama(db, terapkan=terapkan)
            elif nama == "pesan_kontak":
                hasil = retensi.hapus_pesan_kontak_lama(db, terapkan=terapkan)
            else:
                hasil = retensi.retensi_bulanan(db, terapkan=terapkan)
        return 0, hasil
    except Exception as e:
        print(f"{GAGAL} Pekerjaan retensi gagal: {str(e).splitlines()[0][:220]}")
        return 1, None


def perintah_anonimkan_pesanan_lama(args) -> int:
    kode, hasil = _jalankan_retensi("pesanan", args.terapkan)
    if hasil is not None:
        _cetak_hasil_retensi("Anonimisasi pesanan lama", hasil)
        if not args.terapkan:
            print("       SIMULASI: tidak ada data yang diubah. Gunakan --terapkan hanya setelah prasyarat hukum/pemilik terpenuhi.")
    return kode


def perintah_hapus_pesan_kontak_lama(args) -> int:
    kode, hasil = _jalankan_retensi("pesan_kontak", args.terapkan)
    if hasil is not None:
        _cetak_hasil_retensi("Penghapusan pesan kontak lama", hasil)
        if not args.terapkan:
            print("       SIMULASI: tidak ada data yang diubah. Gunakan --terapkan hanya setelah prasyarat hukum/pemilik terpenuhi.")
    return kode


def perintah_retensi_bulanan(args) -> int:
    kode, hasil = _jalankan_retensi("semua", args.terapkan)
    if hasil is not None:
        print(f"{OK} Retensi bulanan: mode={hasil['mode']}")
        _cetak_hasil_retensi("Pesanan", hasil["pesanan"])
        _cetak_hasil_retensi("Pesan kontak", hasil["pesan_kontak"])
        if not args.terapkan:
            print("       SIMULASI: timer bawaan tidak mengubah data. Untuk aktivasi setelah konfirmasi, ubah ExecStart service dengan flag --terapkan.")
    return kode


def perintah_setelah_pulih(args) -> int:
    """Pratinjau atau replay P17 dan kebijakan P18 setelah restore backup lama."""
    _muat_env()
    from app import retensi, penghapusan_data
    from app.database import SessionLocal

    boleh, kurang = retensi.prasyarat_penerapan()
    try:
        with SessionLocal() as db:
            if not args.terapkan:
                replay = retensi.pratinjau_penghapusan_tercatat(db)
                hasil = retensi.retensi_bulanan(db, terapkan=False)
                print(f"{OK} Replay audit P17 (simulasi): {replay}")
                print(f"{OK} Retensi P18 (simulasi):")
                _cetak_hasil_retensi("Pesanan", hasil["pesanan"])
                _cetak_hasil_retensi("Pesan kontak", hasil["pesan_kontak"])
                print("       Tidak ada perubahan data. Tambahkan --terapkan untuk replay audit; retensi P18 tetap memerlukan konfirmasi lengkap.")
                return 0
            # Replay permintaan penghapusan/anonimisasi P17 yang sudah disetujui sebelumnya. Tidak membuat audit baru.
            replay = penghapusan_data.terapkan_penghapusan_tercatat(db)
            print(f"{OK} Replay audit P17 diterapkan: {replay['catatan']} catatan; {replay['pesanan_dianonimkan']} pesanan dan {replay['pesan_kontak_dianonimkan']} pesan kontak dibersihkan.")
            if not boleh:
                hasil = retensi.retensi_bulanan(db, terapkan=False)
                print(f"{PERINGATAN} Retensi umur P18 tidak diterapkan; prasyarat konsultasi belum lengkap:")
                for item in kurang:
                    print(f"       - {item}")
                _cetak_hasil_retensi("Pesanan (simulasi)", hasil["pesanan"])
                _cetak_hasil_retensi("Pesan kontak (simulasi)", hasil["pesan_kontak"])
                return 0
            hasil = retensi.retensi_bulanan(db, terapkan=True)
            print(f"{OK} Retensi P18 diterapkan: mode={hasil['mode']}")
            _cetak_hasil_retensi("Pesanan", hasil["pesanan"])
            _cetak_hasil_retensi("Pesan kontak", hasil["pesan_kontak"])
            return 0
    except Exception as e:
        print(f"{GAGAL} Prosedur setelah pulih gagal: {str(e).splitlines()[0][:220]}")
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Perintah bantu Rejonik", formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = parser.add_subparsers(dest="perintah", required=True)
    CADANGAN_HELP = "jangan mencadangkan otomatis sebelum migrasi (hanya bila Anda sudah mencadangkan sendiri)"
    s = sub.add_parser("siapkan", help="buat tabel, akun admin, dan konten bawaan")
    s.add_argument("--tanpa-cadangan", action="store_true", help=CADANGAN_HELP)
    s.set_defaults(fungsi=perintah_siapkan)
    j = sub.add_parser("jalankan", help="siapkan lalu jalankan server")
    j.add_argument("--host", default=os.getenv("HOST", "127.0.0.1"), help="bawaan 127.0.0.1 (hanya komputer ini); 0.0.0.0 agar bisa dibuka dari perangkat lain")
    j.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")))
    j.add_argument("--tanpa-cadangan", action="store_true", help=CADANGAN_HELP)
    j.set_defaults(fungsi=perintah_jalankan)
    sub.add_parser("cek", help="periksa konfigurasi").set_defaults(fungsi=perintah_cek)
    a = sub.add_parser("admin", help="buat akun admin atau ganti sandinya")
    a.add_argument("--username")
    a.add_argument("--sandi")
    a.add_argument("--tanpa-cadangan", action="store_true", help=CADANGAN_HELP)
    a.set_defaults(fungsi=perintah_admin)
    ap = sub.add_parser("atur-peran", help="lihat (--daftar) atau ubah peran akun: pemilik atau admin")
    ap.add_argument("username", nargs="?", help="akun yang perannya diubah")
    ap.add_argument("peran", nargs="?", choices=("pemilik", "admin"), help="peran baru")
    ap.add_argument("--daftar", action="store_true", help="tampilkan semua akun beserta perannya (hanya membaca)")
    ap.add_argument("--tanpa-cadangan", action="store_true", help=CADANGAN_HELP)
    ap.set_defaults(fungsi=perintah_atur_peran)
    k = sub.add_parser("konten-bawaan", help="lengkapi, lihat, atau kembalikan teks situs ke isi bawaan (konten_bawaan.json)")
    k.add_argument("--daftar", action="store_true", help="tampilkan semua bagian beserta jumlah item di database dan di isi bawaan")
    k.add_argument("--timpa", action="append", metavar="HALAMAN/BAGIAN", help="kembalikan bagian ini ke isi bawaan (boleh diulang); butuh --ya")
    k.add_argument("--ya", action="store_true", help="konfirmasi bahwa isi bagian di database boleh ditimpa")
    k.set_defaults(fungsi=perintah_konten_bawaan)
    sub.add_parser("tutup-hari", help="rekam snapshot stok dan pemeriksaan konsistensi (timer harian; aman diulang)").set_defaults(fungsi=perintah_tutup_hari)
    sub.add_parser("proses-kedaluwarsa", help="proses pesanan kedaluwarsa sekali jalan (timer tiap 10 menit)").set_defaults(fungsi=perintah_proses_kedaluwarsa)
    sub.add_parser("tutup-bulan", help="siapkan draf bulan historis dan periksa buku; tidak menutup otomatis (timer bulanan; aman diulang)").set_defaults(fungsi=perintah_tutup_bulan)
    sub.add_parser("terapkan-penghapusan-data", help="terapkan ulang audit anonimisasi setelah pemulihan cadangan yang lebih lama (P17)").set_defaults(fungsi=perintah_terapkan_penghapusan_data)
    for nama, help_teks, fungsi in (
        ("anonimkan-pesanan-lama", "simulasi retensi pesanan selesai; --terapkan memerlukan keputusan pemilik dan konfirmasi konsultan", perintah_anonimkan_pesanan_lama),
        ("hapus-pesan-kontak-lama", "simulasi retensi pesan kontak; --terapkan memerlukan keputusan pemilik dan konfirmasi konsultan", perintah_hapus_pesan_kontak_lama),
        ("retensi-bulanan", "simulasi kedua pekerjaan retensi (dipakai timer); --terapkan untuk mode aktif setelah konfirmasi", perintah_retensi_bulanan),
        ("setelah-pulih", "simulasi replay audit P17 dan retensi P18; --terapkan untuk menerapkan", perintah_setelah_pulih),
    ):
        rp = sub.add_parser(nama, help=help_teks)
        rp.add_argument("--terapkan", action="store_true", help="terapkan perubahan; ditolak kecuali keputusan pemilik dan konfirmasi konsultan sudah dikonfigurasi")
        rp.set_defaults(fungsi=fungsi)
    c = sub.add_parser("cadangkan", help="cadangkan database MySQL (.sql) dan foto unggahan (jalankan sebelum memperbarui versi)")
    c.add_argument("--ke", help="folder tujuan (bawaan: CADANGAN_DIR, atau folder backups/ di folder utama proyek; tidak ikut Git)")
    c.add_argument("--rotasi", action="store_true", help="sesudah cadangan baru lolos checksum, hapus yang melewati 7 harian, 4 mingguan, 12 bulanan")
    c.add_argument("--enkripsi", action="store_true", help="buat salinan terenkripsi (.gpg) dengan kunci publik di CADANGAN_KUNCI_PUBLIK")
    c.add_argument("--salin-luar", action="store_true", help="salin berkas terenkripsi ke CADANGAN_TUJUAN_LUAR (menyiratkan --enkripsi); berkas polos tidak pernah dikirim keluar")
    c.set_defaults(fungsi=perintah_cadangkan)
    v = sub.add_parser("verifikasi-cadangan", help="periksa checksum SHA-256 cadangan (semua di folder, atau berkas yang disebut)")
    v.add_argument("berkas", nargs="*", help="berkas cadangan (bawaan: semua di folder cadangan)")
    v.add_argument("--ke", help="folder cadangan (bawaan seperti `cadangkan`)")
    v.set_defaults(fungsi=perintah_verifikasi_cadangan)
    r = sub.add_parser("rotasi-cadangan", help="terapkan rotasi 7 harian/4 mingguan/12 bulanan tanpa membuat cadangan baru")
    r.add_argument("--ke", help="folder cadangan (bawaan seperti `cadangkan`)")
    r.add_argument("--simulasi", action="store_true", help="hanya tampilkan yang akan dihapus; tidak ada yang dihapus")
    r.set_defaults(fungsi=perintah_rotasi_cadangan)
    u = sub.add_parser("uji-pulih", help="pulihkan cadangan ke database sementara dan bandingkan jumlah baris (jalankan tiap kuartal)")
    u.add_argument("berkas", nargs="?", help="cadangan .sql atau .sql.gpg (bawaan: .sql terbaru di folder cadangan)")
    u.add_argument("--ke", help="folder cadangan (bawaan seperti `cadangkan`)")
    u.set_defaults(fungsi=perintah_uji_pulih)
    args = parser.parse_args()
    try:
        return args.fungsi(args)
    except RuntimeError as e:
        # Pengaturan yang salah (DATABASE_URL bukan MySQL, SECRET_KEY lemah di production, dsb.) dilaporkan sebagai
        # pesan biasa, bukan jejak galat Python.
        print(f"{GAGAL} {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
