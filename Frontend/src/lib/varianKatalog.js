// Pemilihan varian untuk katalog dan kartu Produk Unggulan.
// Semua fungsi di file ini murni agar aturan pemilihan dapat diuji tanpa React / browser.
function angkaPositif(nilai) {
  if (nilai == null || (typeof nilai === "string" && nilai.trim() === "")) return null;
  const angka = Number(nilai);
  return Number.isFinite(angka) && angka > 0 ? angka : null;
}

function angkaStok(nilai) {
  if (nilai == null || (typeof nilai === "string" && nilai.trim() === "")) return 0;
  const angka = Number(nilai);
  return Number.isFinite(angka) ? Math.max(0, angka) : 0;
}

function angkaBerat(nilai) {
  return angkaPositif(nilai);
}

function cocokkanId(a, b) {
  return a != null && b != null && String(a) === String(b);
}

function bandingkanBerat(a, b) {
  const beratA = angkaBerat(a?.berat) ?? Number.POSITIVE_INFINITY;
  const beratB = angkaBerat(b?.berat) ?? Number.POSITIVE_INFINITY;
  if (beratA !== beratB) return beratA - beratB;
  return Number(a?.id ?? 0) - Number(b?.id ?? 0);
}

// Dipakai katalog umum: harga kemasan termurah yang masih memiliki stok.
export function pilihVarianTermurahTersedia(varian) {
  if (!Array.isArray(varian)) return null;

  return varian
    .filter((v) => angkaPositif(v?.harga) !== null && angkaBerat(v?.berat) !== null && angkaStok(v?.stok) > 0)
    .slice()
    .sort((a, b) => {
      const bedaHarga = Number(a.harga) - Number(b.harga);
      if (bedaHarga !== 0) return bedaHarga;
      return bandingkanBerat(a, b);
    })[0] ?? null;
}

// Varian stok saja dipakai untuk menjelaskan ketersediaan saat semua harga belum valid.
// Fungsi ini tidak pernah dipakai untuk membuat harga; ia hanya mencegah stok positif dibaca sebagai stok habis.
export function pilihVarianStokTersedia(varian) {
  if (!Array.isArray(varian)) return null;
  return varian
    .filter((v) => angkaBerat(v?.berat) !== null && angkaStok(v?.stok) > 0)
    .slice()
    .sort(bandingkanBerat)[0] ?? null;
}

// Fallback Produk Unggulan: jangan mengambil harga terendah, tetapi ukuran terkecil yang bisa dipesan.
export function pilihVarianFallbackBeranda(varian) {
  if (!Array.isArray(varian)) return null;

  return varian
    .filter((v) => angkaPositif(v?.harga) !== null && angkaBerat(v?.berat) !== null && angkaStok(v?.stok) > 0)
    .slice()
    .sort(bandingkanBerat)[0] ?? null;
}

// Mengikat varian_terlaris dari endpoint unggulan ke stok varian yang benar pada p.varian.
// Bila harga saat ini tidak valid, pilih ukuran terkecil lain yang punya harga dan stok.
export function pilihVarianTerlarisDenganFallback(produk) {
  const daftar = Array.isArray(produk?.varian) ? produk.varian : [];
  const terlaris = produk?.varian_terlaris ?? null;
  const cocok = terlaris?.id == null ? null : daftar.find((v) => cocokkanId(v?.id, terlaris.id)) ?? null;
  const sumberUtama = cocok ?? terlaris;

  // Harga di p.varian adalah sumber utama bila tersedia; bila field-nya tidak dikirim, pakai harga API unggulan.
  // Nilai 0 tetap dianggap tidak valid dan harus memicu fallback, bukan menampilkan Rp 0.
  const hargaSumber = cocok?.harga != null ? cocok.harga : terlaris?.harga;
  const hargaTerkini = angkaPositif(hargaSumber);

  if (terlaris && hargaTerkini !== null) {
    const varian = {
      ...terlaris,
      ...(cocok ?? {}),
      harga: hargaTerkini,
      berat: angkaBerat(cocok?.berat) ?? angkaBerat(terlaris.berat),
      // Jangan pernah memakai total stok produk atau stok varian lain.
      stok: angkaStok(cocok?.stok),
    };
    const berdasarkanPesanan = terlaris.berdasarkan_pesanan === true;
    return {
      varian,
      harga: hargaTerkini,
      berat: varian.berat,
      stok: varian.stok,
      berdasarkanPesanan,
      pilihanAwal: !berdasarkanPesanan,
      fallbackHarga: false,
      pesanHarga: "",
    };
  }

  const fallback = pilihVarianFallbackBeranda(daftar);
  if (fallback) {
    return {
      varian: fallback,
      harga: angkaPositif(fallback.harga),
      berat: angkaBerat(fallback.berat),
      stok: angkaStok(fallback.stok),
      berdasarkanPesanan: false,
      pilihanAwal: true,
      fallbackHarga: true,
      pesanHarga: "",
    };
  }

  // Tidak ada alternatif berharga dan berstok. Pertahankan varian terlaris untuk status stoknya.
  // Bila endpoint tidak mengirim varian terlaris, gunakan varian terkecil yang masih berstok untuk konteks stok.
  const stokTersedia = pilihVarianStokTersedia(daftar);
  const pilihanTanpaHarga = sumberUtama ?? stokTersedia;
  const varian = pilihanTanpaHarga
    ? {
        ...pilihanTanpaHarga,
        harga: null,
        berat: angkaBerat(cocok?.berat) ?? angkaBerat(pilihanTanpaHarga.berat),
        stok: cocok ? angkaStok(cocok.stok) : angkaStok(pilihanTanpaHarga.stok),
      }
    : null;

  return {
    varian,
    harga: null,
    berat: varian?.berat ?? null,
    stok: varian?.stok ?? 0,
    berdasarkanPesanan: false,
    pilihanAwal: false,
    fallbackHarga: false,
    pesanHarga: terlaris
      ? "Harga varian pilihan tidak tersedia dan tidak ada varian lain dengan harga aktif serta stok."
      : "Belum ada varian dengan harga aktif dan stok yang dapat dipesan.",
  };
}

// Pastikan setiap produk hanya menghasilkan satu kartu walaupun respons berisi baris varian berulang.
// Urutan asli dipertahankan agar peringkat produk unggulan dari backend tidak berubah.
export function unikkanProdukUnggulan(daftar) {
  if (!Array.isArray(daftar)) return [];
  const posisi = new Map();
  const hasil = [];
  daftar.forEach((produk) => {
    const id = produk?.id ?? produk?.produk_id;
    if (id == null) {
      hasil.push(produk);
      return;
    }
    const kunci = String(id);
    if (!posisi.has(kunci)) {
      posisi.set(kunci, hasil.length);
      hasil.push(produk);
      return;
    }

    // Jika respons terpecah per varian, gabungkan daftar varian ke satu produk dan pertahankan
    // informasi varian_terlaris dari baris mana pun yang memilikinya.
    const i = posisi.get(kunci);
    const sebelumnya = hasil[i];
    const gabungan = new Map();
    [...(Array.isArray(sebelumnya.varian) ? sebelumnya.varian : []), ...(Array.isArray(produk.varian) ? produk.varian : [])]
      .forEach((v, j) => gabungan.set(v?.id == null ? `baris-${j}` : String(v.id), v));
    hasil[i] = {
      ...sebelumnya,
      ...produk,
      varian: [...gabungan.values()],
      varian_terlaris: produk.varian_terlaris ?? sebelumnya.varian_terlaris ?? null,
    };
  });
  return hasil;
}
