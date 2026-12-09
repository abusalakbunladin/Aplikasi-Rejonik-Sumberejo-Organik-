// Titik lokasi pengambilan pesanan (toko) untuk tombol "Buka Google Maps" di halaman pesan.
//
// Tautan Maps dibuat dari KOORDINAT, bukan dari teks alamat: pencarian teks "Desa Krajan Mimbaan, ..." hanya membawa
// pembeli ke tengah desa, sedangkan koordinat jatuh persis di titik toko.
// Admin bisa menggantinya di Konten Halaman > Umum > Kontak & alamat > "Titik koordinat toko". Kolom itu boleh diisi
// format apa pun yang disalin dari Google Maps (lihat bacaKoordinat). Bila kosong atau tidak terbaca, titik bawaan
// di bawah ini yang dipakai, jadi tombol tidak pernah berubah menjadi pencarian teks.

export const KOORDINAT_AMBIL_BAWAAN = `7°42'29.3"S 114°00'50.4"E`;

const MINUS = /[\u2212\u2013\u2014]/g; // tanda minus "cantik" hasil salin-tempel -> "-"
const angka = (s) => Number(String(s).replace(",", "."));

// Derajat-menit-detik, mis. 7°42'29.3"S 114°00'50.4"E. Menit dan detik boleh tidak ada; tanda menit: ' atau ′ atau ’;
// tanda detik: " atau ″ atau ” atau '' (dua apostrof). Lintang dan bujur boleh dalam urutan apa pun.
const DMS =
  /(\d{1,3}(?:[.,]\d+)?)\s*°\s*(?:(\d{1,2}(?:[.,]\d+)?)\s*['\u2032\u2019]\s*)?(?:(\d{1,2}(?:[.,]\d+)?)\s*(?:["\u2033\u201d]|'{2}|\u2032{2}|\u2019{2})\s*)?([NSEWnsew])/g;

const sahLintang = (v) => Number.isFinite(v) && Math.abs(v) <= 90;
const sahBujur = (v) => Number.isFinite(v) && Math.abs(v) <= 180;

/**
 * Terima teks koordinat, kembalikan { lat, lng } dalam derajat desimal, atau null bila tidak terbaca/tidak masuk akal.
 *   Desimal : "-7.708139, 114.014"   (tanda koma, titik koma, atau spasi sebagai pemisah; titik sebagai desimal)
 *   DMS     : `7°42'29.3"S 114°00'50.4"E`  (format yang ditampilkan Google Maps saat titik diklik)
 */
export function bacaKoordinat(teks) {
  const s = String(teks ?? "").replace(MINUS, "-").trim();
  if (!s) return null;

  if (s.includes("°")) {
    const hasil = [...s.matchAll(DMS)];
    if (hasil.length !== 2) return null;
    let lat = null;
    let lng = null;
    for (const [, d, m, det, arah] of hasil) {
      const belahan = arah.toUpperCase();
      let nilai = angka(d) + (m ? angka(m) / 60 : 0) + (det ? angka(det) / 3600 : 0);
      if (belahan === "S" || belahan === "W") nilai = -nilai;
      if (belahan === "N" || belahan === "S") {
        if (lat !== null) return null; // dua lintang
        lat = nilai;
      } else {
        if (lng !== null) return null; // dua bujur
        lng = nilai;
      }
    }
    return sahLintang(lat) && sahBujur(lng) ? { lat, lng } : null;
  }

  const m = s.match(/^(-?\d{1,3}(?:\.\d+)?)\s*[,;\s]\s*(-?\d{1,3}(?:\.\d+)?)$/);
  if (!m) return null;
  const lat = Number(m[1]);
  const lng = Number(m[2]);
  return sahLintang(lat) && sahBujur(lng) ? { lat, lng } : null;
}

const dms = (nilai, positif, negatif) => {
  // Hitung dalam persepuluh detik busur supaya pembulatan tidak menghasilkan "60.0" detik.
  const t = Math.round(Math.abs(nilai) * 36000);
  const derajat = Math.floor(t / 36000);
  const menit = Math.floor((t % 36000) / 600);
  const detik = (t % 600) / 10;
  return `${derajat}°${String(menit).padStart(2, "0")}'${detik.toFixed(1).padStart(4, "0")}"${nilai < 0 ? negatif : positif}`;
};

/** { lat, lng } -> `7°42'29.3"S 114°00'50.4"E`, untuk ditampilkan ke pembeli. */
export const teksKoordinat = ({ lat, lng }) => `${dms(lat, "N", "S")} ${dms(lng, "E", "W")}`;

/** Tautan Google Maps yang menjatuhkan pin tepat di koordinat (6 desimal ~ 0,1 m). */
export const tautanMaps = ({ lat, lng }) =>
  `https://www.google.com/maps/search/?api=1&query=${lat.toFixed(6)},${lng.toFixed(6)}`;

/** Titik dari isian admin; salah/kosong -> titik bawaan toko. */
export const titikAmbil = (isian) => bacaKoordinat(isian) ?? bacaKoordinat(KOORDINAT_AMBIL_BAWAAN);
