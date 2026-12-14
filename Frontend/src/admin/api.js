// Client API terpusat untuk panel admin.
// Semua request ke backend FastAPI (lihat backend/app/routers/*.py) lewat sini,
// supaya penanganan sesi login & error-nya konsisten di semua halaman.

import { API_BASE, API_BASE_TAMPIL } from "../lib/apiBase.js";
import { pesanError, PESAN_BALASAN_ANEH } from "../lib/pesanError.js";

export const API_BASE_URL = API_BASE;

// Sesi login = cookie HttpOnly yang dipasang server: tidak terbaca skrip halaman, jadi tidak bisa dicuri lewat XSS.
// Peramban mengirimnya sendiri. Di sisi JavaScript hanya tersimpan penanda "sesi habis" (untuk pesan di halaman login).
const TOKEN_LAMA_KEY = "rejonik_admin_token"; // versi lama menyimpan token di localStorage: dibersihkan
const LOGOUT_EVENT = "rejonik-admin-logout";
const HEADER_CSRF = { "X-Requested-With": "rejonik-admin" }; // wajib untuk mengubah data lewat cookie (perlindungan CSRF)
const KREDENSIAL = /^https?:\/\//i.test(API_BASE_URL) ? "include" : "same-origin";
const SESI_HABIS_KEY = "rejonik_sesi_habis";

// Token kedaluwarsa (backend: 6 jam) membuat request admin dijawab 401. Catat supaya
// halaman login bisa menjelaskan kenapa admin tiba-tiba keluar.
function catatSesiHabis() {
  try {
    sessionStorage.setItem(SESI_HABIS_KEY, "1");
  } catch {
    /* abaikan */
  }
}
export function sesiHabis() {
  try {
    return sessionStorage.getItem(SESI_HABIS_KEY) === "1";
  } catch {
    return false;
  }
}
function hapusCatatanSesiHabis() {
  try {
    sessionStorage.removeItem(SESI_HABIS_KEY);
  } catch {
    /* abaikan */
  }
}

// Token versi lama di localStorage (bisa dicuri skrip yang disusupkan) dihapus begitu panel dibuka.
export function bersihkanTokenLama() {
  try {
    localStorage.removeItem(TOKEN_LAMA_KEY);
  } catch {
    /* abaikan */
  }
}
bersihkanTokenLama();

// signal (opsional): AbortSignal untuk membatalkan permintaan yang sudah tidak dibutuhkan (mis. filter laporan berganti).
// Permintaan yang dibatalkan melempar galat bernama "AbortError"; pemanggil wajib mengabaikannya, bukan menampilkannya.
async function request(path, { method = "GET", body, auth = true, isForm = false, signal, headers: tambahan, withHeaders = false } = {}) {
  const headers = { ...HEADER_CSRF, ...tambahan };
  let payload = body;

  if (body instanceof FormData) {
    // multipart (unggah file): biarkan browser mengisi Content-Type lengkap dengan boundary-nya
  } else if (body !== undefined) {
    if (isForm) {
      headers["Content-Type"] = "application/x-www-form-urlencoded";
      payload = new URLSearchParams(body).toString();
    } else {
      headers["Content-Type"] = "application/json";
      payload = JSON.stringify(body);
    }
  }

  let res;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, { method, headers, body: payload, credentials: KREDENSIAL, signal });
  } catch (err) {
    if (err?.name === "AbortError") throw err; // dibatalkan pemanggil: bukan "server tidak terjangkau"
    throw new Error(
      `Tidak bisa menghubungi server di ${API_BASE_TAMPIL}. Pastikan backend sedang berjalan dan alamatnya benar.`,
      { cause: err },
    );
  }

  if (res.status === 401 && auth) {
    catatSesiHabis();
    window.dispatchEvent(new Event(LOGOUT_EVENT));
  }

  if (res.status === 204) return withHeaders ? { data: null, headers: res.headers } : null;

  // Balasan bisa bukan JSON (mis. halaman error 502 dari nginx), jadi jangan langsung JSON.parse.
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
    throw new Error(pesanError(res.status, data, `Permintaan gagal (status ${res.status})`));
  }
  if (!bisaDibaca) throw new Error(PESAN_BALASAN_ANEH);
  return withHeaders ? { data, headers: res.headers } : data;
}

// ---- Auth ----
export async function login(username, password, headers = {}) {
  const data = await request("/login", {
    method: "POST",
    body: { username, password },
    isForm: true,
    auth: false,
    headers,
  });
  hapusCatatanSesiHabis();
  return data; // { access_token, token_type, peran }; token sengaja tidak disimpan: sesi dipegang cookie HttpOnly
}

// Minta server menghapus cookie sesi. Bila server tidak terjangkau, cookie tetap kedaluwarsa sendiri dalam 6 jam.
export async function logout() {
  try {
    await request("/logout", { method: "POST", auth: false });
  } catch {
    /* abaikan */
  }
}

// Apakah cookie sesi masih berlaku? JavaScript tidak bisa membaca cookie HttpOnly, jadi tanya server.
// Mengembalikan { username, peran } ("pemilik" | "admin") bila sesi berlaku, atau null. Peran hanya untuk menyembunyikan tombol;
// yang menegakkan hak pemilik adalah server (403).
export async function cekSesi() {
  try {
    return (await request("/sesi", { auth: false })) ?? null;
  } catch {
    return null;
  }
}

export function onUnauthorized(callback) {
  window.addEventListener(LOGOUT_EVENT, callback);
  return () => window.removeEventListener(LOGOUT_EVENT, callback);
}

// ---- Kategori ----
export const getKategori = () => request("/kategori", { auth: false });
export const createKategori = (data) => request("/kategori", { method: "POST", body: data });
export const deleteKategori = (id) => request(`/kategori/${id}`, { method: "DELETE" });

// ---- Produk ----
export const getProduk = (kategoriId) =>
  request(`/produk${kategoriId ? `?kategori_id=${kategoriId}` : ""}`, { auth: false });
export const createProduk = (data) => request("/produk", { method: "POST", body: data });
export const updateProduk = (id, data) => request(`/produk/${id}`, { method: "PUT", body: data });
export const deleteProduk = (id) => request(`/produk/${id}`, { method: "DELETE" });

// ---- Varian produk ----
export const getVarian = (produkId) =>
  request(`/produk-varian${produkId ? `?produk_id=${produkId}` : ""}`, { auth: false });
export const createVarian = (data) => request("/produk-varian", { method: "POST", body: data });
export const updateVarian = (id, data) => request(`/produk-varian/${id}`, { method: "PUT", body: data });
export const deleteVarian = (id) => request(`/produk-varian/${id}`, { method: "DELETE" });
export const getAnalisisHapusVarian = (ids) => {
  const query = ids.map((id) => `ids=${encodeURIComponent(id)}`).join("&");
  return request(`/produk-varian/analisis-hapus?${query}`);
};
export const deleteVarianMassal = (data) => request("/produk-varian/hapus-massal", { method: "POST", body: data });

// ---- Pemasok ----
export const getPemasok = () => request("/pemasok");
export const createPemasok = (data) => request("/pemasok", { method: "POST", body: data });
// Ditolak server bila pemasok masih punya catatan penerimaan bahan baku.
export const deletePemasok = (id) => request(`/pemasok/${id}`, { method: "DELETE" });

// ---- Produksi: penerimaan bahan baku ----
export const getPenerimaan = () => request("/penerimaan");
export const createPenerimaan = (data) => request("/penerimaan", { method: "POST", body: data });
export const updateMutuPenerimaan = (id, data) =>
  request(`/penerimaan/${id}/mutu`, { method: "PATCH", body: data });
// Ikut menghapus catatan penggilingannya. Ditolak bila hasil gilingnya sudah (sebagian) dikemas.
export const deletePenerimaan = (id) => request(`/penerimaan/${id}`, { method: "DELETE" });

// ---- Produksi: penggilingan ----
export const getPenggilingan = () => request("/penggilingan");
export const createPenggilingan = (data) => request("/penggilingan", { method: "POST", body: data });
// Ditolak server bila hasil gilingnya sudah (sebagian) dikemas.
export const deletePenggilingan = (id) => request(`/penggilingan/${id}`, { method: "DELETE" });

// ---- Produksi: hasil giling ----
export const getHasilGiling = () => request("/hasil-giling");

// ---- Produksi: pengemasan ----
export const getPengemasan = () => request("/pengemasan");
export const createPengemasan = (data) => request("/pengemasan", { method: "POST", body: data });
// Menarik stok yang tersedia. Jika stok kurang, mode selisih harus dipilih secara eksplisit.
export const deletePengemasan = (id, paksaSelisihStok = false) =>
  request(`/pengemasan/${id}?paksa_selisih_stok=${paksaSelisihStok ? "true" : "false"}`, { method: "DELETE" });
export const deletePengemasanMassal = (ids, paksaSelisihStok = false) =>
  request("/pengemasan/hapus-massal", {
    method: "POST",
    body: { ids, paksa_selisih_stok: paksaSelisihStok },
  });

// ---- Order ----
export const getOrders = () => request("/order");
// Daftar pesanan bertahap dari server. Backend Tahap 2 mengirim total hasil melalui header X-Total-Count.
export const getOrdersPage = ({ tahap, cari, limit = 20, offset = 0 } = {}) => {
  const params = new URLSearchParams();
  if (tahap && tahap !== "semua") params.set("tahap", tahap);
  if (cari?.trim()) params.set("cari", cari.trim());
  params.set("limit", String(limit));
  params.set("offset", String(offset));
  return request(`/order?${params.toString()}`, { withHeaders: true }).then(({ data, headers }) => {
    const items = Array.isArray(data) ? data : [];
    const totalHeader = headers.get("X-Total-Count");
    return { items, total: totalHeader === null ? items.length : Number(totalHeader) };
  });
};
// Ringkasan jumlah pesanan per tahap (tanpa memuat seluruh detail pesanan).
export const getOrderRingkasan = () => request("/order/ringkasan");
// Pesanan yang alamatnya sudah disetujui tetapi belum dibayar lebih dari batas pengingat (bawaan 24 jam), terlama dulu, dengan
// tautan WhatsApp berisi teks pengingat. Bentuk: { jam_pengingat, jam_kedaluwarsa, daftar: [...] }.
export const getPesananPerluDiingatkan = () => request("/order/perlu-diingatkan");
export const confirmOrder = (id, data) => request(`/order/${id}/konfirmasi`, { method: "PATCH", body: data });
export const confirmPayment = (id, status_pembayaran = "dikonfirmasi") =>
  request(`/order/${id}/pembayaran`, { method: "PATCH", body: { status_pembayaran } });
// Hapus satu pesanan; stok disesuaikan berdasarkan status pembayaran dan pembatalannya. Pesanan yang pembayarannya
// sudah diverifikasi (penjualan) ditolak server (409): pakai batalkanPenjualan lebih dulu.
export const deleteOrder = (id) => request(`/order/${id}`, { method: "DELETE" });
// Hapus beberapa pesanan sekaligus (maks. 500). Pesanan dengan pembayaran terverifikasi selalu dilewati server
// (dihitung di `dilewati_dikonfirmasi`); opsi lama termasuk_dikonfirmasi sudah tidak didukung.
export const deleteOrders = (ids) => request("/order/hapus-massal", { method: "POST", body: { ids } });
// Batalkan penjualan terverifikasi tanpa menghapus apa pun: menulis pembatalan bertanda negatif ke buku penjualan.
// alasanKode: salah satu kode baku (barang_rusak, salah_kirim, pembeli_membatalkan, pembayaran_bermasalah, lainnya).
// alasan = keterangan bebas (3-250 karakter): wajib bila tanpa kode atau "lainnya", selain itu boleh kosong (server memakai
// teks baku kodenya). kembalikanStok dikirim sebagai boolean eksplisit (true menambah stok varian sebesar jumlah pesanan)
// dan disimpan server di buku penjualan sebagai stok_dikembalikan.
export const batalkanPenjualan = (id, { alasanKode, alasan, kembalikanStok = false }) =>
  request(`/order/${id}/batalkan-penjualan`, {
    method: "POST",
    body: { alasan_kode: alasanKode || undefined, alasan: alasan || undefined, kembalikan_stok: Boolean(kembalikanStok) },
  });

// ---- Penyesuaian stok ----
export const getPenyesuaianStok = () => request("/penyesuaian-stok");
export const createPenyesuaianStok = (data) => request("/penyesuaian-stok", { method: "POST", body: data });
// Membatalkan pengurangan stok itu: stok varian dikembalikan sebesar jumlahnya.
export const deletePenyesuaianStok = (id) => request(`/penyesuaian-stok/${id}`, { method: "DELETE" });

// ---- Laporan ----
// Periode: preset (nama, mis. "bulan-ini"; tanggalnya dihitung SERVER dalam WIB) ATAU dari + sampai (YYYY-MM-DD, inklusif).
// Tanpa parameter server memakai "bulan-ini" (Dashboard memanggilnya tanpa parameter). opsi: { signal } untuk AbortController.
function queryPeriode({ periode, dari, sampai } = {}) {
  const q = new URLSearchParams();
  if (dari && sampai) {
    q.set("dari", dari);
    q.set("sampai", sampai);
  } else if (periode) {
    q.set("periode", periode);
  }
  const teks = q.toString();
  return teks ? `?${teks}` : "";
}
export const getLaporanPenjualan = (params, opsi) => request(`/laporan/penjualan${queryPeriode(params)}`, opsi);
export const getLaporanRingkasan = (params, opsi) => request(`/laporan/ringkasan${queryPeriode(params)}`, opsi);
// P14: hasil pemeriksaan konsistensi harian untuk lencana status di halaman Laporan.
export const getLaporanPemeriksaan = (opsi) => request("/laporan/pemeriksaan", opsi);
export const getLaporanStokRendah = (batas) =>
  request(`/laporan/stok-rendah${batas !== undefined ? `?batas=${batas}` : ""}`);
// Tab Stok: semua varian (termasuk yang aman) dengan batas per varian, tertahan, laju jual, dan curah siap kemas. Urut paling mendesak.
export const getLaporanStok = (opsi) => request("/laporan/stok-rendah?semua=true", opsi);
// P13: rekonstruksi saldo bulan dan buku mutasi stok (tanggal WIB, hanya-baca).
export const getLaporanStokAkhirBulan = (bulan, opsi) => {
  const q = new URLSearchParams();
  if (bulan) q.set("bulan", bulan);
  return request(`/laporan/stok-akhir-bulan?${q.toString()}`, opsi);
};
export const getMutasiStok = ({ varian, dari, sampai } = {}, opsi) => {
  const q = new URLSearchParams();
  if (varian) q.set("varian", String(varian));
  if (dari) q.set("dari", dari);
  if (sampai) q.set("sampai", sampai);
  const teks = q.toString();
  return request(`/laporan/mutasi-stok${teks ? `?${teks}` : ""}`, opsi);
};
// P8: laporan tahunan dari buku penjualan. Tahun lalu diminta agar panah perbandingan tahun dan bulan
// dibaca dari persentase yang dihitung server (bukan dihitung ulang di peramban).
export const getLaporanPenjualanBulanan = (tahun, { kembalikanKeAsal = false, signal } = {}) => {
  const q = new URLSearchParams({ tahun_lalu: "true" });
  if (tahun) q.set("tahun", String(tahun));
  if (kembalikanKeAsal) q.set("kembalikan_ke_asal", "true");
  return request(`/laporan/penjualan-bulanan?${q.toString()}`, { signal });
};
export const getDrafTutupBulan = (bulan, opsi) =>
  request(`/laporan/tutup-bulan/${encodeURIComponent(bulan)}`, opsi);
export const tutupBulan = (bulan, data) =>
  request(`/laporan/tutup-bulan/${encodeURIComponent(bulan)}`, { method: "POST", body: data });
export const getRincianPenjualanBulanan = (bulan, { kembalikanKeAsal = false, signal } = {}) => {
  const q = new URLSearchParams();
  if (kembalikanKeAsal) q.set("kembalikan_ke_asal", "true");
  const teks = q.toString();
  return request(`/laporan/penjualan-bulanan/${encodeURIComponent(bulan)}${teks ? `?${teks}` : ""}`, { signal });
};
// P7 meminta tanggal konkret. Untuk preset Bulan ini/7 hari/tahun ini, frontend lebih dulu meminta
// ringkasan P5 agar batas tanggal selalu berasal dari server dalam WIB.
export const getLaporanPembatalan = ({ dari, sampai, kembalikanKeAsal = false }, opsi) => {
  const q = new URLSearchParams({ dari, sampai });
  if (kembalikanKeAsal) q.set("kembalikan_ke_asal", "true");
  return request(`/laporan/pembatalan?${q.toString()}`, opsi);
};
// Batas stok menipis (pcs) satu varian; null = kembali ke batas bawaan. Jawabannya memuat batas dan status yang berlaku.
export const setBatasStokVarian = (id, batas) =>
  request(`/produk-varian/${id}/batas-stok`, { method: "PATCH", body: { batas_stok: batas } });

// ---- Media (gambar yang diunggah admin) ----
export const getMedia = () => request("/media");
export const replaceMedia = (id, file) => {
  const form = new FormData();
  form.append("file", file);
  return request(`/media/${id}/gambar`, { method: "PUT", body: form });
};
export const renameMedia = (id, namaAsli) =>
  request(`/media/${id}/nama`, { method: "PATCH", body: { nama_asli: namaAsli } });
export const uploadMedia = (file, altText) => {
  const form = new FormData();
  form.append("file", file);
  if (altText) form.append("alt_text", altText);
  return request("/media", { method: "POST", body: form });
};

// XHR dipakai khusus unggah massal karena Fetch belum menyediakan progres unggahan.
export function uploadMediaBatch(files, altText, onProgress = () => {}) {
  const form = new FormData();
  for (const file of files) form.append("files", file);
  if (altText) form.append("alt_text", altText);

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE_URL}/media/batch`);
    xhr.withCredentials = KREDENSIAL === "include";
    xhr.setRequestHeader("X-Requested-With", "rejonik-admin");
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(Math.min(100, Math.round((event.loaded / event.total) * 100)));
    };
    xhr.onload = () => {
      if (xhr.status === 401) {
        catatSesiHabis();
        window.dispatchEvent(new Event(LOGOUT_EVENT));
      }
      let data;
      try {
        data = xhr.responseText ? JSON.parse(xhr.responseText) : null;
      } catch {
        reject(new Error(xhr.status >= 200 && xhr.status < 300 ? PESAN_BALASAN_ANEH : `Permintaan gagal (status ${xhr.status})`));
        return;
      }
      if (xhr.status < 200 || xhr.status >= 300) {
        reject(new Error(pesanError(xhr.status, data, `Permintaan gagal (status ${xhr.status})`)));
        return;
      }
      resolve(data);
    };
    xhr.onerror = () => reject(new Error(`Tidak bisa menghubungi server di ${API_BASE_TAMPIL}. Pastikan backend sedang berjalan dan alamatnya benar.`));
    xhr.onabort = () => reject(new DOMException("Unggahan dibatalkan.", "AbortError"));
    xhr.send(form);
  });
}

export const deleteMedia = (id) => request(`/media/${id}`, { method: "DELETE" });

// ---- Dokumen unduhan konten publik (terpisah dari galeri Media/Gambar) ----
export const uploadDokumen = (file) => {
  const form = new FormData();
  form.append("file", file);
  return request("/dokumen", { method: "POST", body: form });
};
export const deleteDokumen = (id) => request(`/dokumen/${id}`, { method: "DELETE" });

// ---- Konten situs (teks + gambar per halaman publik) ----
export const getKontenSemua = (halaman) =>
  request(`/konten/semua${halaman ? `?halaman=${encodeURIComponent(halaman)}` : ""}`);
export const createKonten = (data) => request("/konten", { method: "POST", body: data });
export const updateKonten = (id, data) => request(`/konten/${id}`, { method: "PUT", body: data });
export const deleteKonten = (id) => request(`/konten/${id}`, { method: "DELETE" });
export const getKontenSkema = () => request("/konten/skema");
export const urutkanKonten = (urutan) => request("/konten/urutan", { method: "PUT", body: { urutan } });

// ---- Pesan dari formulir Kontak ----
export const getPesanKontak = () => request("/pesan-kontak");
export const getRingkasanPesanKontak = () => request("/pesan-kontak/ringkasan");
export const tandaiPesanKontak = (id, sudahDibaca) =>
  request(`/pesan-kontak/${id}`, { method: "PATCH", body: { sudah_dibaca: sudahDibaca } });
export const hapusPesanKontak = (id) => request(`/pesan-kontak/${id}`, { method: "DELETE" });

// ---- Konfigurasi publik (versi backend, status CAPTCHA) ----
export const getKonfigurasi = () => request("/konfigurasi", { auth: false });


// ---- Penanganan akun pembeli dan privasi (semua tindakan sensitif ditegakkan backend) ----
export const getAkunPelanggan = ({ q = "", halaman = 1, batas = 50, status = "semua" } = {}) => {
  const params = new URLSearchParams({ q, halaman: String(halaman), batas: String(batas), status });
  return request(`/privasi/pelanggan?${params}`);
};
export const updateAkunPelanggan = (id, data) =>
  request(`/privasi/pelanggan/${id}`, { method: "PUT", body: data });
export const setStatusAkunPelanggan = (id, aktif) =>
  request(`/privasi/pelanggan/${id}/status`, { method: "PATCH", body: { aktif } });
export const pratinjauHapusAkunPelanggan = (id) =>
  request(`/privasi/pelanggan/${id}/pratinjau-hapus`, { method: "POST" });
export const hapusAkunPelanggan = (id, data) =>
  request(`/privasi/pelanggan/${id}`, { method: "DELETE", body: data });
export const pratinjauHapusDataPembeli = (data) =>
  request("/privasi/hapus-data-pembeli/pratinjau", { method: "POST", body: data });
export const hapusDataPembeli = (data) =>
  request("/privasi/hapus-data-pembeli", { method: "POST", body: data });

export const getPermintaanResetKataSandi = (status = "menunggu") =>
  request(`/privasi/permintaan-reset-password?status=${encodeURIComponent(status)}`);
export const terbitkanKodeResetKataSandi = (id) =>
  request(`/privasi/permintaan-reset-password/${id}/terbitkan-kode`, { method: "POST" });
export const tolakPermintaanResetKataSandi = (id) =>
  request(`/privasi/permintaan-reset-password/${id}/tolak`, { method: "POST" });
