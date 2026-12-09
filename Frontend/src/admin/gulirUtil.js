export function buatPengelolaKunciGulir() {
  const terkunci = new Map();

  return {
    kunci(elemen) {
      if (!elemen?.style) return () => {};
      let entri = terkunci.get(elemen);
      if (!entri) {
        entri = {
          jumlah: 0,
          overflow: elemen.style.overflow,
          overscrollBehavior: elemen.style.overscrollBehavior,
        };
        terkunci.set(elemen, entri);
      }
      entri.jumlah += 1;
      elemen.style.overflow = "hidden";
      elemen.style.overscrollBehavior = "contain";
      let dilepas = false;

      return () => {
        if (dilepas) return;
        dilepas = true;
        const saatIni = terkunci.get(elemen);
        if (!saatIni) return;
        saatIni.jumlah -= 1;
        if (saatIni.jumlah <= 0) {
          elemen.style.overflow = saatIni.overflow;
          elemen.style.overscrollBehavior = saatIni.overscrollBehavior;
          terkunci.delete(elemen);
        }
      };
    },
    jumlah(elemen) {
      return terkunci.get(elemen)?.jumlah ?? 0;
    },
  };
}

export function pulihkanFokus(elemen) {
  if (!elemen || !elemen.isConnected || typeof elemen.focus !== "function") return false;
  try {
    elemen.focus({ preventScroll: true });
  } catch {
    elemen.focus();
  }
  return true;
}
