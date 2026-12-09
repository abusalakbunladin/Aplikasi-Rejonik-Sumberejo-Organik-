import { useContext } from "react";
import { PelangganContext } from "./pelangganContext.js";

export function usePelanggan() {
  const context = useContext(PelangganContext);
  if (!context) throw new Error("usePelanggan harus dipakai di dalam <PelangganProvider>");
  return context;
}
