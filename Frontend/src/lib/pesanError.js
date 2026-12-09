// Mengubah balasan error backend menjadi kalimat yang enak dibaca.
// Backend mengirim {"detail": "pesan"} untuk error biasa, atau
// {"detail": [{"loc": [...], "msg": "...", "type": "..."}]} untuk error validasi (422).
// Pesan validasi bawaan pydantic berbahasa Inggris, jadi yang umum diterjemahkan di sini.
// Aturan validasinya sendiri tetap milik backend; file ini hanya merapikan tampilannya.

const LABEL_FIELD = {
  nama_pembeli: "Nama",
  no_telepon: "Nomor WhatsApp",
  provinsi: "Provinsi",
  kota: "Kota/Kabupaten",
  kecamatan: "Kecamatan",
  kode_pos: "Kode pos",
  nama_jalan: "Nama jalan",
  detail_lainnya: "Petunjuk lokasi",
  items: "Pesanan",
  jumlah: "Jumlah",
  produk_varian_id: "Varian produk",
  produk_id: "Produk",
  kategori_id: "Kategori",
  nama: "Nama",
  kontak: "Kontak",
  berat: "Berat",
  harga: "Harga",
  stok: "Stok",
  ongkir: "Ongkos kirim",
  pemasok_id: "Pemasok",
  berat_kg: "Berat",
  harga_per_kg: "Harga per kg",
  catatan: "Catatan",
  penerimaan_id: "Penerimaan",
  berat_masuk_kg: "Berat masuk",
  berat_hasil_kg: "Berat hasil",
  jumlah_pcs: "Jumlah kemasan",
  alasan: "Alasan",
  keterangan: "Keterangan",
  deskripsi: "Deskripsi",
  gambar_id: "Gambar",
  halaman: "Halaman",
  bagian: "Bagian",
  urutan: "Urutan",
  judul: "Judul",
  subjudul: "Subjudul",
  alt_text: "Teks alternatif",
};

export const PESAN_BALASAN_ANEH =
  "Balasan server tidak dikenali. Periksa alamat API (VITE_API_URL atau proxy /api di nginx).";

function angka(msg, pola) {
  return msg.match(pola)?.[1];
}

function terjemahkan(e) {
  const field = Array.isArray(e.loc) ? e.loc[e.loc.length - 1] : undefined;
  const label = LABEL_FIELD[field];
  const msg = String(e.msg ?? "");

  // Pesan buatan backend sendiri (validator kustom) sudah berbahasa Indonesia.
  if (e.type === "value_error") {
    const isi = msg.replace(/^Value error, /, "");
    return label && isi.startsWith("Field ini") ? isi.replace("Field ini", label) : isi;
  }

  let isi;
  switch (e.type) {
    case "missing":
      isi = "wajib diisi";
      break;
    case "string_too_short":
      isi = "tidak boleh kosong";
      break;
    case "string_too_long":
      isi = angka(msg, /at most (\d+)/) ? `maksimal ${angka(msg, /at most (\d+)/)} karakter` : "terlalu panjang";
      break;
    case "too_short":
      isi = "minimal harus ada 1 item";
      break;
    case "too_long":
      isi = angka(msg, /at most (\d+)/) ? `maksimal ${angka(msg, /at most (\d+)/)} item` : "terlalu banyak";
      break;
    case "string_pattern_mismatch":
      isi = "formatnya tidak sesuai (hanya huruf kecil, angka, dan garis bawah)";
      break;
    case "greater_than":
      isi = `harus lebih dari ${angka(msg, /greater than (\S+)/) ?? "batas minimum"}`;
      break;
    case "greater_than_equal":
      isi = `minimal ${angka(msg, /greater than or equal to (\S+)/) ?? "batas minimum"}`;
      break;
    case "less_than":
      isi = `harus kurang dari ${angka(msg, /less than (\S+)/) ?? "batas maksimum"}`;
      break;
    case "less_than_equal":
      isi = `maksimal ${angka(msg, /less than or equal to (\S+)/) ?? "batas maksimum"}`;
      break;
    case "int_parsing":
    case "int_from_float":
    case "int_type":
      isi = "harus berupa bilangan bulat";
      break;
    case "float_parsing":
    case "float_type":
    case "finite_number":
      isi = "harus berupa angka yang valid";
      break;
    case "literal_error":
      isi = "pilihan tidak valid";
      break;
    default:
      return label ? `${label}: ${msg}` : msg;
  }
  return label ? `${label} ${isi}` : isi.charAt(0).toUpperCase() + isi.slice(1);
}

export function pesanError(status, data, fallback) {
  const detail = data?.detail;
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail) && detail.length) {
    return [...new Set(detail.map(terjemahkan))].join(". ");
  }
  if (status === 429) return "Terlalu banyak permintaan dalam waktu singkat. Tunggu sekitar satu menit lalu coba lagi.";
  if (status >= 500) return `Server sedang bermasalah (kode ${status}). Coba lagi beberapa saat lagi.`;
  return fallback || `Permintaan gagal (kode ${status}).`;
}
