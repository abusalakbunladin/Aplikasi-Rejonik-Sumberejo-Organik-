#!/usr/bin/env python
import argparse
import getpass
import os
import sys
from pathlib import Path

FOLDER_BACKEND = Path(__file__).resolve().parent
sys.path.insert(0, str(FOLDER_BACKEND))
os.chdir(FOLDER_BACKEND)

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
    teks = str(e).lower()
    if "already exists" in teks or "duplicate" in teks:
        print("       Struktur database sudah sebagian berubah. Penyebab umum: cadangan (.sql) dimuat langsung ke database")
        print("       yang sudah dimigrasi. Pulihkan dengan benar: DROP DATABASE, CREATE DATABASE (kosong), muat .sql, lalu")
        print("       jalankan lagi (CHANGELOG.md bagian 0.8). Jangan menghapus tabel satu per satu.")


def perintah_siapkan(_args=None) -> int:
    _muat_env()
    from app import bootstrap, seed
    from app.database import SessionLocal, engine
    from app.frontend import folder_dist

    print(f"Database : {engine.url.render_as_string(hide_password=True)}")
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
        if kredensial:
            hasil = bootstrap.pastikan_admin(db, *kredensial)
            print(f"{OK} Akun admin '{kredensial[0]}': {hasil}")
        else:
            print(f"{PERINGATAN} ADMIN_USERNAME / ADMIN_PASSWORD kosong di .env, akun admin tidak dibuat. Buat dengan: python manage.py admin")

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
    kode = perintah_siapkan()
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
        peringatan=True,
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

    aktif = (os.getenv("CAPTCHA_AKTIF") or "false").lower() == "true"
    if not aktif:
        print(f"{PERINGATAN} CAPTCHA_AKTIF=false: pemesanan dan formulir kontak tidak memakai CAPTCHA")
    else:
        situs, rahasia = (os.getenv("TURNSTILE_SITE_KEY") or "").strip(), (os.getenv("TURNSTILE_SECRET_KEY") or "").strip()
        lapor(bool(situs), "TURNSTILE_SITE_KEY terisi" if situs else "TURNSTILE_SITE_KEY kosong")
        lapor(bool(rahasia), "TURNSTILE_SECRET_KEY terisi" if rahasia else "TURNSTILE_SECRET_KEY kosong")
        if situs and rahasia:
            masalah += _uji_kunci_turnstile(rahasia, lapor)
    print()
    print("Semua beres." if not masalah else f"Ada {masalah} hal yang perlu diperbaiki (lihat [GAGAL] di atas).")
    return 1 if masalah else 0


def _nomor_wa_dari_konten() -> str:
    try:
        from app.database import SessionLocal
        from app.models import KontenSitus

        with SessionLocal() as db:
            k = db.query(KontenSitus).filter(KontenSitus.halaman == "umum", KontenSitus.bagian == "kontak").first()
            return ((k.data or {}).get("whatsapp") or "") if k else ""
    except Exception:
        return ""


def _uji_kunci_turnstile(rahasia: str, lapor) -> int:
    from app.captcha import _tanya_cloudflare

    try:
        hasil = _tanya_cloudflare("cek-kunci-dari-manage-py", None)
    except Exception as e:
        lapor(False, f"Tidak bisa menghubungi Cloudflare ({str(e)[:100]}). Periksa internet, lalu ulangi perintah ini.", peringatan=True)
        return 0
    kode = hasil.get("error-codes") or []
    if "invalid-input-secret" in kode or "missing-input-secret" in kode:
        lapor(False, "Cloudflare menolak TURNSTILE_SECRET_KEY (kunci rahasia salah/tertukar dengan kunci situs). Salin ulang dari dashboard Cloudflare > Turnstile.")
        return 1
    if hasil.get("success") or "invalid-input-response" in kode:
        lapor(True, "Kunci rahasia Turnstile diterima Cloudflare")
        return 0
    lapor(False, f"Jawaban Cloudflare tidak terduga: {kode or hasil}", peringatan=True)
    return 0


def perintah_admin(args) -> int:
    _muat_env()
    from app import bootstrap
    from app.database import SessionLocal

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
    with SessionLocal() as db:
        print(f"{OK} Akun admin '{username}': {bootstrap.pastikan_admin(db, username, sandi, perbarui_sandi=True)}")
    return 0


def _bagian_url_mysql(url: str) -> dict | None:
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
        "host": "127.0.0.1" if host == "localhost" else host,
        "port": port or 3306,
        "user": unquote(bagian.username or "root"),
        "sandi": unquote(bagian.password or ""),
        "nama_db": unquote(bagian.path.lstrip("/")),
    }


def perintah_cadangkan(args) -> int:
    import shutil
    import subprocess
    from datetime import datetime

    from dotenv import load_dotenv

    if not os.getenv("REJONIK_TANPA_DOTENV"):
        load_dotenv(FOLDER_BACKEND / ".env")
    url = (os.getenv("DATABASE_URL") or "").strip()
    if not url:
        print(f"{GAGAL} DATABASE_URL kosong, tidak ada database yang bisa dicadangkan (isi di backend/.env).")
        return 1
    info = _bagian_url_mysql(url)
    if info is None or not info["nama_db"]:
        print(f"{GAGAL} DATABASE_URL bukan alamat MySQL yang lengkap (mysql+pymysql://USER:SANDI@HOST:PORT/NAMA_DB).")
        print("       Cadangan otomatis hanya untuk MySQL.")
        return 1
    dump = shutil.which("mysqldump") or shutil.which("mariadb-dump")
    if not dump:
        print(f"{GAGAL} Program mysqldump tidak ditemukan.")
        print("       Ubuntu/Debian: sudo apt install mysql-client   (atau mariadb-client)")
        print("       Windows: tambahkan folder bin MySQL/XAMPP ke PATH.")
        print("       Docker : docker compose exec db mysqldump -uroot -p rejonik > cadangan.sql   (jalankan di folder backend/)")
        return 1

    folder = Path(args.ke).resolve() if args.ke else FOLDER_BACKEND.parent / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    tujuan = folder / f"{info['nama_db']}-{datetime.now():%Y%m%d-%H%M%S}.sql"
    perintah = [
        dump, "--protocol=TCP", "-h", info["host"], "-P", str(info["port"]), "-u", info["user"],
        "--single-transaction", "--no-tablespaces", "--comments", "--default-character-set=utf8mb4",
        f"--result-file={tujuan}", info["nama_db"],
    ]
    env = dict(os.environ)
    env.pop("MYSQL_PWD", None)
    if info["sandi"]:
        env["MYSQL_PWD"] = info["sandi"]

    print(f"Mencadangkan database '{info['nama_db']}' dari {info['host']}:{info['port']} ...")
    try:
        hasil = subprocess.run(perintah, env=env, capture_output=True, text=True)
    except OSError as e:
        print(f"{GAGAL} Tidak bisa menjalankan {dump}: {e}")
        return 1

    ukuran = tujuan.stat().st_size if tujuan.is_file() else 0
    lengkap = False
    if hasil.returncode == 0 and ukuran:
        with open(tujuan, "rb") as f:
            f.seek(max(0, ukuran - 400))
            lengkap = b"Dump completed" in f.read()
    if not lengkap:
        print(f"{GAGAL} Cadangan gagal" + (f" (kode {hasil.returncode})." if hasil.returncode else " (berkas tidak lengkap)."))
        for baris in (hasil.stderr or "").strip().splitlines()[:5]:
            print(f"       {baris}")
        print("       Periksa DATABASE_URL (user, sandi, host, port) dan pastikan MySQL berjalan.")
        tujuan.unlink(missing_ok=True)
        return 1

    foto = Path(os.getenv("UPLOAD_DIR") or "uploads").resolve()
    ada_foto = foto.is_dir() and any(foto.iterdir())
    arsip_foto = None
    if ada_foto:
        import tarfile

        arsip_foto = tujuan.with_suffix(".uploads.tar.gz")
        try:
            with tarfile.open(arsip_foto, "w:gz") as tar:
                tar.add(foto, arcname=foto.name)
        except (OSError, tarfile.TarError) as e:
            print(f"{PERINGATAN} Foto unggahan gagal diarsipkan ({e}). Salin folder {foto} secara manual.")
            arsip_foto.unlink(missing_ok=True)
            arsip_foto = None

    print(f"{OK} Cadangan database tersimpan: {tujuan} ({ukuran / 1024:.0f} KB)")
    if arsip_foto:
        print(f"{OK} Foto unggahan tersimpan  : {arsip_foto} ({arsip_foto.stat().st_size / 1024:.0f} KB)")
    elif not ada_foto:
        print(f"{PERINGATAN} Tidak ada foto unggahan di {foto}. Bila seharusnya ada, salin folder itu sendiri (foto tidak ikut berkas .sql).")
    print(f'       Pulihkan database :  mysql -u {info["user"]} -p {info["nama_db"]} < "{tujuan}"')
    if arsip_foto:
        print(f'       Pulihkan foto     :  tar xzf "{arsip_foto}" -C "{foto.parent}"')
    print("       Simpan satu salinan di tempat lain; folder backups/ tidak ikut Git dan berisi data pelanggan.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Perintah bantu Rejonik", formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = parser.add_subparsers(dest="perintah", required=True)
    sub.add_parser("siapkan", help="buat tabel, akun admin, dan konten bawaan").set_defaults(fungsi=perintah_siapkan)
    j = sub.add_parser("jalankan", help="siapkan lalu jalankan server")
    j.add_argument("--host", default=os.getenv("HOST", "127.0.0.1"), help="bawaan 127.0.0.1 (hanya komputer ini); 0.0.0.0 agar bisa dibuka dari perangkat lain")
    j.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")))
    j.set_defaults(fungsi=perintah_jalankan)
    sub.add_parser("cek", help="periksa konfigurasi").set_defaults(fungsi=perintah_cek)
    a = sub.add_parser("admin", help="buat akun admin atau ganti sandinya")
    a.add_argument("--username")
    a.add_argument("--sandi")
    a.set_defaults(fungsi=perintah_admin)
    c = sub.add_parser("cadangkan", help="cadangkan database MySQL (.sql) dan foto unggahan (jalankan sebelum memperbarui versi)")
    c.add_argument("--ke", help="folder tujuan (bawaan: folder backups/ di folder utama proyek; tidak ikut Git)")
    c.set_defaults(fungsi=perintah_cadangkan)
    args = parser.parse_args()
    try:
        return args.fungsi(args)
    except RuntimeError as e:
        print(f"{GAGAL} {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
