// Fungsi murni untuk memilih file dokumen unggahan atau tautan cadangan lama.
export function pilihanUnduhanSertifikat(konten) {
  const urlDokumen = konten?.dokumen_url || null;
  const urlLama = konten?.data?.unduh_url || null;
  return {
    downloadUrl: urlDokumen || urlLama || null,
    downloadLegacy: !urlDokumen && Boolean(urlLama),
  };
}

export function labelJenisDokumen(mime) {
  const tipe = String(mime || "").toLowerCase();
  if (tipe === "application/pdf" || tipe.includes("pdf")) return "PDF";
  if (tipe === "image/png") return "PNG";
  if (tipe === "image/jpeg" || tipe === "image/jpg") return "JPG";
  if (tipe === "image/webp") return "WebP";
  return "Dokumen";
}
