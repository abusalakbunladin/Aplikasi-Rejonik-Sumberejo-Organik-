import { api } from "./api.js";

export function ambilSoalCaptcha(endpoint = "/captcha") {
  return api(endpoint);
}

export function normalisasiJawabanCaptcha(nilai) {
  return String(nilai ?? "").trim().replace(/\D/g, "").slice(0, 4);
}

export function headerCaptcha(captcha) {
  const id = String(captcha?.id ?? "");
  const jawaban = normalisasiJawabanCaptcha(captcha?.jawaban);
  return id && jawaban ? { "X-Captcha-Id": id, "X-Captcha-Jawaban": jawaban } : {};
}

export function pesanGalatCaptcha(status, detail = "") {
  if (typeof detail === "string" && detail.trim()) return detail;
  if (status === 503) return "Layanan verifikasi CAPTCHA sedang bermasalah. Coba lagi nanti.";
  if (status === 429) return "Terlalu banyak permintaan soal CAPTCHA. Tunggu sebentar lalu coba lagi.";
  if (status === 400) return "Verifikasi CAPTCHA tidak berhasil. Silakan muat soal baru.";
  return "Soal CAPTCHA tidak dapat diproses. Silakan coba lagi.";
}
