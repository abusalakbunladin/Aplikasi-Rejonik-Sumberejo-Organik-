import { useEffect, useState } from "react";
import * as api from "./api.js";
import { paramsApi } from "./laporanUtil.js";

// Memuat ringkasan (kartu) dan baris per varian (tabel) untuk satu filter periode, dari dua endpoint yang membaca buku penjualan.
// Saat filter berganti atau halaman ditutup, permintaan yang masih berjalan DIBATALKAN (AbortController), jadi jawaban lambat dari
// filter lama tidak bisa menimpa jawaban filter baru. aktif=false: tidak memuat apa pun (tab lain sedang dibuka).
//
// Hasil disimpan bersama `kunci` filter yang menghasilkannya. Selama kunci hasil berbeda dari filter sekarang, status = memuat
// dan sisa data filter sebelumnya tidak ditampilkan (tidak ada satu detik pun angka lama di bawah label periode yang baru).
export default function useLaporanPenjualan(filter, aktif = true) {
  const { periode, dari, sampai } = filter;
  const [coba, setCoba] = useState(0); // dinaikkan oleh muatUlang()
  const [hasil, setHasil] = useState({ kunci: null, ringkasan: null, baris: [], galat: "" });

  const dapatDimuat = paramsApi({ periode, dari, sampai }) !== null;
  const kunci = `${periode}|${dari}|${sampai}|${coba}`;

  useEffect(() => {
    const parameter = paramsApi({ periode, dari, sampai });
    if (!aktif || !parameter) return undefined;
    const kunciMuat = `${periode}|${dari}|${sampai}|${coba}`;
    const pengendali = new AbortController();
    async function muat() {
      try {
        const opsi = { signal: pengendali.signal };
        const [ringkasan, baris] = await Promise.all([
          api.getLaporanRingkasan(parameter, opsi),
          api.getLaporanPenjualan(parameter, opsi),
        ]);
        setHasil({ kunci: kunciMuat, ringkasan, baris, galat: "" });
      } catch (err) {
        if (err?.name === "AbortError") return; // diganti permintaan yang lebih baru: bukan galat
        setHasil({ kunci: kunciMuat, ringkasan: null, baris: [], galat: err.message || "Gagal memuat laporan penjualan." });
      }
    }
    muat();
    return () => pengendali.abort();
  }, [aktif, periode, dari, sampai, coba]);

  const sesuai = dapatDimuat && hasil.kunci === kunci;
  return {
    ringkasan: sesuai ? hasil.ringkasan : null,
    baris: sesuai ? hasil.baris : [],
    galat: sesuai ? hasil.galat : "",
    memuat: aktif && dapatDimuat && !sesuai,
    dapatDimuat,
    muatUlang: () => setCoba((n) => n + 1),
  };
}
