import { useMemo, useState } from "react";
import Ikon from "./ikon.jsx";
import { motion } from "motion/react";
import { PesanGalat } from "./ui.jsx";
import { MAKS_JUMLAH, beratLabel, beratRingkas, rp, rpSpasi } from "./util.js";
import { urlMedia } from "../../lib/apiBase.js";
import {
  daftarSumberGambar,
  sumberGambarPadaTahap,
} from "../../lib/mediaFallback.js";
import { useKonten } from "../../lib/konten.js";

const kartu = "rounded-sm border-2 border-accentThrd bg-tertiary";

function GambarProdukPesan({ sumber, alt }) {
  const [tahap, setTahap] = useState(0);
  const src = sumberGambarPadaTahap(sumber, tahap);
  if (!src) {
    return (
      <div
        role="img"
        aria-label={
          alt ? `Gambar ${alt} tidak tersedia` : "Gambar produk tidak tersedia"
        }
        className="grid aspect-square w-full place-items-center rounded-md bg-[#f3f5ee] px-4 text-center text-sm font-medium text-accentThrd lg:max-w-60"
      >
        Gambar produk tidak tersedia
      </div>
    );
  }
  return (
    <img
      src={src}
      alt={alt}
      width="280"
      height="280"
      loading="lazy"
      decoding="async"
      onError={() => setTahap((sebelumnya) => sebelumnya + 1)}
      className="aspect-square max-h-60 w-full rounded-md bg-white object-cover xl:max-w-60"
    />
  );
}

function Pil({ aktif, habis, children, ...rest }) {
  return (
    <motion.button
      type="button"
      aria-pressed={aktif}
      disabled={habis}
      {...rest}
      className={`h-fit w-fit ${habis ? "cursor-not-allowed grayscale" : ""}`}
      initial="rest"
      whileHover="hover"
      animate="rest"
    >
      <motion.div
        className={`relative overflow-hidden rounded-full border bg-white p-1 px-3`}
        variants={{
          rest: {
            borderColor: aktif ? "var(--color-side)" : "#999999",
          },
          hover: {
            borderColor: "var(--color-side)",
          },
        }}
        transition={{
          duration: 0.1,
        }}
      >
        <span
          className={`relative z-1 text-sm font-bold ${aktif ? "text-white" : "text-side"}`}
        >
          {children}
        </span>

        <div
          className={`absolute top-0 left-1/2 h-8 w-8 -translate-x-1/2 rounded-full bg-side transition ${aktif ? "scale-600" : "scale-0"}`}
        />
      </motion.div>
    </motion.button>
  );
}

// Langkah 1: pilih produk, ukuran kemasan, jumlah, lalu opsi pengiriman. Harga dan stok murni dari backend.
export default function LangkahProduk({
  produk,
  memuat,
  galat,
  onMuatUlang,
  varianMap,
  cart,
  onTambah,
  onHapus,
  metode,
  onMetode,
  onLanjut,
}) {
  const [pid, setPid] = useState(null);
  const [vid, setVid] = useState(null);
  const [jumlah, setJumlah] = useState(1);
  const [warnaAksi, setWarnaAksi] = useState("hijau");
  const [buyColorAct, setBuyColorAct] = useState("add");

  // Pilihan pengguna disimpan apa adanya; kalau tidak ada/kedaluwarsa, pakai produk & berat pertama yang masih ada stoknya.
  const produkAktif =
    produk.find((p) => p.id === pid) ??
    produk.find((p) => p.varian.some((v) => v.stok > 0)) ??
    produk[0];
  const daftarVarian = useMemo(
    () => [...(produkAktif?.varian ?? [])].sort((a, b) => a.berat - b.berat),
    [produkAktif],
  );
  const varianAktif =
    daftarVarian.find((v) => v.id === vid) ??
    daftarVarian.find((v) => v.stok > 0) ??
    daftarVarian[0];

  // Urutan sumber gambar: foto produk dari backend -> foto cadangan (Konten Halaman > Umum > Foto cadangan produk).
  const fotoCadangan = useKonten("umum").satu("produk_bawaan").gambar_url;
  const sumberGambar = daftarSumberGambar(
    urlMedia(produkAktif?.gambar_url),
    fotoCadangan,
  );
  const diKeranjang = cart.find((c) => c.id === varianAktif?.id)?.qty ?? 0;
  const sisa = varianAktif
    ? Math.max(0, Math.min(varianAktif.stok, MAKS_JUMLAH) - diKeranjang)
    : 0; // backend membatasi 1.000 per item
  const qty = Math.min(Math.max(jumlah, 1), Math.max(sisa, 1));
  const totalTersedia = varianAktif?.stok ?? 0;
  const jumlahKemasan = cart.reduce((s, c) => s + c.qty, 0);
  const subtotal = cart.reduce(
    (s, c) => s + c.qty * (varianMap[c.id]?.harga ?? 0),
    0,
  );
  const kirim = metode === "kirim";

  if (memuat) {
    return (
      <div
        className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_400px] xl:grid-cols-[minmax(0,1fr)_480px] 2xl:grid-cols-[minmax(0,1fr)_560px]"
        aria-busy="true"
      >
        <div className="h-105 animate-pulse rounded-sm bg-white/70" />
        <div className="h-105 animate-pulse rounded-sm bg-white/70" />
      </div>
    );
  }
  if (!produk.length) {
    return (
      <div className={`${kartu} mx-auto max-w-xl space-y-4 p-8 text-center`}>
        <PesanGalat>{galat}</PesanGalat>
        <p className="font-medium text-accentThrd">
          {galat
            ? "Daftar produk belum bisa dimuat."
            : "Belum ada produk yang dijual saat ini."}
        </p>
        <button
          type="button"
          onClick={onMuatUlang}
          className="rounded-full bg-primary px-6 py-3 text-sm font-bold text-white"
        >
          Muat ulang
        </button>
      </div>
    );
  }

  return (
    <div className="flex flex-col items-center justify-center gap-10 lg:flex-row lg:items-start">
      <div className="w-full space-y-10 select-none">
        <section className="relative h-fit w-full">
          <div
            className={`${kartu} relative z-1 overflow-hidden rounded-sm p-4`}
          >
            <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-4">
                <h2 className="rounded-lg bg-primary p-2 px-4 text-2xl font-bold text-white sm:text-3xl">
                  Pemilihan Produk
                </h2>
              </div>
              <span className="rounded-full border border-side bg-white p-1 px-3 text-[13px] font-bold text-side">
                {totalTersedia} kemasan tersedia
              </span>
            </div>

            <div className="flex flex-col gap-8 md:items-center xl:flex-row">
              <div className="flex w-full flex-col items-center space-y-4 xl:w-70">
                <GambarProdukPesan
                  key={`${produkAktif.id}-${sumberGambar.join("|")}`}
                  sumber={sumberGambar}
                  alt={
                    produkAktif.gambar_alt ||
                    `Beras organik ${produkAktif.nama}`
                  }
                />
                <div className="space-y-2 text-center xl:text-left">
                  <p className="text-3xl leading-tight font-bold text-quaternary sm:text-[34px]">
                    Beras Rejonik
                  </p>
                  <p className="text-base font-medium text-quaternary">
                    100% organik, langsung dari sawah Sumberejo
                  </p>
                  {produkAktif.deskripsi && (
                    <p className="text-sm leading-relaxed whitespace-pre-line text-quaternary">
                      {produkAktif.deskripsi}
                    </p>
                  )}
                </div>
              </div>

              <div className="min-w-0 flex-1 space-y-6">
                <div className="space-y-3">
                  <p className="text-base font-bold text-accentThrd">
                    Pilih produk
                  </p>
                  <div className="flex flex-wrap gap-3">
                    {produk.map((p) => (
                      <Pil
                        key={p.id}
                        aktif={p.id === produkAktif.id}
                        onClick={() => {
                          setPid(p.id);
                          setVid(null);
                          setJumlah(1);
                        }}
                      >
                        {p.nama}
                      </Pil>
                    ))}
                  </div>
                </div>

                <div className="space-y-3">
                  <p className="text-base font-bold text-accentThrd">
                    Pilih ukuran kemasan
                  </p>
                  {daftarVarian.length ? (
                    <div className="flex flex-wrap gap-3">
                      {daftarVarian.map((v) => (
                        <Pil
                          key={v.id}
                          aktif={v.id === varianAktif.id}
                          habis={v.stok <= 0}
                          onClick={() => {
                            setVid(v.id);
                            setJumlah(1);
                          }}
                          title={v.stok <= 0 ? "Stok habis" : `Stok ${v.stok}`}
                        >
                          {beratRingkas(v.berat)}
                        </Pil>
                      ))}
                    </div>
                  ) : (
                    <p className="text-sm font-medium text-[#ff0000]">
                      Belum ada kemasan untuk produk ini.
                    </p>
                  )}
                </div>

                <div className="flex flex-wrap items-end justify-between gap-4">
                  <div className="space-y-1.5">
                    <p className="text-base font-bold text-accentThrd">
                      Jumlah kemasan
                    </p>
                    <div className="flex items-center gap-2.5">
                      <motion.button
                        type="button"
                        aria-label="Kurangi jumlah"
                        disabled={qty <= 1}
                        onClick={() => {
                          setJumlah(qty - 1);
                          setWarnaAksi("merah");
                        }}
                        className="h-fit w-fit cursor-pointer"
                        initial="rest"
                        whileTap="tap"
                        animate="rest"
                      >
                        <motion.div
                          className={`rounded-full border p-1 px-3 ${qty <= 1 ? "grayscale" : ""}`}
                          variants={{
                            rest: {
                              backgroundColor: "#ffffff",
                              borderColor: "#ff0000",
                              color: "#ff0000",
                            },
                            tap: {
                              backgroundColor: "#ff0000",
                              color: "#ffffff",
                            },
                          }}
                          transition={{
                            duration: 0.1,
                          }}
                        >
                          <span className="font-black">−</span>
                        </motion.div>
                      </motion.button>

                      <motion.span
                        key={qty}
                        aria-live="polite"
                        className={`rounded-lg border p-1 px-4`}
                        initial={{
                          backgroundColor:
                            warnaAksi === "merah"
                              ? "#FF0000"
                              : "var(--color-side)",
                          color: "#ffffff",
                          borderColor:
                            warnaAksi === "merah"
                              ? "#FF0000"
                              : "var(--color-side)",
                          scale: 1.2,
                        }}
                        animate={{
                          backgroundColor: "#ffffff",
                          color: "var(--color-slate-600)",
                          borderColor: "var(--color-slate-700)",
                          scale: 1,
                        }}
                        transition={{
                          duration: 0.3,
                        }}
                      >
                        <span className="font-black">{qty}</span>
                      </motion.span>

                      <motion.button
                        type="button"
                        aria-label="Tambah jumlah"
                        disabled={qty >= sisa}
                        onClick={() => {
                          setJumlah(qty + 1);
                          setWarnaAksi("hijau");
                        }}
                        className="h-fit w-fit cursor-pointer"
                        initial="rest"
                        whileTap="tap"
                        animate="rest"
                      >
                        <motion.div
                          className={`rounded-full border p-1 px-3 ${qty >= sisa ? "grayscale" : ""}`}
                          variants={{
                            rest: {
                              backgroundColor: "#ffffff",
                              borderColor: "var(--color-side)",
                              color: "var(--color-side)",
                            },
                            tap: {
                              backgroundColor: "var(--color-side)",
                              color: "#ffffff",
                            },
                          }}
                          transition={{
                            duration: 0.1,
                          }}
                        >
                          <span className="font-black">+</span>
                        </motion.div>
                      </motion.button>
                    </div>
                  </div>

                  <div className="flex w-full flex-col space-y-2 sm:w-fit sm:items-end">
                    <div className="w-full text-center">
                      <p className="rounded-full bg-white p-1.5 px-3 text-2xl leading-[1.1] font-bold whitespace-nowrap text-primary outline-2 outline-primary sm:text-3xl">
                        {rpSpasi((varianAktif?.harga ?? 0) * qty)}
                      </p>
                    </div>

                    <motion.div
                      key={qty}
                      className="right-0 rounded-full bg-white p-1 px-4 text-center outline-2 sm:w-fit"
                      initial={{
                        color:
                          warnaAksi === "merah"
                            ? "#ff0000"
                            : "var(--color-side)",
                      }}
                      animate={{
                        color: "var(--color-slate-700)",
                      }}
                    >
                      <p className="text-xs font-semibold text-accentThrd">
                        {qty} kemasan ({beratLabel(varianAktif?.berat ?? 0)}) ·{" "}
                        <span className="text-primary">
                          {rp(varianAktif?.harga ?? 0)}
                        </span>
                      </p>
                    </motion.div>
                  </div>
                </div>

                <motion.button
                  type="button"
                  disabled={!varianAktif || sisa <= 0}
                  onClick={() => {
                    onTambah(varianAktif.id, qty);
                    setJumlah(1);
                    setBuyColorAct("add");
                  }}
                  className="w-full"
                  initial="rest"
                  whileHover="hover"
                  whileTap="tap"
                  animate="rest"
                >
                  <motion.div
                    className={`relative gap-3 overflow-hidden rounded-full border p-2 px-4 text-left ${sisa <= 0 ? "cursor-not-allowed opacity-70 grayscale" : ""}`}
                    variants={{
                      rest: {
                        color: "var(--color-side)",
                        borderColor: "var(--color-side)",
                        backgroundColor: "#ffffff",
                      },
                      tap: {
                        color: "#ffffff",
                        backgroundColor: "var(--color-side)",
                      },
                    }}
                    transition={{
                      duration: 0.05,
                    }}
                  >
                    <div className="relative z-1 flex items-center">
                      <span className="flex-1 font-medium">
                        {!varianAktif || varianAktif.stok <= 0
                          ? "Stok habis"
                          : sisa <= 0
                            ? "Semua stok sudah di keranjang"
                            : "Tambah ke keranjang"}
                      </span>
                      <Ikon nama="arrow-right" className="size-4.5" />
                    </div>
                  </motion.div>
                </motion.button>
              </div>
            </div>
          </div>

          <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
        </section>

        <section className="relative h-fit w-full">
          <div className={`${kartu} relative z-1 space-y-5 p-4`}>
            <h2 className="w-fit rounded-lg bg-primary p-2 px-3 text-2xl font-bold text-white sm:text-3xl">
              Opsi pengiriman
            </h2>
            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
              {[
                {
                  k: "ambil",
                  ikon: "map-pin",
                  judul: "Ambil di Alamat Kami",
                  info: "Gratis",
                  isi: "Ambil langsung di lokasi Sumberejo tanpa biaya tambahan.",
                },
                {
                  k: "kirim",
                  ikon: "truck",
                  judul: "Di kirim ke tempat",
                  info: "Berbayar",
                  isi: "Kirim ke alamat tujuan Anda dengan biaya pengiriman terpisah.",
                },
              ].map((o) => {
                const aktif = metode === o.k;
                return (
                  <motion.button
                    key={o.k}
                    type="button"
                    aria-pressed={aktif}
                    onClick={() => onMetode(o.k)}
                    className="relative flex flex-col gap-4 overflow-hidden rounded-md border-2 border-side bg-white p-6 text-left"
                    initial="rest"
                    animate={aktif ? "active" : "rest"}
                  >
                    <div className="relative z-1 h-fit w-fit">
                      <span className="flex items-center gap-3.5">
                        <span
                          className={`grid size-12 shrink-0 place-items-center rounded-full transition ${aktif ? "bg-white" : "bg-side"}`}
                        >
                          <Ikon
                            nama={o.ikon}
                            className={`size-6 transition ${aktif ? "text-side" : "text-white"}`}
                          />
                        </span>
                        <span className="flex-1 space-y-1">
                          <b
                            className={`block text-xl font-bold text-accentThrd transition sm:text-2xl ${aktif ? "text-white" : ""}`}
                          >
                            {o.judul}
                          </b>
                          <span
                            className={`block text-sm font-semibold transition ${aktif ? "text-white" : "text-side"}`}
                          >
                            {o.info}
                          </span>
                        </span>
                      </span>
                      <span
                        className={`text-sm leading-relaxed transition ${aktif ? "text-accentThrd" : "text-quaternary"}`}
                      >
                        {o.isi}
                      </span>
                    </div>

                    <motion.div
                      className="absolute top-0 left-0 h-full w-200 -skew-x-48 bg-side"
                      variants={{
                        rest: {
                          x: -920,
                          skewX: -48,
                        },
                        active: {
                          x: -150,
                        },
                      }}
                      transition={{
                        duration: 0.2,
                      }}
                    />
                  </motion.button>
                );
              })}
            </div>
          </div>

          <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
        </section>
        <PesanGalat>{galat}</PesanGalat>
      </div>

      <aside className="relative h-fit w-full lg:sticky lg:top-30 lg:max-w-120">
        <div className={`${kartu} relative z-2 overflow-hidden select-none`}>
          <div className="flex items-center justify-between p-4">
            <h2 className="rounded-lg bg-primary px-4 py-2 text-3xl font-bold text-white sm:text-2xl">
              Keranjang
            </h2>
            <motion.span
              key={jumlahKemasan}
              aria-label={`${jumlahKemasan} kemasan di keranjang`}
              className="rounded-lg border px-3 py-1 text-lg font-bold"
              initial={{
                scale: 1.15,
                backgroundColor:
                  buyColorAct === "delete"
                    ? "#ff0000"
                    : warnaAksi === "merah"
                      ? "#ff0000"
                      : "var(--color-side)",
                borderColor:
                  buyColorAct === "delete"
                    ? "#ff0000"
                    : warnaAksi === "merah"
                      ? "#ff0000"
                      : "var(--color-side)",
                color: "#ffffff",
              }}
              animate={{
                scale: 1,
                backgroundColor: "#ffffff",
                borderColor: "var(--color-primary)",
                color: "var(--color-primary)",
              }}
            >
              {jumlahKemasan}
            </motion.span>
          </div>

          <div className="space-y-4 p-4">
            {cart.length === 0 && (
              <p className="rounded-md border-2 border-primary bg-[#f3f5ee] p-3 text-center text-sm font-medium text-accentThrd">
                Keranjang masih kosong. Pilih produk dan ukuran kemasan, lalu
                tekan “Tambah ke keranjang”.
              </p>
            )}
            {cart.map((c) => {
              const v = varianMap[c.id];
              const maxStokVarian = v?.stok ?? 0;
              return (
                <div
                  key={c.id}
                  className="h-fit w-full space-y-2.5 overflow-hidden rounded-md border-2 border-primary bg-white"
                >
                  <div className="flex h-full items-center justify-between">
                    <div className="w-full p-3">
                      <div className="flex flex-col">
                        <p className="text-lg font-semibold text-accentThrd">
                          {v?.nama ?? "Produk"} · {beratLabel(v?.berat ?? 0)}
                        </p>

                        <p className="text-sm font-medium text-[#9d9d9d]">
                          {c.qty} kemasan x {rp(v?.harga ?? 0)}
                        </p>
                      </div>

                      <div className="mt-2 flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2.5">
                          <motion.button
                            type="button"
                            aria-label="Kurangi jumlah"
                            disabled={c.qty <= 1}
                            onClick={() => {
                              setWarnaAksi("merah");
                              if (c.qty > 1) {
                                onTambah(c.id, -1);
                              } else {
                                onHapus(c.id);
                              }
                            }}
                            className="h-fit w-fit cursor-pointer"
                            initial="rest"
                            whileTap="tap"
                            animate="rest"
                          >
                            <motion.div
                              className={`flex items-center justify-center rounded-full border px-2 ${c.qty <= 1 ? "grayscale" : ""}`}
                              variants={{
                                rest: {
                                  backgroundColor: "#ffffff",
                                  borderColor: "#ff0000",
                                  color: "#ff0000",
                                },
                                tap: {
                                  backgroundColor: "#ff0000",
                                  color: "#ffffff",
                                },
                              }}
                              transition={{
                                duration: 0.1,
                              }}
                            >
                              <span className="font-black">−</span>
                            </motion.div>
                          </motion.button>

                          <motion.span
                            key={c.qty}
                            aria-live="polite"
                            className={`rounded-lg border px-3`}
                            initial={{
                              backgroundColor:
                                warnaAksi === "merah"
                                  ? "#FF0000"
                                  : "var(--color-side)",
                              color: "#ffffff",
                              borderColor:
                                warnaAksi === "merah"
                                  ? "#FF0000"
                                  : "var(--color-side)",
                              scale: 1.2,
                            }}
                            animate={{
                              backgroundColor: "#ffffff",
                              color: "var(--color-slate-600)",
                              borderColor: "var(--color-slate-700)",
                              scale: 1,
                            }}
                            transition={{
                              duration: 0.3,
                            }}
                          >
                            <span className="font-black">{c.qty}</span>
                          </motion.span>

                          <motion.button
                            type="button"
                            aria-label="Tambah jumlah"
                            disabled={c.qty >= maxStokVarian}
                            onClick={() => {
                              setWarnaAksi("hijau");
                              if (c.qty < maxStokVarian) {
                                onTambah(c.id, 1);
                              }
                            }}
                            className="h-fit w-fit cursor-pointer"
                            initial="rest"
                            whileTap="tap"
                            animate="rest"
                          >
                            <motion.div
                              className={`flex items-center justify-center rounded-full border px-2 ${c.qty >= maxStokVarian ? "grayscale" : ""}`}
                              variants={{
                                rest: {
                                  backgroundColor: "#ffffff",
                                  borderColor: "var(--color-side)",
                                  color: "var(--color-side)",
                                },
                                tap: {
                                  backgroundColor: "var(--color-side)",
                                  color: "#ffffff",
                                },
                              }}
                              transition={{
                                duration: 0.1,
                              }}
                            >
                              <span className="font-black">+</span>
                            </motion.div>
                          </motion.button>
                        </div>
                        <p className="text-lg font-bold whitespace-nowrap text-primary">
                          {rp(c.qty * (v?.harga ?? 0))}
                        </p>
                      </div>
                    </div>

                    <motion.button
                      className="flex max-h-27 max-w-10 items-center justify-center"
                      type="button"
                      onClick={() => {
                        onHapus(c.id);
                        setBuyColorAct("delete");
                      }}
                      aria-label={`Hapus ${v?.nama ?? "produk"} ${beratLabel(v?.berat ?? 0)} dari keranjang`}
                    >
                      <motion.div
                        className="flex h-27 max-h-27 w-10 cursor-pointer items-center justify-center"
                        initial="rest"
                        whileHover="hover"
                        animate="rest"
                        variants={{
                          rest: {
                            color: "#FF0000",
                            backgroundColor: "#ff000057",
                          },
                          hover: {
                            color: "#ffffff",
                            backgroundColor: "#FF0000",
                          },
                        }}
                      >
                        <Ikon nama="trash" className="size-4.5" />
                      </motion.div>
                    </motion.button>
                  </div>
                </div>
              );
            })}

            <div className="text-md flex items-center justify-between gap-4 rounded-md border-2 border-primary bg-white p-3 sm:text-[22px]">
              <p className="text-lg font-semibold text-accentThrd">
                Subtotal produk
              </p>
              <p className="text-lg font-bold whitespace-nowrap text-primary">
                {rp(subtotal)}
              </p>
            </div>
            <div className="flex items-center justify-between gap-4 rounded-md border-2 border-primary bg-white p-3 text-lg sm:text-[22px]">
              <p className="text-lg font-semibold text-accentThrd">
                Pengiriman
              </p>
              <p className="text-lg font-bold text-primary">
                {kirim ? "Berbayar" : "Gratis"}
              </p>
            </div>

            <div className="mt-5">
              <div className="flex items-center gap-1 font-bold">
                <p className="w-fit rounded-t-md bg-primary p-1 px-3 text-center text-2xl text-white">
                  Total
                </p>

                {kirim && (
                  <p className="w-fit rounded-t-md bg-side p-1 px-3 text-center text-2xl text-white">
                    +Pengiriman
                  </p>
                )}
              </div>

              <div className="rounded-tr-md rounded-b-md border-2 border-primary bg-white p-4">
                <p className="text-right text-2xl font-bold whitespace-nowrap text-primary sm:text-3xl tracking-wide">
                  {rp(subtotal)}
                </p>
              </div>
            </div>

            <div className="space-y-3 pt-1">
              <motion.button
                type="button"
                disabled={!subtotal}
                onClick={onLanjut}
                className="h-fit w-full cursor-pointer disabled:cursor-not-allowed disabled:opacity-70 disabled:grayscale"
                initial="rest"
                whileHover="hover"
                whileTap="tap"
                animate="rest"
              >
                <motion.div
                  className="relative overflow-hidden rounded-full border bg-white p-2 px-4"
                  variants={{
                    rest: {
                      color: "var(--color-side)",
                      borderColor: "var(--color-side)",
                    },
                    hover: {
                      color: subtotal ? "#ffffff" : "var(--color-side)",
                    },
                    tap: {
                      color: "var(--color-side)",
                      scale: 0.95,
                      transition: {
                        duration: 0,
                      },
                    },
                  }}
                >
                  <span className="relative z-1 font-medium">
                    {kirim ? "Lanjut ke Alamat" : "Lanjut ke Konfirmasi"}
                  </span>

                  <motion.div
                    className="absolute top-0 left-1/2 h-10 w-10 -translate-x-1/2 rounded-full bg-side"
                    variants={{
                      rest: {
                        scale: 0,
                      },
                      hover: {
                        scale: subtotal ? 2 : 0,
                        width: subtotal ? 230 : 0,
                      },
                      tap: {
                        scale: 0,
                        width: 0,
                        transition: {
                          duration: 0.05,
                        },
                      },
                    }}
                    transition={{
                      duration: 0.1,
                    }}
                  />
                </motion.div>
              </motion.button>
              <p className="text-center text-sm font-medium text-accentThrd">
                Pembayaran dikonfirmasi manual lewat WhatsApp
              </p>
            </div>
          </div>
        </div>

        <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
      </aside>
    </div>
  );
}
