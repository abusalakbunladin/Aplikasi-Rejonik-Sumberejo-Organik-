# Frontend — Aplikasi Rejonik (Sumberejo Organik)

Antarmuka situs (React + Vite + Tailwind). Semua teks dan foto halaman publik dibaca dari backend lewat `/api`
(`src/lib/api.js`, `src/lib/KontenProvider.jsx`), jadi frontend tidak membawa konten sendiri.

## Menjalankan

Dari folder ini (Node.js 20.19+ atau 22.12+, syarat Vite 8):

```
npm install
npm run dev      # http://localhost:5173 ; permintaan /api diteruskan ke backend di 127.0.0.1:8000
npm run build    # hasil di dist/ ; disajikan oleh backend (atau nginx)
npm run lint
```

Backend harus sudah berjalan (`python manage.py jalankan` di folder `backend/`, atau `jalankan.bat` / `./jalankan.sh` di
akar proyek). Atur `VITE_PROXY_TARGET` bila backend ada di host lain dan `VITE_API_URL` bila API ada di server lain
(lihat `.env.example`).

## Folder `public/`

Sengaja hampir kosong: foto situs disimpan di backend (`backend/app/seed_media/`) dan diatur dari panel admin. Isi
`public/` lama di repo (foto bawaan versi sebelumnya) tidak dipakai lagi oleh frontend ini dan boleh dibiarkan atau
dihapus dari repo sesuai keputusan tim.

## Dokumentasi

Panduan menjalankan, deploy, panel admin, dan pengujian ada di `docs/PANDUAN.md` (bagian 7 catatan rilis). Indeks dokumen: `docs/README.md`.
