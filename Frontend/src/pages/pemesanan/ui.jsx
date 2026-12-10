import { Fragment, useEffect, useRef } from "react";
import { motion } from "motion/react";
import Ikon from "./ikon.jsx";
import { gulirKeElemenJikaPerlu } from "../../lib/gulir.js";

// Judul halaman + penunjuk 4 langkah (sesuai desain Figma).
export function JudulHalaman({ langkah, metode }) {
  const label = [
    "Produk",
    metode === "kirim" ? "Alamat" : "Identitas",
    "Konfirmasi",
    "Selesai",
  ];
  return (
    <header className="space-y-5 select-none">
      <div className="space-y-2">
        <h1 className="text-2xl leading-tight font-black text-primary sm:text-4xl lg:text-[44px]">
          Pemesanan Beras Organik
        </h1>
        <p className="text-sm leading-relaxed font-medium text-quaternary sm:text-[15px] lg:text-[17.5px]">
          Ikuti 4 langkah berikut sampai pesanan berhasil dikonfirmasi.
        </p>
      </div>
      <ol className="flex items-center" aria-label="Langkah pemesanan">
        {label.map((t, i) => {
          const n = i + 1;
          const aktif = n === langkah;
          const capai = n <= langkah;
          return (
            <Fragment key={t}>
              {i > 0 && (
                <li
                  aria-hidden="true"
                  className={`mx-1 h-1 min-w-2 flex-1 rounded-full sm:mx-4 sm:min-w-3 ${capai ? "bg-primary" : "bg-slate-400"}`}
                />
              )}
              <li
                className="flex shrink-0 items-center gap-1 sm:gap-3.5"
                aria-current={aktif ? "step" : undefined}
              >
                <span
                  className={`grid size-9 shrink-0 place-items-center rounded-full text-base font-semibold sm:size-13 sm:text-2xl ${
                    aktif
                      ? "bg-side text-white"
                      : capai
                        ? "bg-primary text-white"
                        : "bg-slate-400 text-white"
                  }`}
                >
                  {n}
                </span>
                <span
                  className={`${aktif ? "inline" : "hidden"} whitespace-nowrap text-xs font-medium sm:inline sm:text-base lg:text-xl ${
                    aktif
                      ? "text-side"
                      : capai
                        ? "text-primary"
                        : "text-slate-400"
                  }`}
                >
                  {t}
                </span>
              </li>
            </Fragment>
          );
        })}
      </ol>
    </header>
  );
}

// Lencana bulat kecil (mis. "Siap dikirim", "Alamat valid").
export function Lencana({
  children,
  className = "bg-white text-side border-2 border-side",
}) {
  return (
    <span
      className={`inline-flex shrink-0 items-center rounded-full p-1 px-3 text-xs font-bold whitespace-nowrap ${className}`}
    >
      {children}
    </span>
  );
}

export function PesanGalat({ children }) {
  if (!children) return null;
  return (
    <p
      role="alert"
      className="rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-800"
    >
      {children}
    </p>
  );
}

export function Perhatian({ children }) {
  return (
    <div className="flex items-center gap-3 rounded-md border-2 border-primary bg-white p-4">
      <span className="grid size-9 shrink-0 place-items-center rounded-full bg-side text-white">
        <Ikon nama="info" className="size-5.5" />
      </span>
      <div className="flex flex-col">
        <p className="text-sm font-medium text-accentThrd">
          <b className="text-lg font-bold">Perhatian:</b>
        </p>

        <span className="text-xs font-medium text-quaternary">{children}</span>
      </div>
    </div>
  );
}

// Baris "label ........ nilai" untuk ringkasan.
export function BarisRingkas({ label, nilai, tebal = false }) {
  return (
    <div
      className={`flex items-center justify-between gap-4 ${tebal ? "text-xl" : "text-lg"}`}
    >
      <p
        className={
          tebal ? "font-semibold text-[#3b2f2a]" : "font-medium text-[#3b2f2a]"
        }
      >
        {label}
      </p>
      <p className="text-right font-bold text-[#446c31]">{nilai}</p>
    </div>
  );
}

// Pintu keluar saat pesanan sebelumnya masih tercatat (menunggu admin / sudah dikonfirmasi tetapi belum diselesaikan):
// pembeli yang membuka tab baru atau berubah pikiran tidak boleh terkunci. Memulai pesanan baru TIDAK membatalkan pesanan
// lama di server, jadi pembeli diberi tahu nomornya dan harus menghubungi admin bila ingin membatalkannya.
export function KonfirmasiPesananBaru({ order, onYa, onTidak }) {
  const ref = useRef(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.focus({ preventScroll: true });
    gulirKeElemenJikaPerlu(el, { block: "center", headerSelector: null });
  }, []);
  const dikonfirmasi = order?.status_konfirmasi === "dikonfirmasi";
  return (
    <div
      ref={ref}
      tabIndex={-1}
      role="alertdialog"
      aria-labelledby="judul-pesanan-baru"
      aria-describedby="isi-pesanan-baru"
      onKeyDown={(e) => e.key === "Escape" && onTidak()}
      className="space-y-4 rounded-md border-2 border-yellow-500 bg-yellow-50 p-4"
    >
      <div className="space-y-2">
        <p id="judul-pesanan-baru" className="text-lg font-bold text-amber-900">
          Mulai pesanan baru?
        </p>
        <p
          id="isi-pesanan-baru"
          className="text-sm leading-6 font-medium text-amber-900"
        >
          Pesanan <b>#{order?.id}</b>{" "}
          {dikonfirmasi
            ? "sudah dikonfirmasi admin dan tetap berlaku"
            : "sudah dikirim ke admin dan tetap tercatat"}
          . Halaman ini hanya berhenti menampilkannya. Catat nomor pesanannya;
          bila ingin membatalkannya, hubungi admin lewat WhatsApp dan sebutkan
          nomor tersebut.
        </p>
      </div>
      <div className="flex flex-wrap gap-3">
        <motion.button
          type="button"
          onClick={onYa}
          className="h-fit w-fit cursor-pointer"
          initial="rest"
          whileTap="tap"
          animate="rest"
        >
          <motion.div
            className="rounded-full border border-side p-2 px-4"
            variants={{
              rest: {
                backgroundColor: "var(--color-side)",
                color: "#ffffff",
              },
              tap: {
                backgroundColor: "#ffffff",
                color: "var(--color-side)",
              },
            }}
            transition={{
              duration: 0,
            }}
          >
            <span className="font-bold">Ya, buat pesanan baru</span>
          </motion.div>
        </motion.button>
        <motion.button
          type="button"
          onClick={onTidak}
          className="h-fit w-fit cursor-pointer"
          initial="rest"
          whileTap="tap"
          animate="rest"
        >
          <motion.div
            className="rounded-full border border-side p-2 px-4"
            variants={{
              rest: {
                backgroundColor: "#ffffff",
                color: "var(--color-side)",
              },
              tap: {
                backgroundColor: "var(--color-side)",
                color: "#ffffff",
              },
            }}
            transition={{
              duration: 0,
            }}
          >
            <span className="font-bold">Tetap di sini</span>
          </motion.div>
        </motion.button>
      </div>
    </div>
  );
}
