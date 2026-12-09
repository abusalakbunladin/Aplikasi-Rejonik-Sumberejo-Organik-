// Alamat dasar API — satu sumber untuk halaman publik, halaman pesan, dan panel admin.
//
// Urutan penentuan:
//   1. VITE_API_URL kalau diisi, mis. "https://api.contoh.com/api" (API di server lain; harus diakhiri /api).
//   2. selain itu "/api" pada asal (origin) yang sama. Backend menyajikan situs dan API sekaligus, dan saat
//      `npm run dev` Vite meneruskan /api ke backend (lihat vite.config.js), jadi tidak ada urusan CORS.
function tentukanBase() {
  let dariEnv = (import.meta.env?.VITE_API_URL || "").trim().replace(/\/+$/, "");
  // File .env versi lama berisi alamat server saja ("http://localhost:8000"); API kini berada di bawah /api.
  if (/^https?:\/\/[^/]+$/.test(dariEnv)) dariEnv += "/api";
  return dariEnv || "/api";
}

export const API_BASE = tentukanBase();

// Untuk ditampilkan di pesan error: "/api" -> "http://alamat-situs/api".
export const API_BASE_TAMPIL = /^https?:\/\//.test(API_BASE)
  ? API_BASE
  : `${typeof window === "undefined" ? "" : window.location.origin}${API_BASE}`;

// Alamat gambar dari backend. Backend mengirim alamat dari akar ("/api/uploads/abc.webp") kecuali MEDIA_BASE_URL
// diisi. Alamat itu sudah benar apa adanya bila API satu asal dengan situs; bila API ada di server lain
// (VITE_API_URL absolut) alamatnya diberi asal server itu.
export function normalisasiUrlMedia(url, baseApi = API_BASE) {
  if (!url || typeof url !== "string") return null;
  const alamat = url.trim();
  if (!alamat) return null;
  if (/^(https?:)?\/\//i.test(alamat) || /^(data|blob):/i.test(alamat)) return alamat;

  const base = String(baseApi || "/api").replace(/\/+$/, "");
  // Backend standar mengirim /api/uploads/..., sedangkan beberapa data lama mungkin berisi
  // "uploads/..." tanpa garis miring. Bentuk relatif harus tetap berada di bawah prefix API.
  const path = alamat.startsWith("/") || alamat.startsWith("api/")
    ? `/${alamat.replace(/^\/+/, "")}`
    : `${base}/${alamat.replace(/^\/+/, "")}`;

  if (/^https?:\/\//i.test(base)) {
    const asalApi = new URL(base).origin;
    return new URL(path, asalApi).href;
  }
  return path.startsWith("/") ? path : `/${path}`;
}

export function urlMedia(url) {
  return normalisasiUrlMedia(url, API_BASE);
}
