import GambarKonten from "./GambarKonten.jsx";

// Tampilkan foto produk saja. Jika foto tidak tersedia atau gagal dimuat, tidak ada gambar pengganti.
export default function GambarProduk({ src, alt, ...props }) {
  return (
    <GambarKonten
      src={src}
      alt={alt || "Foto produk"}
      {...props}
    />
  );
}
