// Logika murni halaman Laporan (tanpa React), supaya bisa diuji tanpa peramban.
// Aturan dari rencana: preset dikirim sebagai NAMA dan tanggalnya dihitung server (WIB). Peramban tidak menghitung tanggal;
// ia hanya membaca/menulis filter di URL dan menampilkan angka serta tanggal yang dikirim server.

import { STATUS_STOK_BAWAAN } from "./stokUtil.js";
import { formatRentang, formatRupiahRingkas } from "./utils.js";

export const TAB_LAPORAN = [
  ["penjualan", "Penjualan"],
  ["stok", "Stok"],
  ["bulanan", "Per bulan"],
  ["pembatalan", "Pembatalan"],
];
export const TAB_BAWAAN = "penjualan";

export const PRESET_PERIODE = [
  ["hari-ini", "Hari ini"],
  ["7-hari", "7 hari"],
  ["bulan-ini", "Bulan ini"],
  ["bulan-lalu", "Bulan lalu"],
  ["tahun-ini", "Tahun ini"],
  ["kustom", "Kustom"],
];
export const PERIODE_BAWAAN = "bulan-ini";

const TANGGAL_ISO = /^\d{4}-\d{2}-\d{2}$/;

// Cara server memilih pembanding (nilai `bandingkan` pada respons ringkasan).
export const LABEL_BANDING = {
  "tanggal-sama-bulan-lalu": "tanggal yang sama bulan lalu",
  "tanggal-sama-tahun-lalu": "tanggal yang sama tahun lalu",
  "bulan-sebelumnya": "bulan sebelumnya",
  "periode-sebelumnya": "periode sebelumnya",
};

// ---- Filter di URL: /admin/laporan?tab=penjualan&periode=7-hari  atau  ?tab=penjualan&periode=kustom&dari=...&sampai=... ----

// Membaca filter dari URLSearchParams. Nilai yang tidak dikenal jatuh ke bawaan (URL buatan tangan tidak boleh merusak halaman).
export function bacaFilter(params) {
  const tabMentah = params.get("tab");
  const tab = TAB_LAPORAN.some(([k]) => k === tabMentah) ? tabMentah : TAB_BAWAAN;
  const dari = TANGGAL_ISO.test(params.get("dari") ?? "") ? params.get("dari") : "";
  const sampai = TANGGAL_ISO.test(params.get("sampai") ?? "") ? params.get("sampai") : "";
  const periodeMentah = params.get("periode");
  let periode = PRESET_PERIODE.some(([k]) => k === periodeMentah) ? periodeMentah : PERIODE_BAWAAN;
  if (!periodeMentah && dari && sampai) periode = "kustom"; // ?dari=..&sampai=.. tanpa periode berarti kustom
  return { tab, periode, dari: periode === "kustom" ? dari : "", sampai: periode === "kustom" ? sampai : "" };
}

// Tahun/bulan tidak ditebak dari jam komputer admin. Bila URL belum lengkap, halaman meminta
// endpoint P7 memilih tahun dan tanggal WIB server, lalu menuliskan hasilnya kembali ke URL.
export function bacaFilterHalaman(params) {
  const dasar = bacaFilter(params);
  const bulanMentah = params.get("bulan") ?? "";
  const tahunDariBulan = /^\d{4}-(0[1-9]|1[0-2])$/.test(bulanMentah) ? bulanMentah.slice(0, 4) : "";
  const tahunMentah = params.get("tahun") ?? tahunDariBulan;
  const tahun = /^\d{4}$/.test(tahunMentah) && Number(tahunMentah) >= 2020 ? tahunMentah : "";
  const bulan = /^\d{4}-(0[1-9]|1[0-2])$/.test(bulanMentah) && bulanMentah.slice(0, 4) === tahun
    ? bulanMentah
    : "";
  return {
    ...dasar,
    tahun,
    bulan,
    kembalikanKeAsal: params.get("kembalikan_ke_asal") === "true",
  };
}

// Menulis filter ke query string. Tanggal hanya ikut bila periode kustom. `status` (filter tab Stok: habis | menipis | semua; dibaca
// oleh bacaStatusStok di stokUtil.js, bukan oleh bacaFilter) hanya ditulis di tab Stok dan hanya bila bukan bawaan, jadi alamat
// tab Penjualan dan alamat tab Stok bawaan tidak berubah.
export function susunQuery({ tab, periode, dari, sampai, status, tahun, bulan, kembalikanKeAsal }) {
  const q = new URLSearchParams();
  q.set("tab", tab);
  if (tab === "bulanan") {
    const tahunPilih = /^\d{4}$/.test(String(tahun ?? "")) && Number(tahun) >= 2020 ? String(tahun) : "";
    const bulanPilih = /^\d{4}-(0[1-9]|1[0-2])$/.test(String(bulan ?? "")) && String(bulan).slice(0, 4) === tahunPilih
      ? String(bulan)
      : "";
    if (tahunPilih) q.set("tahun", tahunPilih);
    if (bulanPilih) q.set("bulan", bulanPilih);
    if (kembalikanKeAsal) q.set("kembalikan_ke_asal", "true");
    return q;
  }
  // Tab Pembatalan memakai filter periode yang sama dengan Penjualan. Preset bawaan sengaja
  // tidak ditulis agar alamat sederhananya tetap /admin/laporan?tab=pembatalan.
  if (tab !== "pembatalan" || periode !== PERIODE_BAWAAN) q.set("periode", periode);
  if (periode === "kustom") {
    if (dari) q.set("dari", dari);
    if (sampai) q.set("sampai", sampai);
  }
  if (tab === "stok" && status && status !== STATUS_STOK_BAWAAN) q.set("status", status);
  if (kembalikanKeAsal) q.set("kembalikan_ke_asal", "true");
  return q;
}

// Parameter untuk API, atau null bila filter belum lengkap/sah (kustom tanpa dua tanggal, atau dari setelah sampai).
// Perbandingan teks YYYY-MM-DD cukup untuk urutan tanggal; panjang rentang (maks. 366 hari) dinilai server.
export function paramsApi({ periode, dari, sampai }) {
  if (periode !== "kustom") return { periode };
  if (!dari || !sampai || dari > sampai) return null;
  return { dari, sampai };
}

// Pesan untuk filter kustom yang belum bisa dimuat ("" bila tidak ada masalah).
export function pesanFilterKustom({ periode, dari, sampai }) {
  if (periode !== "kustom") return "";
  if (!dari || !sampai) return "Pilih tanggal \"Dari\" dan \"Sampai\" lalu tekan Terapkan.";
  if (dari > sampai) return "Tanggal \"Dari\" tidak boleh setelah tanggal \"Sampai\".";
  return "";
}

// ---- Kartu dan tabel memakai satu definisi ----

// Jumlah dari baris tabel per varian. Rupiah bersih tabel dibandingkan dengan `bersih` kartu, pcs dengan `pcs_bersih`.
export function totalBaris(baris) {
  const jumlah = (kunci) => baris.reduce((t, b) => t + (b[kunci] ?? 0), 0);
  return {
    terjualPcs: jumlah("terjual_pcs"),
    pembatalanPcs: jumlah("pembatalan_pcs"),
    terjualBersihPcs: jumlah("terjual_bersih_pcs"),
    penjualanBersih: jumlah("penjualan_bersih"),
  };
}

// Kartu (ringkasan) dan tabel (per varian) adalah dua permintaan terpisah. Bila ada penjualan masuk di antara keduanya,
// angkanya bisa berbeda; kembalikan false agar halaman menyuruh muat ulang, bukan diam-diam menampilkan dua angka berbeda.
export function kartuSamaDenganTabel(ringkasan, baris) {
  if (!ringkasan) return true;
  const t = totalBaris(baris);
  return t.penjualanBersih === ringkasan.bersih && t.terjualBersihPcs === ringkasan.pcs_bersih;
}

// ---- Selisih terhadap pembanding (persen dihitung SERVER; di sini hanya merangkai teks) ----

// Hanya penjualan bersih yang punya pembanding dari server (P5 sengaja membatasi `pembanding` ke metrik itu).
export function selisihPenjualanBersih(ringkasan) {
  const p = ringkasan?.pembanding;
  if (!p) return null;
  const bagian = [`dibanding ${formatRupiahRingkas(p.nilai)}`, formatRentang(p.dari, p.sampai)];
  if (p.perkiraan) bagian.push("perkiraan");
  return { persen: p.perubahan_persen ?? null, teks: bagian.join(" · ") };
}

export const SELISIH_BELUM_ADA = { persen: null, teks: "Pembanding belum tersedia" };

// Kalimat tentang periode yang sedang ditampilkan, memakai tanggal dari server.
export function keteranganPeriode(ringkasan) {
  if (!ringkasan) return "";
  const rentang = formatRentang(ringkasan.dari, ringkasan.sampai);
  const p = ringkasan.pembanding;
  const cara = LABEL_BANDING[ringkasan.bandingkan];
  if (!p || !cara) return `Periode ${rentang}`;
  return `Periode ${rentang} · pembanding: ${cara} (${formatRentang(p.dari, p.sampai)})`;
}

