import { KECAMATAN_PER_KABUPATEN } from "./dataKecamatan.js";

function normalisasiNama(nilai) {
  return String(nilai || "")
    .trim()
    .toLocaleLowerCase("id-ID")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]/g, "");
}

// Nama kabupaten/kota berasal dari dropdown yang sama; normalisasi ringan menjaga pencocokan bila kapitalisasi berbeda.
export function daftarKecamatan(provinsi, kota) {
  if (!provinsi || !kota) return [];

  const daftarKabupaten = KECAMATAN_PER_KABUPATEN[provinsi];
  if (!daftarKabupaten) {
    throw new Error(`Data kecamatan untuk provinsi ${provinsi} belum tersedia secara lokal.`);
  }

  const namaKabupaten = Object.keys(daftarKabupaten).find(
    (nama) => normalisasiNama(nama) === normalisasiNama(kota),
  );
  const daftar = namaKabupaten ? daftarKabupaten[namaKabupaten] : null;
  if (!Array.isArray(daftar) || !daftar.length) {
    throw new Error(`Data kecamatan untuk ${kota} belum tersedia secara lokal.`);
  }

  return [...daftar].sort((a, b) => a.localeCompare(b, "id"));
}
