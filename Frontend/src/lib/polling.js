// Menjadwalkan polling hanya ketika tab terlihat dan memastikan satu request berjalan dalam satu waktu.
// Callback tetap bertanggung jawab memeriksa status komponen sebelum memperbarui state setelah unmount.
export function mulaiPollingTerlihat(callback, intervalMs, { dokumen = globalThis.document, jadwal = globalThis.window, jalankanSaatMulai = true } = {}) {
  if (typeof callback !== "function") throw new TypeError("Callback polling harus berupa fungsi.");
  if (!Number.isFinite(intervalMs) || intervalMs <= 0) throw new RangeError("Interval polling harus lebih besar dari 0.");
  if (!dokumen?.addEventListener || !jadwal?.setInterval || !jadwal?.clearInterval) {
    throw new TypeError("Polling membutuhkan document dan window yang mendukung event serta interval.");
  }

  let dibatalkan = false;
  let sedangBerjalan = false;
  let timer = null;
  let pemeriksaanAwal = true;

  const jalankan = async () => {
    if (dibatalkan || dokumen.visibilityState !== "visible" || sedangBerjalan) return;
    sedangBerjalan = true;
    try {
      await callback();
    } finally {
      sedangBerjalan = false;
    }
  };

  const atur = () => {
    if (timer !== null) jadwal.clearInterval(timer);
    timer = null;
    if (dokumen.visibilityState !== "visible") {
      pemeriksaanAwal = false;
      return;
    }

    if (!pemeriksaanAwal || jalankanSaatMulai) void jalankan();
    pemeriksaanAwal = false;
    timer = jadwal.setInterval(jalankan, intervalMs);
  };

  dokumen.addEventListener("visibilitychange", atur);
  atur();

  return () => {
    dibatalkan = true;
    if (timer !== null) jadwal.clearInterval(timer);
    timer = null;
    dokumen.removeEventListener("visibilitychange", atur);
  };
}
