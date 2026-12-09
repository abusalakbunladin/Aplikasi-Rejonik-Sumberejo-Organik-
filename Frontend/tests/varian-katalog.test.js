import test from "node:test";
import assert from "node:assert/strict";
import {
  pilihVarianFallbackBeranda,
  pilihVarianStokTersedia,
  pilihVarianTermurahTersedia,
  pilihVarianTerlarisDenganFallback,
  unikkanProdukUnggulan,
} from "../src/lib/varianKatalog.js";

const varian = (id, berat, harga, stok) => ({ id, berat, harga, stok });

test("memilih harga kemasan termurah yang masih tersedia untuk katalog", () => {
  const pilihan = pilihVarianTermurahTersedia([
    varian(1, 5, 75000, 8),
    varian(2, 2.5, 42000, 4),
  ]);
  assert.equal(pilihan.id, 2);
});

test("varian baru yang lebih murah otomatis menjadi pilihan katalog", () => {
  const pilihan = pilihVarianTermurahTersedia([
    varian(1, 5, 75000, 8),
    varian(2, 2.5, 42000, 4),
    varian(3, 1, 18000, 2),
  ]);
  assert.equal(pilihan.id, 3);
});

test("melewati varian katalog yang stoknya habis", () => {
  const pilihan = pilihVarianTermurahTersedia([
    varian(1, 1, 18000, 0),
    varian(2, 2.5, 42000, 3),
    varian(3, 5, 75000, 8),
  ]);
  assert.equal(pilihan.id, 2);
});

test("mengembalikan null jika semua varian katalog habis", () => {
  assert.equal(pilihVarianTermurahTersedia([varian(1, 1, 18000, 0)]), null);
});

test("harga sama dipecahkan dengan berat lebih kecil, lalu ID lebih kecil", () => {
  const pilihan = pilihVarianTermurahTersedia([
    varian(8, 5, 40000, 1),
    varian(9, 2.5, 40000, 1),
    varian(3, 2.5, 40000, 1),
  ]);
  assert.equal(pilihan.id, 3);
});

test("mengabaikan harga, berat, dan stok yang tidak valid", () => {
  const pilihan = pilihVarianTermurahTersedia([
    varian(1, 1, 0, 5),
    varian(2, -1, 10000, 5),
    varian(3, 2, 30000, -1),
    varian(4, 5, 50000, 2),
  ]);
  assert.equal(pilihan.id, 4);
});

test("fallback beranda memilih berat terkecil yang berharga dan tersedia", () => {
  const pilihan = pilihVarianFallbackBeranda([
    varian(1, 5, 25000, 2),
    varian(2, 1, 0, 9),
    varian(3, 2.5, 45000, 4),
  ]);
  assert.equal(pilihan.id, 3);
});

test("varian_terlaris dipasangkan ke stok dengan ID varian, bukan total stok produk", () => {
  const pilihan = pilihVarianTerlarisDenganFallback({
    varian: [varian(11, 1, 25000, 0), varian(12, 5, 90000, 30)],
    varian_terlaris: { id: 11, berat: 1, harga: 25000, berdasarkan_pesanan: true },
  });
  assert.equal(pilihan.varian.id, 11);
  assert.equal(pilihan.stok, 0);
  assert.equal(pilihan.berdasarkanPesanan, true);
});

test("harga varian terlaris nol memakai fallback berat terkecil dan label pilihan awal", () => {
  const pilihan = pilihVarianTerlarisDenganFallback({
    varian: [varian(11, 5, 80000, 8), varian(12, 1, 0, 8), varian(13, 2.5, 45000, 8)],
    varian_terlaris: { id: 12, berat: 1, harga: 0, berdasarkan_pesanan: true },
  });
  assert.equal(pilihan.varian.id, 13);
  assert.equal(pilihan.harga, 45000);
  assert.equal(pilihan.berat, 2.5);
  assert.equal(pilihan.pilihanAwal, true);
  assert.equal(pilihan.fallbackHarga, true);
});

test("harga kosong memakai fallback dengan berat terkecil, bukan harga termurah", () => {
  const pilihan = pilihVarianTerlarisDenganFallback({
    varian: [varian(1, 1, 30000, 2), varian(2, 5, 20000, 2)],
    varian_terlaris: { id: 7, berat: 2.5, harga: null, berdasarkan_pesanan: true },
  });
  assert.equal(pilihan.varian.id, 1);
  assert.equal(pilihan.pilihanAwal, true);
});

test("jika tidak ada alternatif berharga dan berstok, harga tetap kosong tanpa mengambil stok gabungan", () => {
  const pilihan = pilihVarianTerlarisDenganFallback({
    varian: [varian(5, 1, 0, 30), varian(6, 5, null, 10)],
    varian_terlaris: { id: 5, berat: 1, harga: 0, berdasarkan_pesanan: true },
  });
  assert.equal(pilihan.harga, null);
  assert.equal(pilihan.stok, 30);
  assert.equal(pilihan.pilihanAwal, false);
});

test("varian tanpa data unggulan tetap dapat memilih fallback beranda", () => {
  const pilihan = pilihVarianTerlarisDenganFallback({
    varian: [varian(2, 2.5, 42000, 2)],
  });
  assert.equal(pilihan.varian.id, 2);
  assert.equal(pilihan.fallbackHarga, true);
});


test("status stok tanpa harga tetap memilih varian berstok terkecil tanpa membuat harga", () => {
  const pilihan = pilihVarianStokTersedia([
    varian(1, 5, 0, 20),
    varian(2, 1, null, 4),
    varian(3, 2.5, 0, 8),
  ]);
  assert.equal(pilihan.id, 2);
  assert.equal(pilihan.stok, 4);
  assert.equal(pilihan.harga, null);
});

test("harga kosong tidak memakai varian alternatif yang stoknya habis", () => {
  const pilihan = pilihVarianTerlarisDenganFallback({
    varian: [varian(1, 1, 0, 0), varian(2, 2.5, 25000, 0)],
    varian_terlaris: { id: 1, berat: 1, harga: 0, berdasarkan_pesanan: true },
  });
  assert.equal(pilihan.harga, null);
  assert.equal(pilihan.fallbackHarga, false);
  assert.match(pilihan.pesanHarga, /tidak ada varian lain/i);
});

test("harga terlaris kosong tanpa alternatif mempertahankan stok berdasarkan ID varian terlaris", () => {
  const pilihan = pilihVarianTerlarisDenganFallback({
    varian: [varian(21, 1, null, 6), varian(22, 5, 0, 40)],
    varian_terlaris: { id: 21, berat: 1, harga: null, berdasarkan_pesanan: true },
  });
  assert.equal(pilihan.varian.id, 21);
  assert.equal(pilihan.harga, null);
  assert.equal(pilihan.stok, 6);
  assert.equal(pilihan.pilihanAwal, false);
  assert.match(pilihan.pesanHarga, /Harga varian pilihan tidak tersedia/i);
});

test("fallback tanpa riwayat penjualan memakai ukuran terkecil yang bisa dipesan dan diberi label pilihan awal", () => {
  const pilihan = pilihVarianTerlarisDenganFallback({
    varian: [varian(1, 5, 60000, 2), varian(2, 1, 18000, 1)],
  });
  assert.equal(pilihan.varian.id, 2);
  assert.equal(pilihan.pilihanAwal, true);
  assert.equal(pilihan.berdasarkanPesanan, false);
});

test("hasil seri varian terlaris tetap mengikuti ID yang sudah dipilih backend", () => {
  const pilihan = pilihVarianTerlarisDenganFallback({
    varian: [varian(1, 1, 18000, 5), varian(2, 2.5, 42000, 5)],
    // Backend menerapkan aturan seri: kemasan lebih kecil dipilih.
    varian_terlaris: { id: 1, berat: 1, harga: 18000, jumlah_terjual: 8, berdasarkan_pesanan: true },
  });
  assert.equal(pilihan.varian.id, 1);
  assert.equal(pilihan.berdasarkanPesanan, true);
  assert.equal(pilihan.pilihanAwal, false);
});

test("produk berulang karena baris varian digabung menjadi satu kartu produk", () => {
  const hasil = unikkanProdukUnggulan([
    { id: 7, nama: "Beras Organik", varian: [varian(71, 1, 18000, 3)] },
    { id: 7, nama: "Beras Organik", varian: [varian(72, 2.5, 42000, 4)], varian_terlaris: { id: 72, berat: 2.5, harga: 42000, berdasarkan_pesanan: true } },
    { id: 8, nama: "Beras Merah", varian: [varian(81, 1, 20000, 2)] },
  ]);
  assert.equal(hasil.length, 2);
  assert.deepEqual(hasil[0].varian.map((v) => v.id), [71, 72]);
  assert.equal(hasil[0].varian_terlaris.id, 72);
  assert.equal(hasil[1].id, 8);
});
