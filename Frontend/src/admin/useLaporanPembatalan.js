import { useEffect, useState } from "react";
import * as api from "./api.js";
import { paramsApi } from "./laporanUtil.js";

// Untuk preset, tanggal konkret selalu diminta dari endpoint ringkasan P5 (kalender WIB dari server).
// Filter kustom sudah berupa tanggal WIB dari URL. Endpoint P7 tetap menjadi satu-satunya sumber daftar dan angka pembatalan.
export default function useLaporanPembatalan(filter, aktif = true) {
  const { periode, dari, sampai, kembalikanKeAsal } = filter;
  const [coba, setCoba] = useState(0);
  const [hasil, setHasil] = useState({ kunci: null, data: null, galat: "" });
  const dapatDimuat = paramsApi({ periode, dari, sampai }) !== null;
  const kunci = `${periode}|${dari}|${sampai}|${Boolean(kembalikanKeAsal)}|${coba}`;

  useEffect(() => {
    if (!aktif || !dapatDimuat) return undefined;
    const pengendali = new AbortController();
    const kunciMuat = `${periode}|${dari}|${sampai}|${Boolean(kembalikanKeAsal)}|${coba}`;
    async function muat() {
      try {
        const opsi = { signal: pengendali.signal };
        const parameter = paramsApi({ periode, dari, sampai });
        const batas = parameter.dari && parameter.sampai
          ? { dari: parameter.dari, sampai: parameter.sampai }
          : await api.getLaporanRingkasan(parameter, opsi);
        const data = await api.getLaporanPembatalan({
          dari: batas.dari,
          sampai: batas.sampai,
          kembalikanKeAsal,
        }, opsi);
        setHasil({ kunci: kunciMuat, data, galat: "" });
      } catch (err) {
        if (err?.name === "AbortError") return;
        setHasil({ kunci: kunciMuat, data: null, galat: err.message || "Gagal memuat daftar pembatalan." });
      }
    }
    muat();
    return () => pengendali.abort();
  }, [aktif, dapatDimuat, periode, dari, sampai, kembalikanKeAsal, coba]);

  const sesuai = hasil.kunci === kunci;
  return {
    data: sesuai ? hasil.data : null,
    galat: sesuai ? hasil.galat : "",
    memuat: aktif && dapatDimuat && !sesuai,
    dapatDimuat,
    muatUlang: () => setCoba((n) => n + 1),
  };
}
