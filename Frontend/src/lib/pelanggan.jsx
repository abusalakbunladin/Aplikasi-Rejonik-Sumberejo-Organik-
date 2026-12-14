import { useCallback, useEffect, useMemo, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { api } from "./api.js";
import { PelangganContext } from "./pelangganContext.js";
import { usePelanggan } from "./usePelanggan.js";

export function PelangganProvider({ children }) {
  const [status, setStatus] = useState("memeriksa");
  const [pelanggan, setPelanggan] = useState(null);

  const muatSesi = useCallback(async () => {
    try {
      const data = await api("/pelanggan/sesi");
      if (data?.masuk === false) {
        setPelanggan(null);
        setStatus("keluar");
        return null;
      }
      setPelanggan(data);
      setStatus("masuk");
      return data;
    } catch {
      setPelanggan(null);
      setStatus("keluar");
      return null;
    }
  }, []);

  useEffect(() => {
    const pemuatanAwal = window.setTimeout(() => { void muatSesi(); }, 0);
    const sesiHabis = () => { setPelanggan(null); setStatus("keluar"); };
    window.addEventListener("rejonik-pelanggan-sesi-habis", sesiHabis);
    return () => {
      window.clearTimeout(pemuatanAwal);
      window.removeEventListener("rejonik-pelanggan-sesi-habis", sesiHabis);
    };
  }, [muatSesi]);

  const masuk = useCallback(async (no_telepon, password, headers) => {
    const data = await api("/pelanggan/masuk", { method: "POST", body: { no_telepon, password }, headers });
    setPelanggan(data);
    setStatus("masuk");
    return data;
  }, []);

  const daftar = useCallback(async (nama, no_telepon, password, headers) => {
    const data = await api("/pelanggan/daftar", { method: "POST", body: { nama, no_telepon, password }, headers });
    setPelanggan(data);
    setStatus("masuk");
    return data;
  }, []);

  const mintaResetKataSandi = useCallback(async (no_telepon, headers) => {
    return api("/pelanggan/lupa-password", { method: "POST", body: { no_telepon }, headers });
  }, []);

  const resetKataSandi = useCallback(async (body, headers) => {
    const data = await api("/pelanggan/reset-password", { method: "POST", body, headers });
    setPelanggan(null);
    setStatus("keluar");
    return data;
  }, []);

  const perbaruiProfil = useCallback(async (body) => {
    const data = await api("/pelanggan/profil", { method: "PATCH", body });
    setPelanggan(data);
    setStatus("masuk");
    return data;
  }, []);

  const keluar = useCallback(async () => {
    setPelanggan(null);
    setStatus("keluar");
    await api("/pelanggan/keluar", { method: "POST" }).catch(() => {});
  }, []);

  const nilai = useMemo(() => ({ status, pelanggan, masuk, daftar, mintaResetKataSandi, resetKataSandi, keluar, muatSesi, perbaruiProfil }), [status, pelanggan, masuk, daftar, mintaResetKataSandi, resetKataSandi, keluar, muatSesi, perbaruiProfil]);
  return <PelangganContext.Provider value={nilai}>{children}</PelangganContext.Provider>;
}

export function GerbangPelanggan({ children }) {
  const { status } = usePelanggan();
  const location = useLocation();
  if (status === "memeriksa") {
    return <p role="status" className="grid min-h-screen min-h-dvh place-items-center text-sm text-[#52634a]">Memeriksa akun…</p>;
  }
  if (status !== "masuk") return <Navigate to="/masuk" replace state={{ from: location }} />;
  return children;
}
