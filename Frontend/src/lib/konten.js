// Konten situs publik (semua teks dan gambar) dan daftar produk, dibaca dari backend.
//
// Teks dan foto tidak lagi tertanam di kode halaman. Admin mengubahnya lewat menu "Konten Halaman" dan "Media";
// halaman publik membacanya di sini. Cara pakai di komponen halaman:
//
//   const { satu, daftar } = useKonten("tentang");
//   satu("hero").judul                  // item pertama bagian "hero"
//   satu("komitmen", 2).deskripsi       // item ke-3 bagian "komitmen"
//   satu("kontak", 0, "umum").data.email // bagian dari halaman lain
//   daftar("pemesanan").map(...)        // seluruh isi bagian berbentuk daftar (mis. FAQ)
//
// satu() tidak pernah mengembalikan undefined: bagian/item yang tidak ada menghasilkan objek kosong, sehingga
// halaman tetap tampil walaupun admin mengosongkan sesuatu.
import { createContext, useContext, useMemo } from "react";
import { urlMedia } from "./apiBase.js";
import { tautanMaps, teksKoordinat, titikAmbil } from "./koordinat.js";
import { pilihVarianStokTersedia, pilihVarianTermurahTersedia, pilihVarianTerlarisDenganFallback } from "./varianKatalog.js";

const KOSONG = Object.freeze({
  id: null, judul: "", subjudul: "", deskripsi: "",
  gambar_url: null, gambar_alt: "", gambar2_url: null, gambar2_alt: "",
  dokumen_url: null, dokumen_nama: "", dokumen_mime: "", dokumen_ukuran: 0, data: Object.freeze({}),
});

export function rapikan(k) {
  return {
    ...k,
    judul: k.judul ?? "", subjudul: k.subjudul ?? "", deskripsi: k.deskripsi ?? "",
    gambar_url: urlMedia(k.gambar_url), gambar_alt: k.gambar_alt ?? "",
    gambar2_url: urlMedia(k.gambar2_url), gambar2_alt: k.gambar2_alt ?? "",
    dokumen_url: urlMedia(k.dokumen_url), dokumen_nama: k.dokumen_nama ?? "",
    dokumen_mime: k.dokumen_mime ?? "", dokumen_ukuran: k.dokumen_ukuran ?? 0,
    data: k.data ?? {},
  };
}

const BATAS_STOK_TERBATAS = 10;
function teksBeratKemasan(beratKg) {
  const berat = Number(beratKg);
  if (!Number.isFinite(berat) || berat <= 0) return "";
  const format = (angka) => angka.toLocaleString("id-ID", { maximumFractionDigits: 3 });
  return berat < 1 ? `${format(berat * 1000)} g` : `${format(berat)} kg`;
}

// Beranda memakai varian_terlaris dari endpoint khusus Produk Unggulan.
// Katalog umum tidak menerima data penjualan, jadi memakai harga kemasan termurah yang masih berstok.
export function ringkasProduk(p, mode = "katalog") {
  const varian = Array.isArray(p.varian) ? p.varian : [];
  const pilihanBeranda = mode === "beranda" ? pilihVarianTerlarisDenganFallback(p) : null;
  const pilihanKatalog = pilihanBeranda ? null : pilihVarianTermurahTersedia(varian);
  // Bila semua harga kosong/0 tetapi masih ada stok, status tetap mencerminkan stok yang nyata.
  // Varian ini tidak dipakai untuk membuat harga atau mengklaim suatu ukuran sebagai pilihan harga.
  const pilihanStokKatalog = pilihanBeranda || pilihanKatalog ? null : pilihVarianStokTersedia(varian);
  const pilihan = pilihanBeranda?.varian ?? pilihanKatalog ?? pilihanStokKatalog;
  const harga = pilihanBeranda ? pilihanBeranda.harga : pilihanKatalog?.harga != null ? Number(pilihanKatalog.harga) : null;
  const berat = pilihanBeranda ? pilihanBeranda.berat : pilihanKatalog?.berat != null ? Number(pilihanKatalog.berat) : null;
  // Status Beranda harus berasal dari ID varian_terlaris yang sama; katalog memakai varian yang dipilih.
  const stok = pilihanBeranda ? pilihanBeranda.stok : Number((pilihanKatalog ?? pilihanStokKatalog)?.stok) || 0;
  const adaHargaAktif = varian.some((v) => Number(v?.harga) > 0 && Number.isFinite(Number(v?.harga)));
  const pesanHarga = pilihanBeranda?.pesanHarga || (harga == null && varian.length
    ? pilihanStokKatalog
      ? "Stok tersedia, tetapi belum ada varian dengan harga aktif."
      : adaHargaAktif
        ? "Harga tersedia, tetapi stok seluruh varian sedang habis."
        : "Belum ada varian dengan harga aktif dan stok."
    : "");

  return {
    id: p.id,
    nama: p.nama,
    deskripsi: p.deskripsi ?? "",
    gambar_url: urlMedia(p.gambar_url),
    gambar_alt: p.gambar_alt || p.nama,
    harga,
    berat,
    labelBerat: berat != null ? teksBeratKemasan(berat) : "",
    berdasarkanPesanan: pilihanBeranda?.berdasarkanPesanan ?? false,
    pilihanAwal: pilihanBeranda?.pilihanAwal ?? false,
    fallbackHarga: pilihanBeranda?.fallbackHarga ?? false,
    pesanHarga,
    idVarianTampil: pilihan?.id ?? null,
    stokVarianTampil: stok,
    punyaVarian: varian.length > 0,
    status: stok <= 0 ? "habis" : stok <= BATAS_STOK_TERBATAS ? "terbatas" : "tersedia",
  };
}

export const KontenCtx = createContext({ status: "memuat", peta: new Map(), produk: [], galat: "", muatUlang: () => {} });

export function useKonten(halaman) {
  const { peta } = useContext(KontenCtx);
  return useMemo(
    () => ({
      satu: (bagian, indeks = 0, dari = halaman) => peta.get(`${dari}/${bagian}`)?.[indeks] ?? KOSONG,
      daftar: (bagian, dari = halaman) => peta.get(`${dari}/${bagian}`) ?? [],
    }),
    [peta, halaman],
  );
}

export function useProduk() {
  return useContext(KontenCtx).produk;
}

// Nama toko yang dipakai di kartu pengambilan bila admin belum mengisinya (sama dengan nama di header situs).
const NAMA_TOKO_BAWAAN = "Sumberejo Organik";

// Alamat, jam ambil, titik lokasi toko, dan nomor WhatsApp dari "Umum > Kontak & alamat" (dipakai juga halaman pesan).
// Kolom baru (nama_toko, patokan, koordinat) belum ada di data lama, jadi semuanya punya nilai cadangan.
export function useKontak() {
  const { satu } = useKonten("umum");
  const d = satu("kontak").data;
  const alamat = d.alamat ?? "";
  const namaToko = (d.nama_toko ?? NAMA_TOKO_BAWAAN).trim();
  const titik = titikAmbil(d.koordinat);
  return {
    alamat,
    namaToko,
    patokan: (d.patokan ?? "").trim(),
    // Alamat pengambilan utuh untuk ringkasan dan persetujuan pembeli: nama toko + alamat (tanpa mengulang nama toko
    // bila admin sudah menuliskannya di dalam alamat).
    alamatAmbil: [namaToko && !alamat.toLowerCase().includes(namaToko.toLowerCase()) ? namaToko : "", alamat].filter(Boolean).join(", "),
    telepon: d.telepon ?? "",
    whatsapp: d.whatsapp ?? "",
    email: d.email ?? "",
    jamOperasional: d.jam_operasional ?? "",
    jamAmbil: d.jam_ambil ?? "",
    koordinatTeks: teksKoordinat(titik),
    linkMaps: tautanMaps(titik), // pin tepat di titik toko, bukan pencarian teks alamat
    linkWa: linkWhatsApp(d.whatsapp),
  };
}

// "0895-3471-47286" / "+62 895 ..." -> https://wa.me/62895347147286 (kosong bila bukan nomor).
export function linkWhatsApp(nomor, teks) {
  let angka = String(nomor ?? "").replace(/\D/g, "");
  if (angka.startsWith("0")) angka = `62${angka.slice(1)}`;
  if (angka.length < 9) return "";
  return `https://wa.me/${angka}${teks ? `?text=${encodeURIComponent(teks)}` : ""}`;
}

// Gaya latar gambar dari alamat gambar di backend (menggantikan latar yang sebelumnya ditanam sebagai kelas utilitas).
export function latar(url) {
  return url ? { backgroundImage: `url("${url}")` } : undefined;
}


// 35250 -> "Rp 35.250" (awalan "Rp. " untuk gaya katalog).
export const rupiah = (n, awalan = "Rp ") => `${awalan}${Number(n || 0).toLocaleString("id-ID")}`;
