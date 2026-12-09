import { useEffect } from "react";
import { buatPengelolaKunciGulir } from "./gulirUtil.js";

const pengelola = buatPengelolaKunciGulir();

export { buatPengelolaKunciGulir, pulihkanFokus } from "./gulirUtil.js";

export function elemenPenggulirAdmin() {
  return document.querySelector("[data-admin-scroll-root]") || document.scrollingElement || document.documentElement;
}

export function useKunciGulir(aktif) {
  useEffect(() => {
    if (!aktif || typeof document === "undefined") return undefined;
    return pengelola.kunci(elemenPenggulirAdmin());
  }, [aktif]);
}

export const pengelolaKunciGulir = pengelola;
