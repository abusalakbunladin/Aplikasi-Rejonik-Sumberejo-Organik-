export function jenisMedia(media) {
  const mime = String(media?.mime || "").toLowerCase();
  const nama = String(media?.nama_asli || "").toLowerCase();
  if (mime.includes("svg") || nama.endsWith(".svg")) return "SVG";
  if (mime.includes("png") || nama.endsWith(".png")) return "PNG";
  if (mime.includes("webp") || nama.endsWith(".webp")) return "WebP";
  if (mime.includes("jpeg") || mime.includes("jpg") || /\.(jpe?g)$/.test(nama)) return "JPG";
  return "Lainnya";
}

export function jenisDokumen(mime) {
  const tipe = String(mime || "").toLowerCase();
  if (tipe === "application/pdf" || tipe.includes("pdf")) return "PDF";
  if (tipe === "image/png") return "PNG";
  if (tipe === "image/jpeg" || tipe === "image/jpg") return "JPG";
  if (tipe === "image/webp") return "WebP";
  return "Lainnya";
}

export function formatUkuranMedia(byte = 0) {
  const ukuran = Number(byte) || 0;
  if (ukuran >= 1024 * 1024) return `${(ukuran / (1024 * 1024)).toFixed(1)} MB`;
  if (ukuran >= 1024) return `${Math.max(1, Math.round(ukuran / 1024))} KB`;
  return `${ukuran} B`;
}

export function filterUrutMedia(daftar, { pencarian = "", jenis = "Semua", belumDipakai = false, urutan = "terbaru" } = {}) {
  const kata = pencarian.trim().toLocaleLowerCase("id");
  const hasil = (daftar || []).filter((media) => {
    const cocokTeks = !kata || `${media.nama_asli || ""} ${media.alt_text || ""} ${media.id}`.toLocaleLowerCase("id").includes(kata);
    const cocokJenis = jenis === "Semua" || jenisMedia(media) === jenis;
    const jumlah = Number(media.jumlah_dipakai ?? media.dipakai_di?.length ?? 0);
    return cocokTeks && cocokJenis && (!belumDipakai || jumlah === 0);
  });

  const pembandingNama = (a, b) => String(a.nama_asli || "").localeCompare(String(b.nama_asli || ""), "id", { sensitivity: "base" });
  if (urutan === "terlama") hasil.sort((a, b) => new Date(a.tanggal || 0) - new Date(b.tanggal || 0) || a.id - b.id);
  else if (urutan === "nama") hasil.sort(pembandingNama);
  else if (urutan === "ukuran") hasil.sort((a, b) => Number(b.ukuran_byte || 0) - Number(a.ukuran_byte || 0));
  else hasil.sort((a, b) => new Date(b.tanggal || 0) - new Date(a.tanggal || 0) || b.id - a.id);
  return hasil;
}
