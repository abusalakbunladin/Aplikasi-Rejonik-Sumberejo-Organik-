export function potongTeks(nilai, batas) {
  const teks = String(nilai ?? "").replace(/\s+/g, " ").trim();
  if (!batas || teks.length <= batas) return teks;
  return `${teks.slice(0, batas - 1).trimEnd()}…`;
}
