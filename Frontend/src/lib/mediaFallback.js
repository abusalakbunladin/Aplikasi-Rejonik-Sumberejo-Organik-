// Sumber gambar dibersihkan sebelum dipakai agar URL kosong atau duplikat tidak dicoba berulang.
export function daftarSumberGambar(...sumber) {
  return [...new Set(sumber.filter((url) => typeof url === "string" && url.trim()).map((url) => url.trim()))];
}

// Mengembalikan null setelah seluruh sumber gagal; komponen dapat menampilkan placeholder yang konsisten.
export function sumberGambarPadaTahap(sumber, tahap = 0) {
  if (!Array.isArray(sumber) || !Number.isInteger(tahap) || tahap < 0) return null;
  return sumber[tahap] ?? null;
}
