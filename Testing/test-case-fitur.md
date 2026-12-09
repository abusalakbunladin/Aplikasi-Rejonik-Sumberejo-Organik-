# Test Case - Fitur & Aturan Baru
**Proyek:** Aplikasi Rejonik Sumberejo Organik
**Area:** Rate Limiting, CAPTCHA, Order Kedaluwarsa, wa_link
**Tester:** -
**Terakhir diupdate:** 1 Oktober 2026

---

## A. Rate Limiting - Endpoint POST /login (maks 10 percobaan/menit per IP)

| No | Test Case | Langkah Pengujian | Data Uji | Expected Result | Actual Result | Status | Keterangan |
|----|-----------|--------------------|----------|------------------|----------------|--------|------------|
| 1 | Percobaan login ke-1 s.d. ke-10 dalam 1 menit (password salah) | Kirim 10x POST /login dengan password salah berturut-turut dalam < 1 menit | `{"username": "admin", "password": "salah"}` | Semua 10 percobaan diproses normal (401, bukan diblokir) | 401 Unauthorized untuk ke-10nya | **Pass** | - |
| 2 | Percobaan login ke-11 dalam window 1 menit yang sama | Kirim 1x POST /login lagi (percobaan ke-11, password salah) | `{"username": "admin", "password": "salah"}` | Ditolak (429 Too Many Requests), ada header Retry-After, pesan menyebut "Terlalu banyak" | 429 Too Many Requests, header Retry-After ada, pesan sesuai | **Pass** | - |
| 3 | Login dengan password BENAR saat masih kena limit | Kirim 1x POST /login dengan username & password yang benar, saat limit masih aktif | `{"username": "admin", "password": "<benar>"}` | Tetap ditolak (429), walau kredensialnya benar — ini pelindung brute-force | 429 Too Many Requests | **Pass** | Membuktikan proteksi bekerja di level request, bukan di level validasi kredensial |

## B. Rate Limiting - Endpoint POST /order (maks 10 request/menit per IP)

| No | Test Case | Langkah Pengujian | Data Uji | Expected Result | Actual Result | Status | Keterangan |
|----|-----------|--------------------|----------|------------------|----------------|--------|------------|
| 4 | Order ke-1 s.d. ke-10 dalam 1 menit | Kirim 10x POST /order berturut-turut dalam < 1 menit, stok mencukupi | items valid | Semua 10 diterima (200) | 200 OK untuk ke-10nya | **Pass** | - |
| 5 | Order ke-11 dalam window 1 menit yang sama | Kirim 1x POST /order lagi | items valid | Ditolak (429), ada header Retry-After | 429 Too Many Requests | **Pass** | - |
| 6 | Order ke-12 (masih dalam periode blokir) | Kirim 1x POST /order lagi | items valid | Masih ditolak (429) | 429 Too Many Requests | **Pass** | - |
| 7 | Stok TIDAK berkurang untuk order yang diblokir rate limit | Cek stok varian setelah percobaan #11 dan #12 yang diblokir | - | Stok tetap sama seperti setelah 10 order sukses saja (tidak ikut berkurang untuk yang diblokir) | Stok sesuai 10 order yang berhasil (contoh: stok awal 50, tersisa 40 setelah 10 order qty 1) | **Pass** | - |

**Catatan konfigurasi:** limiter login dan limiter order **terpisah** (jatahnya sendiri-sendiri), jadi menghabiskan limit salah satunya tidak memengaruhi yang lain. Limit ini diatur lewat `.env`: `RATE_LIMIT_AKTIF` (default true), `RATE_LIMIT_LOGIN_MAKS` dan `RATE_LIMIT_ORDER_MAKS` (default 10, per 60 detik). **Catatan penting untuk testing:** hitungan limit berlaku akumulatif untuk SEMUA percobaan ke endpoint yang sama dalam 1 menit terakhir, termasuk percobaan dari sesi/folder test case lain — kalau regression test rutin ingin dijalankan cepat tanpa terganggu limit ini, set `RATE_LIMIT_AKTIF=false` khusus di `.env` environment testing.

## C. wa_link Nullable Saat ADMIN_WA_NUMBER Tidak Terisi

| No | Test Case | Langkah Pengujian | Data Uji | Expected Result | Actual Result | Status | Keterangan |
|----|-----------|--------------------|----------|------------------|----------------|--------|------------|
| 8 | Buat order saat ADMIN_WA_NUMBER kosong di .env | 1. Pastikan ADMIN_WA_NUMBER kosong di .env<br>2. POST /order dengan data valid | - | Order tetap berhasil dibuat (200), field wa_link bernilai `null` (bukan link rusak seperti `https://wa.me/?text=...`) | 200 OK, `"wa_link": null` | **Pass** | Dulu bug (link rusak tanpa nomor tujuan), sudah di fix |
| 9 | Buat order saat ADMIN_WA_NUMBER terisi nomor valid | 1. Isi ADMIN_WA_NUMBER dengan nomor valid di .env, restart server<br>2. POST /order dengan data valid | - | wa_link terbentuk normal berformat `https://wa.me/<nomor>?text=...`, pesan memuat Order ID dan nama pembeli | (perlu diuji ulang setelah ADMIN_WA_NUMBER diisi) | - | - |

## D. Order Otomatis Kedaluwarsa (butuh waktu/konfigurasi .env khusus)

| No | Test Case | Langkah Pengujian | Data Uji | Expected Result | Actual Result | Status | Keterangan |
|----|-----------|--------------------|----------|------------------|----------------|--------|------------|
| 10 | Struktur status_konfirmasi valid mencakup nilai "kedaluwarsa" | GET /order, cek field status_konfirmasi tiap order | - | Semua order punya status_konfirmasi salah satu dari: menunggu, dikonfirmasi, ditolak, kedaluwarsa | 200 OK, struktur valid | **Pass** | - |
| 11 | Order "menunggu" otomatis jadi "kedaluwarsa" setelah ORDER_KEDALUWARSA_JAM | 1. Set ORDER_KEDALUWARSA_JAM ke nilai kecil (misal 0.02 jam ~ 1 menit) di .env environment testing, restart server<br>2. Buat 1 order baru, JANGAN dikonfirmasi/ditolak<br>3. Tunggu beberapa menit<br>4. GET /order lagi | `ORDER_KEDALUWARSA_JAM=0.02` | Status order itu berubah otomatis jadi "kedaluwarsa", dan stok variannya kembali seperti semula | Status order berubah otomatis jadi "kedaluwarsa" dengan keterangan "Dibatalkan otomatis karena tidak dikonfirmasi dalam batas waktu; stok sudah dikembalikan". Stok varian kembali seperti sebelum order dibuat | **Pass** | Diuji setelah env testing diatur bersama tim backend. Pengecekan berjalan berkala oleh sistem, jadi perubahan status muncul setelah beberapa menit, bukan tepat di menit ke-1 |

## E. CAPTCHA Lokal (Buatan Sendiri) pada POST /order

| No | Test Case | Langkah Pengujian | Data Uji | Expected Result | Actual Result | Status | Keterangan |
|----|-----------|-------------------|----------|-----------------|---------------|--------|------------|
| 12 | Order tanpa header CAPTCHA saat CAPTCHA_AKTIF=false (default) | POST /order tanpa header `X-Captcha-Id` dan `X-Captcha-Jawaban` | Body order valid | Diterima (200), CAPTCHA tidak diwajibkan | 200 OK | **Pass** | - |
| 13 | GET /captcha saat CAPTCHA_AKTIF=false | GET /captcha | - | 404, pesan "CAPTCHA tidak aktif." | 404 Not Found | **Pass** | - |
| 14 | GET /captcha saat CAPTCHA_AKTIF=true | (Set CAPTCHA_AKTIF=true dan SECRET_KEY minimal 32 karakter di .env, restart backend) GET /captcha | - | 200, berisi `id`, `gambar` (SVG data URI), dan `berlaku_detik` (180). Jawaban tidak ikut dikirim. Header `Cache-Control: no-store` | 200 OK | **Pass** | - |
| 15 | Order tanpa header CAPTCHA saat CAPTCHA_AKTIF=true | POST /order tanpa `X-Captcha-Id` dan `X-Captcha-Jawaban` | Body order valid | Ditolak (400), "Verifikasi CAPTCHA belum dikirim. Muat soal dan isi jawabannya." | 400 Bad Request | **Pass** | - |
| 16 | Order dengan X-Captcha-Id sembarangan | POST /order dengan `X-Captcha-Id` berisi string asal | `X-Captcha-Id: abc123`, `X-Captcha-Jawaban: 5` | Ditolak (400), "Tantangan CAPTCHA tidak valid. Muat soal baru." | 400 Bad Request | **Pass** | - |
| 17 | Order dengan token yang tanda tangannya dirusak | Ambil `id` dari GET /captcha, ubah satu karakter, kirim POST /order | `id` hasil modifikasi | Ditolak (400), "Tantangan CAPTCHA tidak valid. Muat soal baru." | 400 Bad Request | **Pass** | Membuktikan token tidak bisa dipalsukan |
| 18 | Order dengan jawaban salah | Ambil soal, tunggu lebih dari 2 detik, kirim jawaban yang salah | `X-Captcha-Jawaban` salah | Ditolak (400), "Jawaban CAPTCHA tidak benar. Silakan muat soal baru." | 400 Bad Request | **Pass** | - |
| 19 | Order tanpa jawaban | Ambil soal, tunggu lebih dari 2 detik, kirim `X-Captcha-Id` tanpa header `X-Captcha-Jawaban` | Hanya `X-Captcha-Id` | Ditolak (400), "Jawaban CAPTCHA belum diisi. Muat soal baru lalu isi jawabannya." | 400 Bad Request | **Pass** | - |
| 20 | Order dengan jawaban bukan angka | Ambil soal, tunggu lebih dari 2 detik, kirim jawaban berupa huruf | `X-Captcha-Jawaban: abc` | Ditolak (400), "Jawaban CAPTCHA tidak benar. Silakan muat soal baru." | 400 Bad Request | **Pass** | - |
| 21 | Order dengan jawaban benar tetapi terlalu cepat | Ambil soal, langsung kirim jawaban benar dalam kurang dari 2 detik | Jawaban benar, dikirim cepat | Ditolak (400), "Jawaban dikirim terlalu cepat. Tunggu sebentar lalu muat soal baru." | 400 Bad Request | **Pass** | Batas waktu minimal (CAPTCHA_MIN_DETIK) mencegah bot yang menjawab seketika |
| 22 | Order dengan soal kedaluwarsa | Ambil soal, tunggu lebih dari 180 detik (atau set CAPTCHA_BERLAKU_DETIK=30 agar lebih singkat), lalu kirim jawaban benar | Jawaban benar, soal lama | Ditolak (400), "Soal CAPTCHA sudah kedaluwarsa atau pernah digunakan. Muat soal baru." | 400 Bad Request | **Pass** | - |
| 23 | Order dengan jawaban benar | Ambil soal, baca soal pada gambar, tunggu lebih dari 2 detik dan kurang dari 180 detik, kirim jawaban benar | `id` valid, jawaban benar, body order valid | Pesanan dibuat (200) | 200 OK | **Pass** | - |
| 24 | Token yang sama dipakai ulang | Setelah No 23 berhasil, kirim ulang POST /order dengan `id` dan jawaban yang sama | `id` dan jawaban yang sama | Ditolak (400), "Soal CAPTCHA sudah kedaluwarsa atau pernah digunakan. Muat soal baru." | 400 Bad Request | **Pass** | Token hanya berlaku sekali pakai |
| 25 | Jawaban salah membuat token hangus | Kirim jawaban salah, lalu kirim jawaban benar dengan `id` yang sama | `id` yang sama, jawaban salah lalu benar | Percobaan kedua ditolak (400), harus memuat soal baru | 400 Bad Request | **Pass** | Mencegah bot menebak jawaban berulang pada satu soal |
| 26 | Pesanan gagal tetap menghanguskan token | Kirim jawaban benar dengan jumlah melebihi stok, lalu kirim ulang dengan `id` yang sama | Jumlah item melebihi stok | Pertama ditolak karena stok (400), kedua ditolak karena token sudah dipakai (400) | 400 Bad Request | **Pass** | - |
| 27 | Pembatasan permintaan GET /captcha | Kirim lebih dari 30 permintaan GET /captcha dalam 1 menit | 31 request berturut-turut | Permintaan berlebih ditolak (429), "Terlalu banyak permintaan. Coba lagi dalam N detik." | 429 Too Many Requests | **Pass** | Batas dapat diubah lewat RATE_LIMIT_CAPTCHA_MAKS |
| 28 | SECRET_KEY terlalu pendek saat CAPTCHA aktif | Set SECRET_KEY kurang dari 32 karakter, lalu GET /captcha | `SECRET_KEY=rahasia123` | Gagal aman (503), "Layanan verifikasi CAPTCHA sedang bermasalah. Hubungi admin situs." | 503 Service Unavailable | **Pass** | Sistem menolak berjalan dengan kunci lemah, bukan membuka CAPTCHA |

**Catatan:**
- Header yang dipakai: `X-Captcha-Id` (nilai `id` dari GET /captcha) dan `X-Captcha-Jawaban` (angka hasil hitung dari gambar).
- Cara membaca soal di Postman atau Bruno: salin nilai `gambar` ke address bar browser, lalu hitung soalnya.
- Aturan yang sama juga berlaku untuk POST /pesan-kontak dan endpoint cek pesanan, karena memakai pengecekan CAPTCHA yang sama.

---
**Catatan kolom Keterangan:**
- **Sudah di fix** — bug ditemukan, dilaporkan, dan sudah diverifikasi ulang (regression test) hasilnya sesuai harapan.
- **Belum di fix** — bug ditemukan dan dilaporkan, tapi perbaikan dari tim backend belum tersedia/belum diverifikasi ulang.
- **Belum diuji** — test case butuh kondisi/konfigurasi khusus yang belum tersedia di environment testing saat ini.
- **Status Pass** Tidak ada bug sama sekali (perfect).