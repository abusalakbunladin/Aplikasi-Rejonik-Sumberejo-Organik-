import { useCallback, useEffect, useState } from "react";
import * as api from "./api.js";

// Memuat laporan stok (semua varian, urut paling mendesak dari server) untuk tab Stok.
// Data tetap dipakai saat tab lain dibuka; tiap tab Stok diaktifkan lagi, data dimuat ulang diam-diam (baris lama tetap tampil
// sampai jawaban baru tiba). `memuat` hanya benar untuk pemuatan pertama dan "Muat ulang". Permintaan yang masih berjalan
// dibatalkan (AbortController) saat digantikan atau halaman ditutup.
export default function useLaporanStok(aktif) {
  const [coba, setCoba] = useState(0); // dinaikkan oleh muatUlang() dan setelah batas disimpan
  const [hasil, setHasil] = useState({ kunci: null, baris: null, galat: "", dimuatPada: null });

  useEffect(() => {
    if (!aktif) return undefined;
    const pengendali = new AbortController();
    async function muat() {
      try {
        const baris = await api.getLaporanStok({ signal: pengendali.signal });
        setHasil({ kunci: coba, baris, galat: "", dimuatPada: new Date().toISOString() });
      } catch (err) {
        if (err?.name === "AbortError") return; // diganti permintaan yang lebih baru: bukan galat
        // Baris lama (bila ada) tetap ditampilkan; halaman memberi tahu bahwa pemuatan ulang gagal.
        setHasil((h) => ({ ...h, kunci: coba, galat: err.message || "Gagal memuat laporan stok." }));
      }
    }
    muat();
    return () => pengendali.abort();
  }, [aktif, coba]);

  // Menyimpan batas satu varian (null = batas bawaan). Gagal = melempar galat (ditampilkan di baris itu). Berhasil = baris
  // diperbarui dari jawaban server, lalu seluruh laporan dimuat ulang diam-diam supaya tidak ada jawaban lama yang menimpanya.
  const simpanBatas = useCallback(async (id, batas) => {
    const r = await api.setBatasStokVarian(id, batas);
    setHasil((h) => ({
      ...h,
      baris: h.baris?.map((b) =>
        b.id === id ? { ...b, batas_stok: r.batas_stok, batas: r.batas, batas_sumber: r.batas_sumber, status: r.status } : b,
      ) ?? h.baris,
    }));
    setCoba((n) => n + 1);
    return r;
  }, []);

  return {
    baris: hasil.baris ?? [],
    adaData: hasil.baris !== null,
    galat: hasil.galat,
    dimuatPada: hasil.dimuatPada,
    memuat: aktif && hasil.kunci !== coba,
    muatUlang: () => setCoba((n) => n + 1),
    simpanBatas,
  };
}
