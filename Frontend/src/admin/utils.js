// Kumpulan helper format yang dipakai di seluruh halaman admin.

export function formatRupiah(angka) {
  const n = Number(angka ?? 0);
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(n);
}

export function formatKg(angka) {
  const n = Number(angka ?? 0);
  const formatted = new Intl.NumberFormat("id-ID", {
    maximumFractionDigits: 2,
  }).format(n);
  return `${formatted} kg`;
}

export function formatBerat(angka) {
  const n = Number(angka ?? 0);
  const formatted = new Intl.NumberFormat("id-ID", {
    maximumFractionDigits: 2,
  }).format(n);
  return `${formatted} kg`;
}

export function formatTanggal(iso) {
  if (!iso) return "-";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "-";
  return new Intl.DateTimeFormat("id-ID", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(d);
}

export function formatPersen(angka) {
  const n = Number(angka ?? 0);
  return new Intl.NumberFormat("id-ID", {
    style: "percent",
    maximumFractionDigits: 1,
  }).format(n);
}

// ---- Format untuk halaman Laporan (P6) ----
// formatPersen di atas menerima PECAHAN (0,64 menjadi 64%) dan dipakai halaman Penggilingan. Server laporan sudah
// mengirim persen satu desimal (12,3 berarti 12,3%), jadi dua fungsi di bawah menerima angka persen apa adanya.

// Bilangan bulat berpemisah ribuan ("1.234", "-3").
export function formatAngka(angka) {
  return new Intl.NumberFormat("id-ID", { maximumFractionDigits: 0 }).format(Number(angka ?? 0));
}

// Persen yang sudah berupa persen (12,3 -> "12,3%"); null/undefined -> "—" (tidak ada dasar perbandingan).
// tanda: true menambahkan "+" pada angka positif ("+12,3%"); nol tanpa tanda.
export function formatPersenAngka(persen, { tanda = false } = {}) {
  if (persen === null || persen === undefined || Number.isNaN(Number(persen))) return "—";
  const teks = new Intl.NumberFormat("id-ID", {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
    signDisplay: tanda ? "exceptZero" : "auto",
  }).format(Number(persen));
  return `${teks}%`;
}

// Rupiah ringkas untuk ruang sempit: 12.400.000 -> "Rp12,4 jt", 850.000 -> "Rp850 rb", -2.500.000.000 -> "-Rp2,5 M".
// Tanda minus sama dengan formatRupiah ("-"). Di bawah seribu ditulis utuh ("Rp900").
const SATUAN_RINGKAS = [
  [1e12, "T"],
  [1e9, "M"],
  [1e6, "jt"],
  [1e3, "rb"],
];
export function formatRupiahRingkas(angka) {
  const n = Number(angka ?? 0);
  const tanda = n < 0 ? "-" : "";
  const mutlak = Math.abs(n);
  if (mutlak < 1e3) return `${tanda}Rp${formatAngka(mutlak)}`;
  let i = SATUAN_RINGKAS.findIndex(([batas]) => mutlak >= batas);
  let nilai = Math.round((mutlak / SATUAN_RINGKAS[i][0]) * 10) / 10;
  // 999,96 rb dibulatkan menjadi 1.000 rb: naik satu satuan supaya tertulis "Rp1 jt".
  if (nilai >= 1000 && i > 0) {
    i -= 1;
    nilai = Math.round((mutlak / SATUAN_RINGKAS[i][0]) * 10) / 10;
  }
  const teks = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 1 }).format(nilai);
  return `${tanda}Rp${teks} ${SATUAN_RINGKAS[i][1]}`;
}

// Angka negatif ditandai merah DAN bertanda minus (dari formatRupiah/formatAngka); warna saja tidak cukup.
export const kelasNegatif = (angka) => (Number(angka) < 0 ? "text-red-600" : "");

// Tanggal "YYYY-MM-DD" dari server, ditulis apa adanya tanpa Date (tidak ada pergeseran zona waktu peramban).
const BULAN_PENDEK = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];
function pecahTanggalIso(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso ?? "");
  if (!m) return null;
  const bulan = Number(m[2]);
  const hari = Number(m[3]);
  if (bulan < 1 || bulan > 12 || hari < 1 || hari > 31) return null;
  return { tahun: Number(m[1]), bulan, hari };
}

// "21 Nov 2026", "1–21 Nov 2026", "28 Okt – 3 Nov 2026", "28 Des 2025 – 3 Jan 2026". Bukan tanggal sah -> "—".
export function formatRentang(dari, sampai) {
  const a = pecahTanggalIso(dari);
  const b = pecahTanggalIso(sampai ?? dari);
  if (!a || !b) return "—";
  const nama = (t) => BULAN_PENDEK[t.bulan - 1];
  if (a.tahun === b.tahun && a.bulan === b.bulan) {
    return a.hari === b.hari ? `${a.hari} ${nama(a)} ${a.tahun}` : `${a.hari}–${b.hari} ${nama(a)} ${a.tahun}`;
  }
  if (a.tahun === b.tahun) return `${a.hari} ${nama(a)} – ${b.hari} ${nama(b)} ${b.tahun}`;
  return `${a.hari} ${nama(a)} ${a.tahun} – ${b.hari} ${nama(b)} ${b.tahun}`;
}

// Jam WIB dari ISO milik server ("2026-11-21T15:57:12+07:00" -> "15.57 WIB"). Server selalu menulis +07:00, jadi jamnya
// dibaca dari teksnya (bukan lewat Date, yang memakai zona waktu peramban). Offset lain dikonversi ke Asia/Jakarta.
export function jamWib(iso) {
  if (!iso) return "—";
  const m = /T(\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(Z|[+-]\d{2}:\d{2})$/.exec(iso);
  if (m && m[3] === "+07:00") return `${m[1]}.${m[2]} WIB`;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  const bagian = new Intl.DateTimeFormat("id-ID", { timeZone: "Asia/Jakarta", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(d);
  const nilai = (jenis) => bagian.find((x) => x.type === jenis)?.value ?? "00";
  return `${nilai("hour")}.${nilai("minute")} WIB`;
}

// Meratakan daftar produk (yang masing-masing punya array `varian`) jadi satu
// daftar varian datar, ditambahi info produk induknya. Dipakai di halaman-halaman
// yang butuh dropdown/lookup varian (Pengemasan, Penyesuaian Stok, Order, dst).
export function flattenVarian(daftarProduk) {
  const hasil = [];
  for (const produk of daftarProduk ?? []) {
    for (const v of produk.varian ?? []) {
      hasil.push({
        ...v,
        nama_produk: produk.nama,
        label: `${produk.nama} — ${formatBerat(v.berat)}`,
      });
    }
  }
  return hasil;
}

export function cx(...kelas) {
  return kelas.filter(Boolean).join(" ");
}

// Tahap pesanan = ringkasan dari status_konfirmasi (alamat / ambil di tempat) dan status_pembayaran.
// Backend mengirimnya sebagai `tahap`; turunan di bawah hanya cadangan bila respons belum memuatnya
// (aturannya sama dengan backend/app/status_order.py).
export const LABEL_TAHAP = {
  menunggu_alamat: "Menunggu Alamat",
  menunggu_pembayaran: "Menunggu Pembayaran",
  dikonfirmasi: "Dikonfirmasi",
  ditolak: "Ditolak",
  dibatalkan: "Dibatalkan",
  kedaluwarsa: "Kedaluwarsa",
  // Status stok varian (tab Stok di Laporan). StatusBadge memakai peta ini sebagai peta label umum.
  habis: "Habis",
  rendah: "Menipis",
  aman: "Aman",
};

export function tahapOrder(order) {
  if (order?.tahap) return order.tahap;
  const { status_konfirmasi: k, status_pembayaran: p } = order ?? {};
  if (k === "ditolak" || k === "dibatalkan" || k === "kedaluwarsa") return k;
  if (k === "dikonfirmasi") return p === "dikonfirmasi" ? "dikonfirmasi" : p === "ditolak" ? "ditolak" : "menunggu_pembayaran";
  return "menunggu_alamat";
}

// Tab daftar pesanan: pesanan yang ditolak admin (alamat atau pembayaran) digabung ke tab Dibatalkan.
export const tabOrder = (order) => {
  const t = tahapOrder(order);
  return t === "ditolak" ? "dibatalkan" : t;
};

// Id varian dari ?varian=ID (tombol pintas dari tab Stok di Laporan ke Pengemasan dan Penyesuaian Stok).
// Hanya bilangan bulat positif; yang lain (kosong, huruf, 0, negatif, desimal) dianggap tidak ada: string kosong.
export function bacaVarianId(params) {
  const mentah = params.get("varian") ?? "";
  return /^[1-9]\d{0,9}$/.test(mentah) ? mentah : "";
}
