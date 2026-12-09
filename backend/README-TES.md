# Menjalankan tes (semuanya memakai MySQL)

Seluruh sistem Rejonik hanya memakai **MySQL 8.0**, termasuk tes otomatis: tidak ada SQLite di mana pun. Dengan begitu
tes memeriksa hal yang sama dengan production: kunci baris (`SELECT ... FOR UPDATE`), tipe kolom `DOUBLE`, migrasi Alembic
dari database kosong, `mysqldump`, dan deadlock yang hanya muncul di MySQL.

## 1. Siapkan database khusus tes (sekali)

**Isi database uji DIHAPUS setiap sesi tes.** Karena itu tes menolak berjalan bila nama databasenya tidak berakhiran
`_uji` atau `_test`, supaya database sungguhan (`rejonik`) tidak pernah tersentuh.

Di klien `mysql` sebagai root (atau, bila MySQL ada di Docker proyek: `cd backend && docker compose exec db mysql -uroot -p`):

```sql
CREATE DATABASE rejonik_uji CHARACTER SET utf8mb4;
CREATE DATABASE rejonik_e2e CHARACTER SET utf8mb4;          -- hanya untuk tes Playwright
CREATE USER 'rejonik_uji'@'%' IDENTIFIED BY 'GANTI_SANDI';
GRANT ALL PRIVILEGES ON `rejonik\_%`.* TO 'rejonik_uji'@'%';
```

Hak atas semua database berawalan `rejonik_` dibutuhkan karena tes migrasi membuat database sementara
(`rejonik_<acak>_uji`) lalu menghapusnya lagi. Pengguna ini tidak punya hak atas database `rejonik` sungguhan.

## 2. Tes backend (pytest)

```bash
cd backend
pip install -r requirements-dev.txt
export TEST_DATABASE_URL='mysql+pymysql://rejonik_uji:GANTI_SANDI@127.0.0.1:3306/rejonik_uji'   # Windows PowerShell: $env:TEST_DATABASE_URL='...'
python -m pytest
```

Yang terjadi: skema dibangun **sekali per sesi lewat `alembic upgrade head`** (jadi migrasi dari nol ikut teruji),
lalu setiap tes mulai dari tabel kosong (`TRUNCATE`). `backend/.env` sungguhan tidak dibaca.

Isi suite:

| Berkas | Yang diuji |
|---|---|
| `test_gabungan.py`, `test_konten_dan_situs.py` | API, stok, pesanan, produksi, konten situs, admin |
| `test_perbaikan.py` | presisi `DOUBLE`, rendemen, `SECRET_KEY`, urutan baris, penolakan pesanan **serentak** (deadlock) |
| `test_migrasi_mysql.py` | instalasi bersih, `alembic check`, peningkatan dari data lama, turun-naik, `manage.py siapkan/cek` |
| `test_database_mysql.py` | alamat selain `mysql+pymysql://` ditolak, `jalankan.py`, `manage.py cadangkan` (juga dengan `mysqldump` asli) |
| `test_snapshot_stok.py` | foto stok harian (`manage.py tutup-hari`): idempoten, catch-up/susulan, dua proses serentak, migrasi `ee9cbb01878e`, unit timer systemd |
| `test_cadangan_terjadwal.py` | cadangan terjadwal (P4): rotasi 7/4/12 dengan waktu beku, checksum, enkripsi gpg dan salinan luar, izin 600/700, `uji-pulih` (mysql tiruan dan asli), unit timer, `deploy.sh`, dokumen |

Tes `mysqldump` asli dilewati otomatis bila klien MySQL (`mysqldump` dan `mysql`) belum terpasang.
Tes enkripsi memakai `gpg` sungguhan (kunci sekali pakai di folder sementara; dilewati bila `gpg` belum terpasang: `sudo apt install gnupg`). Tes `uji-pulih` asli membutuhkan akun uji yang boleh membuat database `rejonik_<acak>_uji` (hak `rejonik\_%` di atas sudah cukup).

## 3. Tes ujung-ke-ujung (Playwright)

```bash
cd Frontend && npm run build
cd ../Testing/Tes-Frontend && npm ci && npx playwright install
export PW_DATABASE_URL='mysql+pymysql://rejonik_uji:GANTI_SANDI@127.0.0.1:3306/rejonik_e2e'
npx playwright test
```

Nama database di `PW_DATABASE_URL` juga wajib berakhiran `_e2e`, `_uji`, atau `_test`. Tanpa variabel itu (dan tanpa server
yang sudah berjalan di port 8000), Playwright berhenti dengan penjelasan, bukan memakai database lain.

## Bila tes gagal karena koneksi

| Pesan | Penyebab | Perbaikan |
|---|---|---|
| `TEST_DATABASE_URL belum diisi` | variabel belum diatur | langkah 2 |
| `tidak berakhiran _uji atau _test` | nama database uji terlalu "sungguhan" | ganti nama database |
| `Access denied` / `Unknown database` | pengguna atau database belum dibuat | langkah 1 |
| `tidak boleh membuatnya` | pengguna uji belum diberi hak atas `rejonik\_%` | baris `GRANT` di langkah 1 |
