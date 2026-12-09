import { API_BASE } from "./apiBase.js";
import { pesanError, PESAN_BALASAN_ANEH } from "./pesanError.js";

export const API = API_BASE;
export const rp = (n) => "Rp" + Number(n || 0).toLocaleString("id-ID");
const EVENT_SESI_PELANGGAN_HABIS = "rejonik-pelanggan-sesi-habis";
// Sesi pelanggan memakai cookie HttpOnly khusus. Header CSRF disertakan pada perubahan data.
export async function api(path, { method = "GET", body, form, headers: tambahan } = {}) {
  const headers = { ...tambahan };
  if (!["GET", "HEAD", "OPTIONS"].includes(method.toUpperCase())) {
    headers["X-Requested-With"] = "rejonik-pelanggan";
  }
  if (body) headers["Content-Type"] = "application/json";

  let res;
  try {
    res = await fetch(API + path, { method, headers, credentials: "include", body: form || (body ? JSON.stringify(body) : undefined) });
  } catch {
    const err = new Error("Tidak bisa terhubung ke server. Periksa koneksi internet lalu coba lagi.");
    err.status = 0;
    throw err;
  }

  // Balasan bisa bukan JSON (mis. halaman error 502 dari nginx), jadi jangan langsung res.json().
  const teks = await res.text();
  let data = null;
  let bisaDibaca = true;
  if (teks) {
    try {
      data = JSON.parse(teks);
    } catch {
      bisaDibaca = false;
    }
  }

  if (!res.ok) {
    const err = new Error(pesanError(res.status, data, "Terjadi kesalahan"));
    err.status = res.status;
    err.retryAfter = res.headers.get("Retry-After");
    if (res.status === 401 && !path.startsWith("/pelanggan/")) {
      window.dispatchEvent(new Event(EVENT_SESI_PELANGGAN_HABIS));
    }
    throw err;
  }
  if (!bisaDibaca) {
    const err = new Error(PESAN_BALASAN_ANEH);
    err.status = res.status;
    throw err;
  }
  return data ?? {};
}
