import { useState } from "react";
import { motion } from "motion/react";

export default function GambarKonten({
  src,
  cadangan,
  alt = "",
  className = "",
  animated = false,
  ...props
}) {
  const sumberUtama = typeof src === "string" ? src.trim() : "";
  const sumberCadangan = typeof cadangan === "string" ? cadangan.trim() : "";
  const sumber = [sumberUtama, sumberCadangan].filter(
    (nilai, indeks, daftar) => nilai && daftar.indexOf(nilai) === indeks,
  );
  const kunciSumber = sumber.join("\u0000");
  const [status, setStatus] = useState({ kunci: "", indeks: 0 });
  const indeks = status.kunci === kunciSumber ? status.indeks : 0;
  const alamat = sumber[indeks];
  const Gambar = animated ? motion.img : "img";

  // Tidak membuat gambar pengganti buatan. Foto cadangan hanya dicoba jika memang disetel.
  if (!alamat) return null;

  return (
    <Gambar
      {...props}
      src={alamat}
      alt={alt}
      loading={props.loading ?? "lazy"}
      decoding="async"
      onError={() => {
        setStatus((sebelumnya) => ({
          kunci: kunciSumber,
          indeks: (sebelumnya.kunci === kunciSumber ? sebelumnya.indeks : 0) + 1,
        }));
      }}
      className={`max-h-full max-w-full ${className || "object-contain"}`}
    />
  );
}
