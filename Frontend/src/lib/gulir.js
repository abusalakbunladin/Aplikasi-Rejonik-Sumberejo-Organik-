export function kurangiGerakPengguliran() {
  return typeof window !== "undefined" && Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)").matches);
}

export function terlihatDiLayar(elemen, { insetAtas = 0, insetBawah = 8 } = {}) {
  if (!elemen?.getBoundingClientRect || !elemen.getClientRects().length) return false;
  const rect = elemen.getBoundingClientRect();
  return rect.top >= insetAtas && rect.bottom <= window.innerHeight - insetBawah;
}

export function gulirKeElemenJikaPerlu(elemen, { block = "start", headerSelector = ".nav", inset = 8, behavior } = {}) {
  if (!elemen?.getBoundingClientRect || !elemen.getClientRects().length) return false;
  const header = headerSelector ? document.querySelector(headerSelector) : null;
  const batasAtas = Math.max(0, header?.getBoundingClientRect().bottom ?? 0) + inset;
  if (terlihatDiLayar(elemen, { insetAtas: batasAtas })) return false;
  elemen.scrollIntoView({
    block,
    behavior: behavior ?? (kurangiGerakPengguliran() ? "auto" : "smooth"),
  });
  return true;
}

export function gulirKeAtas(behavior = "smooth") {
  if (typeof window === "undefined") return;
  window.scrollTo({ top: 0, behavior: kurangiGerakPengguliran() ? "auto" : behavior });
}
