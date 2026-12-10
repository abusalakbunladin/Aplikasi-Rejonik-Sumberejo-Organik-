import GambarKonten from "./GambarKonten.jsx";

// Gunakan foto produk, lalu foto cadangan yang dipilih admin. Jika keduanya tidak tersedia,
// jangan menggambar ilustrasi atau kotak placeholder.
export default function GambarProduk({ src, cadangan, alt, ...props }) {
  return (
    <GambarKonten
      src={src}
      cadangan={cadangan}
      alt={alt || "Foto produk"}
      {...props}
    />
  );
}
