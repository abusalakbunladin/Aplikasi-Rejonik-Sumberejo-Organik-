import { api } from "./api.js";

let janji = null;

// Status CAPTCHA harus berasal dari server. Kegagalan API diteruskan ke pemanggil
// sehingga halaman tidak pernah diam-diam menganggap CAPTCHA mati.
export function ambilKonfigurasi({ muatUlang = false } = {}) {
  if (muatUlang) janji = null;
  if (!janji) {
    janji = api("/konfigurasi")
      .then((nilai) => {
        if (!nilai || typeof nilai.captcha_aktif !== "boolean" || typeof nilai.versi !== "string") {
          throw new Error("Konfigurasi server tidak lengkap. Muat ulang untuk mencoba lagi.");
        }
        return nilai;
      })
      .catch((galat) => {
        janji = null;
        throw galat;
      });
  }
  return janji;
}
