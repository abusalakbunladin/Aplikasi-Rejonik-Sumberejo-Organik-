// Konstanta dan fungsi kecil untuk halaman pemesanan. Aturan harga/stok/status
// TIDAK dihitung di sini: semuanya milik backend, file ini hanya merapikan tampilan.

export const KEY = "rejonik_pesanan"; // { id, token, akhir }: token pelacakan rahasia, bukan nomor HP

export const rp = (n) => "Rp" + Number(n || 0).toLocaleString("id-ID");
export const rpSpasi = (n) => "Rp " + Number(n || 0).toLocaleString("id-ID");
export const beratLabel = (kg) => `${Number(kg).toLocaleString("id-ID")} kg`; // 2.5 -> "2,5 kg"
export const beratRingkas = (kg) => `${Number(kg)}kg`; // 2.5 -> "2.5kg"
export const nomorPesanan = (id) => `#${id}`;
export const MAKS_JUMLAH = 1000; // batas jumlah per item di backend (MAKS_JUMLAH_ORDER)

const TAHAP_PESANAN = Object.freeze({
  menunggu_alamat: "Menunggu Konfirmasi",
  menunggu_pembayaran: "Menunggu Pembayaran",
  dikonfirmasi: "Dikonfirmasi",
  ditolak: "Ditolak",
  dibatalkan: "Dibatalkan",
  kedaluwarsa: "Kedaluwarsa",
});

export function labelTahapPesanan(tahap) {
  return TAHAP_PESANAN[tahap] ?? String(tahap ?? "");
}

// Alamat & jam pengambilan pesanan diatur di panel admin (Konten Halaman > Umum > Kontak & alamat),
// dibaca lewat useKontak() di lib/konten.js. Tautan lacak paket di bawah adalah layanan pihak ketiga.
export const LINK_LACAK_PAKET = "https://jet.co.id/track";

export const FORM_KOSONG = {
  nama: "",
  telp: "",
  provinsi: "",
  kota: "",
  kecamatan: "",
  kode_pos: "",
  nama_jalan: "",
  detail: "",
};

// Isi form dari pesanan yang sudah tersimpan di server (dipakai saat halaman dimuat ulang).
export const formDariOrder = (o) => ({
  nama: o.nama_pembeli ?? "",
  telp: o.no_telepon ?? "",
  provinsi: o.provinsi ?? "",
  kota: o.kota ?? "",
  kecamatan: o.kecamatan ?? "",
  kode_pos: o.kode_pos ?? "",
  nama_jalan: o.nama_jalan ?? "",
  detail: o.detail_lainnya ?? "",
});

export const gabungAlamat = (f) =>
  [f.nama_jalan, f.kecamatan, f.kota, f.provinsi].filter(Boolean).join(", ") + (f.kode_pos ? ` ${f.kode_pos}` : "");

export const PROVINSI = [
  "Aceh", "Sumatera Utara", "Sumatera Barat", "Riau", "Kepulauan Riau", "Jambi", "Sumatera Selatan",
  "Kepulauan Bangka Belitung", "Bengkulu", "Lampung", "DKI Jakarta", "Banten", "Jawa Barat", "Jawa Tengah",
  "DI Yogyakarta", "Jawa Timur", "Bali", "Nusa Tenggara Barat", "Nusa Tenggara Timur", "Kalimantan Barat",
  "Kalimantan Tengah", "Kalimantan Selatan", "Kalimantan Timur", "Kalimantan Utara", "Sulawesi Utara",
  "Gorontalo", "Sulawesi Tengah", "Sulawesi Barat", "Sulawesi Selatan", "Sulawesi Tenggara", "Maluku",
  "Maluku Utara", "Papua", "Papua Barat", "Papua Barat Daya", "Papua Selatan", "Papua Tengah", "Papua Pegunungan",
];

// Pesanan terakhir disimpan di localStorage (dipakai bersama SEMUA tab) supaya pembeli yang menutup halaman saat
// menunggu admin bisa melanjutkan. Karena dipakai bersama, ada tiga aturan supaya antar tab tidak saling mengunci/menimpa:
//   1. Pesanan yang sudah SELESAI (langkah 4) tidak ikut terbawa ke tab/jendela baru. Tab baru langsung mulai dari
//      langkah 1. Muat ulang tab yang sama tetap menampilkan halaman Selesai (lihat KEY_TAB).
//   2. Menghapus catatan hanya berlaku bila catatan itu masih milik pesanan yang dimaksud. Tab yang sudah usang tidak
//      boleh menghapus pesanan yang baru dibuat di tab lain.
//   3. Menyimpan tidak menimpa pesanan yang lebih baru (id lebih besar) yang sudah dicatat tab lain.
// Pesanan yang belum selesai (menunggu admin / menunggu konfirmasi akhir) tetap dipulihkan di tab baru, dan halamannya
// menyediakan tombol "Buat pesanan baru" supaya pembeli tidak terkunci.
//
// localStorage/sessionStorage bisa diblokir (mode privat) atau berisi data rusak: jangan sampai halaman ikut error.
export const KEY_TAB = "rejonik_pesanan_tab"; // sessionStorage (per tab): id pesanan yang sedang ditampilkan tab ini
export const KEY_TOKEN_TAB = "rejonik_pesanan_tab_token"; // token rahasia khusus tab ini
export const ID_PESANAN_MAKS = 2147483647; // batas signed INT pada kolom orders.id
const tokenLacakValid = (token) => typeof token === "string" && /^[a-f0-9]{32}$/i.test(token);

// ID di URL harus persis angka positif yang dapat disimpan oleh kolom orders.id.
export function idPesananValid(nilai) {
  if (typeof nilai !== "string" && typeof nilai !== "number") return false;
  const teks = String(nilai);
  if (!/^[1-9]\d*$/.test(teks)) return false;
  const angka = Number(teks);
  return Number.isSafeInteger(angka) && angka <= ID_PESANAN_MAKS;
}

// Token pelacakan HMAC backend selalu 32 karakter heksadesimal.
export function tokenDariHash(hash) {
  const teksHash = String(hash || "");
  if (!teksHash.startsWith("#")) return null;
  const isi = teksHash.slice(1);
  const nilai = new URLSearchParams(isi).get("t");
  return tokenLacakValid(nilai) ? nilai : null;
}

export function tautanPelacakan(id, token, origin = "") {
  if (!idPesananValid(id) || !tokenLacakValid(token)) return null;
  return `${String(origin).replace(/\/$/, "")}/pesan/${id}#t=${token}`;
}

function bacaCatatan() {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) || "null");
    return s && typeof s === "object" && idPesananValid(s.id) && tokenLacakValid(s.token) ? s : null;
  } catch {
    return null;
  }
}

// Token disimpan di sessionStorage agar tab yang lebih lama tetap bisa melacak pesanan
// meskipun localStorage bersama sudah diperbarui oleh tab lain.
function bacaTokenTab(id) {
  try {
    if (sessionStorage.getItem(KEY_TAB) !== String(id)) return null;
    const data = JSON.parse(sessionStorage.getItem(KEY_TOKEN_TAB) || "null");
    return data && String(data.id) === String(id) && tokenLacakValid(data.token) ? data.token : null;
  } catch {
    return null;
  }
}

export function bacaTokenPesanan(id) {
  if (!idPesananValid(id)) return null;
  const dariTab = bacaTokenTab(id);
  if (dariTab) return dariTab;
  const catatan = bacaCatatan();
  if (catatan && Number(catatan.id) === Number(id)) {
    tandaiTab(id, catatan.token);
    return catatan.token;
  }
  return null;
}

// Pemeriksaan read-only untuk halaman cek pesanan: jangan menyalin ID/token ke storage saat sekadar menampilkan tautan.
export function adaTokenPesananLokal(id) {
  if (!idPesananValid(id)) return false;
  if (bacaTokenTab(id)) return true;
  const catatan = bacaCatatan();
  return Boolean(catatan && Number(catatan.id) === Number(id) && tokenLacakValid(catatan.token));
}

export function tandaiTab(id, token) {
  try {
    sessionStorage.setItem(KEY_TAB, String(id));
    if (tokenLacakValid(token)) sessionStorage.setItem(KEY_TOKEN_TAB, JSON.stringify({ id: String(id), token }));
    else sessionStorage.removeItem(KEY_TOKEN_TAB);
  } catch {
    /* abaikan */
  }
}

function lepasTab(id) {
  try {
    const idTab = sessionStorage.getItem(KEY_TAB);
    if (id === undefined || idTab === String(id)) {
      sessionStorage.removeItem(KEY_TAB);
      sessionStorage.removeItem(KEY_TOKEN_TAB);
    }
  } catch {
    /* abaikan */
  }
}

// /pesan tanpa ID hanya memulihkan pesanan yang belum selesai. Pesanan selesai tetap
// dapat dibuka melalui /pesan/:id dari tab yang menyimpan tokennya.
export function bacaTersimpan() {
  const s = bacaCatatan();
  return s && !s.akhir ? s : null;
}

export function simpanPesanan(data) {
  if (!data || !idPesananValid(data.id) || !tokenLacakValid(data.token)) return;
  tandaiTab(data.id, data.token);
  try {
    const sekarang = bacaCatatan();
    if (sekarang && Number(sekarang.id) > Number(data.id)) return; // ID terbesar tetap menang di localStorage bersama
    localStorage.setItem(KEY, JSON.stringify(data));
  } catch {
    /* abaikan */
  }
}

// hapusPesanan(id): hapus catatan bersama hanya bila cocok; token session hanya dihapus pada tab/pesanan yang cocok.
export function hapusPesanan(id) {
  lepasTab(id);
  try {
    if (id !== undefined) {
      const sekarang = bacaCatatan();
      if (sekarang && Number(sekarang.id) !== Number(id)) return;
    }
    localStorage.removeItem(KEY);
  } catch {
    /* abaikan */
  }
}
