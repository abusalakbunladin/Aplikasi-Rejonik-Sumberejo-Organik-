import { useEffect, useRef, useState } from "react";
import * as api from "./api.js";

// Data tahunan dan rincian bulan dimuat terpisah agar kegagalan salah satunya tidak menghilangkan yang lain.
// Setiap perubahan filter membatalkan permintaan sebelumnya supaya respons lama tidak menimpa data baru.
export default function useLaporanBulanan(filter, aktif = true) {
  const { tahun, bulan, kembalikanKeAsal } = filter;
  const [coba, setCoba] = useState(0);
  const tahunanServer = useRef(null);
  const [tahunan, setTahunan] = useState({ kunci: null, data: null, galat: "" });
  const [rincian, setRincian] = useState({ kunci: null, data: null, galat: "" });
  const kunciTahunan = `${tahun || "server"}|${Boolean(kembalikanKeAsal)}|${coba}`;
  const kunciRincian = `${bulan || "belum-dipilih"}|${Boolean(kembalikanKeAsal)}|${coba}`;

  useEffect(() => {
    if (!aktif) return undefined;
    const kunci = `${tahun || "server"}|${Boolean(kembalikanKeAsal)}|${coba}`;
    const kunciServer = `server|${Boolean(kembalikanKeAsal)}|${coba}`;
    if (tahun && tahunanServer.current?.kunci === kunciServer
      && Number(tahunanServer.current.data?.tahun) === Number(tahun)) return undefined;
    const pengendali = new AbortController();
    api.getLaporanPenjualanBulanan(tahun || null, { kembalikanKeAsal, signal: pengendali.signal })
      .then((data) => {
        if (!tahun) tahunanServer.current = { kunci, data };
        setTahunan({ kunci, data, galat: "" });
      })
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setTahunan({ kunci, data: null, galat: err.message || "Gagal memuat laporan bulanan." });
      });
    return () => pengendali.abort();
  }, [aktif, tahun, kembalikanKeAsal, coba]);

  useEffect(() => {
    if (!aktif || !/^\d{4}-(0[1-9]|1[0-2])$/.test(bulan ?? "")) return undefined;
    const pengendali = new AbortController();
    const kunci = `${bulan}|${Boolean(kembalikanKeAsal)}|${coba}`;
    api.getRincianPenjualanBulanan(bulan, { kembalikanKeAsal, signal: pengendali.signal })
      .then((data) => setRincian({ kunci, data, galat: "" }))
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setRincian({ kunci, data: null, galat: err.message || "Gagal memuat rincian bulan." });
      });
    return () => pengendali.abort();
  }, [aktif, bulan, kembalikanKeAsal, coba]);

  const tahunanServerSesuai = tahunan.kunci === `server|${Boolean(kembalikanKeAsal)}|${coba}`
    && Number(tahunan.data?.tahun) === Number(tahun);
  const tahunanSesuai = tahunan.kunci === kunciTahunan || tahunanServerSesuai;
  const rincianSesuai = rincian.kunci === kunciRincian;
  return {
    data: tahunanSesuai ? tahunan.data : null,
    galat: tahunanSesuai ? tahunan.galat : "",
    memuat: aktif && !tahunanSesuai,
    rincian: rincianSesuai ? rincian.data : null,
    galatRincian: rincianSesuai ? rincian.galat : "",
    memuatRincian: aktif && !rincianSesuai,
    muatUlang: () => setCoba((n) => n + 1),
  };
}
