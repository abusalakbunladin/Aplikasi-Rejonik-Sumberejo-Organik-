// Logika murni tab Stok di halaman Laporan (tanpa React), supaya bisa diuji tanpa peramban.
// Semua angka datang dari server (GET /api/laporan/stok-rendah?semua=true); di sini hanya memilih baris dan merangkai teks.
// Definisi angka: backend/app/stok_laporan.py dan docs/PANDUAN.md bagian 7.12.

import { formatAngka } from "./utils.js";

// Filter status di tab Stok. Urutan dan nama tombol sesuai rencana: Habis, Menipis, Semua.
export const FILTER_STOK = [
  ["habis", "Habis"],
  ["menipis", "Menipis"],
  ["semua", "Semua"],
];
export const STATUS_STOK_BAWAAN = "semua";

// Filter "menipis" = status server `rendah` (stok > 0 tetapi <= batas); "habis" = stok <= 0. Keduanya tidak saling tumpang.
const STATUS_SERVER = { habis: "habis", menipis: "rendah" };

// ?status=habis|menipis|semua di URL. Nilai lain jatuh ke bawaan (URL buatan tangan tidak boleh merusak halaman).
export function bacaStatusStok(params) {
  const mentah = params.get("status");
  return FILTER_STOK.some(([k]) => k === mentah) ? mentah : STATUS_STOK_BAWAAN;
}

export function saringStok(baris, filter) {
  const status = STATUS_SERVER[filter];
  return status ? baris.filter((b) => b.status === status) : baris;
}

export function hitungStok(baris) {
  return {
    habis: baris.filter((b) => b.status === "habis").length,
    menipis: baris.filter((b) => b.status === "rendah").length,
    semua: baris.length,
  };
}

// Perkiraan habis: "≈ 12 hari" / "< 1 hari" / "Sudah habis" / "data kurang" / "—". Angka hari dihitung server.
export function teksPerkiraanHabis(b) {
  if (b.perkiraan_habis_status === "ada") {
    if (b.stok <= 0) return "Sudah habis";
    if (!b.perkiraan_habis_hari) return "< 1 hari";
    return `≈ ${formatAngka(b.perkiraan_habis_hari)} hari`;
  }
  return b.perkiraan_habis_status === "data_kurang" ? "data kurang" : "—";
}

// Keterangan di bawah/di samping perkiraan, untuk dua keadaan tanpa angka.
export function ketPerkiraanHabis(b) {
  if (b.perkiraan_habis_status === "data_kurang") {
    return `Baru ${formatAngka(b.transaksi_30_hari)} transaksi dalam 30 hari terakhir; perlu minimal 3 untuk memperkirakan.`;
  }
  if (b.perkiraan_habis_status === "tidak_ada_penjualan") return "Tidak ada penjualan bersih dalam 30 hari terakhir.";
  return "";
}

// Beras curah siap kemas (per varian): "cukup untuk 4 kemasan" / "belum cukup untuk 1 kemasan" / "tidak ada curah".
export function teksCurah(b) {
  if (b.curah_siap_kemas_pcs > 0) return `cukup untuk ${formatAngka(b.curah_siap_kemas_pcs)} kemasan`;
  return b.curah_sisa_kg > 0 ? "belum cukup untuk 1 kemasan" : "tidak ada curah";
}

// Isian batas di tabel -> { nilai, galat }. Kosong = kembali ke batas bawaan (nilai null). Selain itu bilangan bulat 0..1.000.000
// (sama dengan validasi server; server tetap yang memutuskan).
export const BATAS_MAKS = 1_000_000;
export function bacaIsianBatas(teks) {
  const t = String(teks ?? "").trim();
  if (t === "") return { nilai: null, galat: "" };
  if (!/^\d{1,7}$/.test(t)) return { nilai: null, galat: "Isi bilangan bulat 0 atau lebih, atau kosongkan untuk batas bawaan." };
  const nilai = Number(t);
  if (nilai > BATAS_MAKS) return { nilai: null, galat: `Paling besar ${formatAngka(BATAS_MAKS)}.` };
  return { nilai, galat: "" };
}

// Tombol "Pakai saran" tampil hanya bila ada saran dan saran itu mengubah sesuatu (batas yang berlaku sekarang berbeda).
export function adaSaran(b) {
  return b.saran_batas !== null && b.saran_batas !== undefined && b.saran_batas !== b.batas;
}

export const TEKS = {
  tertahan: "Stok yang dipotong pesanan yang belum dibayar. Kembali otomatis bila pesanan ditolak atau dibatalkan.",
  perkiraanHabis: "Stok dibagi rata-rata penjualan harian 30 hari terakhir. Hanya perkiraan.",
  fisik: "Perkiraan stok fisik: stok siap jual + tertahan. Pesanan yang sudah dibayar tetapi belum diantar sudah dihitung terjual.",
  batas:
    "Stok dianggap menipis bila sama dengan atau di bawah batas ini. Kosongkan untuk memakai batas bawaan. " +
    "\"Pakai saran\" mengisi batas dengan penjualan bersih 7 hari terakhir varian ini; batas tidak pernah berubah sendiri.",
  curah:
    "Sisa hasil giling produk ini dibagi berat varian, dibulatkan ke bawah. Curah dipakai bersama semua varian produk yang sama, " +
    "jadi angka antar varian tidak dijumlahkan.",
  terjual30: "Pcs terjual bersih (penjualan dikurangi pembatalan) 30 hari terakhir, dibaca dari buku penjualan.",
};
