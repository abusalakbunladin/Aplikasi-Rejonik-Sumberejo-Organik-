import { useState } from "react";
import { motion } from "motion/react";

export default function GambarKonten({
  src,
  alt = "",
  className = "",
  animated = false,
  ...props
}) {
  const sumberUtama = typeof src === "string" ? src.trim() : "";
  const [sumberGagal, setSumberGagal] = useState("");
  const alamat = sumberUtama && sumberGagal !== sumberUtama ? sumberUtama : "";
  const Gambar = animated ? motion.img : "img";

  // Jika foto utama kosong atau gagal dimuat, jangan tampilkan gambar pengganti.
  if (!alamat) return null;

  return (
    <Gambar
      {...props}
      src={alamat}
      alt={alt}
      loading={props.loading ?? "lazy"}
      decoding="async"
      onError={() => setSumberGagal(sumberUtama)}
      className={`max-h-full max-w-full ${className || "object-contain"}`}
    />
  );
}
