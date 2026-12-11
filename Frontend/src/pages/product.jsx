import { useEffect, useRef, useState } from "react";
import { motion } from "motion/react";
import { animate, stagger } from "animejs";
import { Link } from "react-router-dom";
import Navbar from "./components/navbar.jsx";
import Footer from "./components/footer.jsx";
import Order from "./components/order-section.jsx";
import KatalogGeser from "./components/katalog-geser.jsx";
import { useKonten, useProduk, rupiah, latar } from "../lib/konten.js";
import { gulirKeElemenJikaPerlu } from "../lib/gulir.js";
import { useMedia } from "../lib/useMedia.js";

function GambarProduk({ src, cadangan, alt, className = "" }) {
  const [tahap, setTahap] = useState(0);
  const sumberUtama = src || cadangan || null;
  const adaCadanganBerbeda = Boolean(src && cadangan && src !== cadangan);
  const sumber =
    tahap === 0
      ? sumberUtama
      : tahap === 1 && adaCadanganBerbeda
        ? cadangan
        : null;
  const saatGagal = () => setTahap((sebelumnya) => Math.min(sebelumnya + 1, 2));

  if (!sumber) {
    return (
      <div
        className={`flex items-center justify-center bg-slate-100 px-4 text-center text-xs font-medium text-slate-500 ${className}`}
        role="img"
        aria-label={
          alt ? `Gambar ${alt} tidak tersedia` : "Gambar produk tidak tersedia"
        }
      >
        Gambar produk tidak tersedia
      </div>
    );
  }

  return (
    <img
      src={sumber}
      alt={alt || "Foto produk"}
      loading="lazy"
      decoding="async"
      width="640"
      height="400"
      onError={saatGagal}
      className={className}
    />
  );
}

export default function Product() {
  return (
    <div className="app">
      <Navbar />
      <Hero />
      <Guide />
      <Catalogue />
      <Nutrition />
      <Order />
      <Footer />
    </div>
  );
}

// Hero //
function Hero() {
  const { satu } = useKonten("produk");
  const heroRef = useRef(null);
  const sudahAnimasi = useRef(false);
  const layarLebar = useMedia("(min-width: 1024px)");

  useEffect(() => {
    if (!heroRef.current || !layarLebar || sudahAnimasi.current) return;
    sudahAnimasi.current = true;

    // Title //
    animate(heroRef.current.querySelector(".h-sertify"), {
      scaleX: [0, 1],
      delay: 300,
      duration: 600,
      ease: "outElastic(1,0.7)",
    });
    animate(heroRef.current.querySelectorAll(".t-main"), {
      x: [-500, 0],
      scaleX: [0.3, 0.9, 1],
      delay: stagger(300, { start: 600 }),
      duration: 1600,
      ease: "outElastic(1,0.67)",
    });
    animate(heroRef.current.querySelector(".t-deco"), {
      scaleY: [0, 1],
      delay: 2600,
      duration: 600,
      ease: "outBounce",
    });
    animate(heroRef.current.querySelector(".h-text"), {
      scaleY: [0, 1],
      delay: 1600,
      duration: 600,
      ease: "outElastic(1,1)",
    });
    animate(heroRef.current.querySelectorAll(".h-deco1"), {
      scaleY: [1.5, 1],
      scaleX: [0, 1],
      delay: stagger(300, { start: 1200 }),
      duration: 600,
      ease: "outElastic(1,0.47)",
    });
    animate(heroRef.current.querySelectorAll(".h-deco2"), {
      scaleY: [0, 1],
      scaleX: [2, 1],
      delay: stagger(300, { start: 2000 }),
      duration: 600,
      ease: "outElastic(1,0.47)",
    });

    animate(heroRef.current.querySelector(".see-pro"), {
      scaleY: [0, 1],
      scaleX: [2, 1],
      delay: 2400,
      duration: 600,
      ease: "outElastic(1,1)",
    });
    // Title //
  }, [layarLebar]);

  return (
    <div className="hero" ref={heroRef}>
      <section
        id="home"
        className="bg-primary bg-cover bg-center pt-90 pb-30"
        style={latar(satu("hero").gambar_url)}
      >
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="relative flex justify-start">
              <div className="relative z-2 flex flex-col">
                <div className="flex flex-col gap-5">
                  <div className="h-sertify w-fit rounded-full bg-white/20 p-0.5 px-3 outline-2 outline-white select-none">
                    <h3 className="text-xs font-medium text-white uppercase lg:text-sm">
                      {satu("hero").subjudul}
                    </h3>
                  </div>

                  <div className="flex flex-col gap-5">
                    <div className="flex items-center gap-2">
                      <div className="t-deco h-25 w-1 rounded-full bg-side md:h-30 lg:h-full" />

                      <div className="w-full max-w-2xl">
                        <div className="overflow-hidden text-2xl font-extrabold text-white md:text-4xl lg:text-5xl lg:leading-13">
                          <span className="t-main block">
                            {satu("hero").judul}
                          </span>
                          <span className="t-main block">
                            {satu("hero").data.baris2}
                          </span>
                          <span className="t-main block">
                            {satu("hero").data.baris3}
                          </span>
                        </div>
                      </div>
                    </div>

                    <div className="w-full max-w-lg">
                      <p className="h-text text-sm font-medium text-white">
                        {satu("hero").deskripsi}
                      </p>
                    </div>
                  </div>

                  <a
                    href="#katalog"
                    onClick={(e) => {
                      e.preventDefault();
                      gulirKeElemenJikaPerlu(
                        document.getElementById("katalog"),
                        { block: "start" },
                      );
                    }}
                  >
                    <motion.button
                      className="see-pro cursor-pointer rounded-full bg-side p-1 px-4 font-medium text-white select-none"
                      whileHover={{
                        scale: 1.1,
                      }}
                      whileTap={{
                        scaleY: 1.3,
                        scaleX: 0.9,
                      }}
                      transition={{
                        duration: 0.3,
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                      }}
                    >
                      {satu("hero").data.tombol}
                    </motion.button>
                  </a>
                </div>
              </div>

              <div className="h-deco1 absolute top-7 left-0 hidden h-70 w-150 -translate-x-10 rounded-sm bg-primary/50 lg:block" />
              <div className="h-deco2 absolute bottom-0 hidden h-40 w-60 -translate-x-5 translate-y-10 rounded-sm bg-tertiary/30 lg:block" />
              <div className="h-deco2 absolute top-0 left-1/4 hidden h-40 w-60 translate-x-5 -translate-y-10 rounded-sm bg-tertiary/30 lg:block" />
              <div className="h-deco1 absolute top-0 hidden h-20 w-60 -translate-x-5 -translate-y-7 rounded-sm bg-side/40 lg:block" />
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
// Hero //

// Guide //
function Guide() {
  const { satu } = useKonten("produk");
  const guideWrapper = "w-fit 2xl:w-fit h-fit relative";
  const guideCard =
    "mx-auto flex max-w-xl flex-col gap-5 rounded-sm bg-tertiary p-7 outline-2 outline-accentThrd 2xl:mx-0 2xl:bg-transparent 2xl:outline-0";

  return (
    <div className="guide">
      <section id="panduan" className="pt-36 pb-32">
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="mx-auto mb-20 flex flex-col items-center justify-center select-none">
              <div className="mb-3 flex items-center justify-center gap-3">
                <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                <h3 className="text-sm font-light text-side uppercase">
                  {satu("panduan_kepala").subjudul}
                </h3>
                <div className="h-0.5 w-5 rounded-lg bg-side"></div>
              </div>

              <div className="flex items-center justify-center gap-7">
                <div className="hidden items-center gap-3 lg:flex">
                  <div className="h-1 w-5 rounded-full bg-side" />
                  <div className="h-1 w-10 rounded-full bg-side" />
                  <div className="h-5 w-5 rounded-full bg-side" />
                </div>

                <h2 className="max-w-lg text-center text-3xl font-extrabold text-quaternary lg:max-w-xl lg:text-5xl">
                  {satu("panduan_kepala").judul}
                </h2>

                <div className="hidden items-center gap-3 lg:flex">
                  <div className="h-5 w-5 rounded-full bg-side" />
                  <div className="h-1 w-10 rounded-full bg-side" />
                  <div className="h-1 w-5 rounded-full bg-side" />
                </div>
              </div>

              <div className="mt-5 max-w-lg text-center text-xs lg:text-sm">
                <p className="text-primary">
                  {satu("panduan_kepala").deskripsi}
                </p>
              </div>
            </div>

            <div className="mt-20 flex flex-wrap items-center justify-center gap-7 2xl:flex-row 2xl:flex-nowrap 2xl:gap-1">
              <div className={`${guideWrapper}`}>
                <div className={`${guideCard}`}>
                  <div className="flex items-center gap-5">
                    <div className="flex h-10 w-10 items-center justify-center rounded-full bg-side select-none md:h-15 md:w-15">
                      <span className="text-2xl font-bold text-white">1</span>
                    </div>

                    <div className="flex max-w-lg flex-col select-none">
                      <div className="text-lg font-extrabold text-quaternary">
                        <h4>{satu("panduan").judul}</h4>
                      </div>

                      <div className="text-xs font-medium text-slate-500">
                        <p>{satu("panduan").subjudul}</p>
                      </div>
                    </div>
                  </div>

                  <div className="font-medium text-accentThrd select-none">
                    <p className="text-sm">{satu("panduan").deskripsi}</p>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary 2xl:hidden 2xl:translate-x-0 2xl:translate-y-0" />
              </div>

              <div className="hidden h-40 w-1 rounded-full bg-accentThrd 2xl:block" />

              <div className={`${guideWrapper}`}>
                <div className={`${guideCard}`}>
                  <div className="flex items-center gap-5">
                    <div className="flex h-10 w-10 items-center justify-center rounded-full bg-side select-none md:h-15 md:w-15">
                      <span className="text-2xl font-bold text-white">2</span>
                    </div>

                    <div className="flex max-w-lg flex-col select-none">
                      <div className="text-lg font-extrabold text-quaternary">
                        <h4>{satu("panduan", 1).judul}</h4>
                      </div>

                      <div className="text-xs font-medium text-slate-500">
                        <p>{satu("panduan", 1).subjudul}</p>
                      </div>
                    </div>
                  </div>

                  <div className="font-medium text-accentThrd select-none">
                    <p className="text-sm">{satu("panduan", 1).deskripsi}</p>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary 2xl:hidden 2xl:translate-x-0 2xl:translate-y-0" />
              </div>

              <div className="hidden h-40 w-1 rounded-full bg-accentThrd 2xl:block" />

              <div className={`${guideWrapper}`}>
                <div className={`${guideCard}`}>
                  <div className="flex items-center gap-5">
                    <div className="flex h-10 w-10 items-center justify-center rounded-full bg-side select-none md:h-15 md:w-15">
                      <span className="text-2xl font-bold text-white">3</span>
                    </div>

                    <div className="flex max-w-lg flex-col select-none">
                      <div className="text-lg font-extrabold text-quaternary">
                        <h4>{satu("panduan", 2).judul}</h4>
                      </div>

                      <div className="text-xs font-medium text-slate-500">
                        <p>{satu("panduan", 2).subjudul}</p>
                      </div>
                    </div>
                  </div>

                  <div className="font-medium text-accentThrd select-none">
                    <p className="text-sm">{satu("panduan", 2).deskripsi}</p>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary 2xl:hidden 2xl:translate-x-0 2xl:translate-y-0" />
              </div>

              <div className="hidden h-40 w-1 rounded-full bg-accentThrd 2xl:block" />

              <div className={`${guideWrapper}`}>
                <div className={`${guideCard}`}>
                  <div className="flex items-center gap-5">
                    <div className="flex h-10 w-10 items-center justify-center rounded-full bg-side select-none md:h-15 md:w-15">
                      <span className="text-2xl font-bold text-white">4</span>
                    </div>

                    <div className="flex max-w-lg flex-col select-none">
                      <div className="text-lg font-extrabold text-quaternary">
                        <h4>{satu("panduan", 3).judul}</h4>
                      </div>

                      <div className="text-xs font-medium text-slate-500">
                        <p>{satu("panduan", 3).subjudul}</p>
                      </div>
                    </div>
                  </div>

                  <div className="font-medium text-accentThrd select-none">
                    <p className="text-sm">{satu("panduan", 3).deskripsi}</p>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary 2xl:hidden 2xl:translate-x-0 2xl:translate-y-0" />
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
// Guide //

// Catalogue //
function Catalogue() {
  const { satu } = useKonten("produk");
  const produk = useProduk();
  const fotoCadangan = satu("produk_bawaan", 0, "umum").gambar_url;
  const kat = satu("katalog").data;
  // Nama produk dan label "Organik" memakai satu warna tema (hijau tua = primary) di semua kartu,
  // supaya tampilan konsisten dan produk baru dari admin otomatis ikut seragam.
  const warnaStatus = {
    tersedia: "bg-side",
    terbatas: "bg-red-500",
    habis: "bg-slate-500",
  };
  const labelStatus = {
    tersedia: kat.tersedia,
    terbatas: kat.terbatas,
    habis: kat.habis,
  };
  return (
    <div className="catalogue">
      <section id="katalog" className="scroll-mt-28 pt-36 pb-36">
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="mx-auto mb-20 flex flex-col items-center justify-center select-none">
              <div className="mb-3 flex items-center justify-center gap-3">
                <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                <h3 className="text-sm font-light text-side uppercase">
                  {satu("katalog").subjudul}
                </h3>
                <div className="h-0.5 w-5 rounded-lg bg-side"></div>
              </div>

              <div className="flex items-center justify-center gap-7">
                <div className="hidden items-center gap-3 lg:flex">
                  <div className="h-1 w-5 rounded-full bg-side" />
                  <div className="h-1 w-10 rounded-full bg-side" />
                  <div className="h-5 w-5 rounded-full bg-side" />
                </div>

                <h2 className="max-w-lg text-center text-3xl font-extrabold text-quaternary lg:max-w-xl lg:text-5xl">
                  {satu("katalog").judul}
                </h2>

                <div className="hidden items-center gap-3 lg:flex">
                  <div className="h-5 w-5 rounded-full bg-side" />
                  <div className="h-1 w-10 rounded-full bg-side" />
                  <div className="h-1 w-5 rounded-full bg-side" />
                </div>
              </div>

              <div className="mt-5 max-w-lg text-center text-xs lg:text-sm">
                <p className="text-primary">{satu("katalog").deskripsi}</p>
              </div>
            </div>

            {/* Carousel horizontal (lihat components/katalog-geser.jsx): geser otomatis tanpa pengulangan, bisa di-drag/swipe.
                Semua kartu sama besar: tinggi kartu disamakan (items-stretch), nama dapat membungkus utuh, dan harga
                + tombol Pesan selalu menempel di dasar kartu, apa pun panjang namanya. */}
            {produk.length > 0 ? (
              <KatalogGeser
                jumlah={produk.length}
                label={satu("katalog").judul}
              >
                {produk.map((p) => {
                  return (
                    <div key={p.id} className="relative h-fit w-fit max-w-xs">
                      <div className="h-full w-80 rounded-sm border-2 border-accentThrd bg-tertiary p-4">
                        <div className="flex flex-1 flex-col items-center gap-5">
                          <div className="relative aspect-16/10 w-full overflow-hidden rounded-sm bg-slate-100 outline-2 outline-accentThrd">
                            <GambarProduk
                              key={`${p.id}-${p.gambar_url || ""}-${fotoCadangan || ""}`}
                              src={p.gambar_url}
                              cadangan={fotoCadangan}
                              alt={p.gambar_alt || p.nama}
                              className="absolute inset-0 h-full w-full object-cover"
                            />
                            <div className="absolute m-2 flex items-center gap-2 select-none">
                              <div className="flex items-center rounded-full bg-primary p-1 px-3">
                                <span className="text-xs font-medium text-white">
                                  {satu("katalog").data.lencana}
                                </span>
                              </div>

                              <div
                                className={`flex items-center rounded-full p-1 px-3 ${warnaStatus[p.status]}`}
                              >
                                <span className="text-xs font-medium text-white">
                                  {labelStatus[p.status]}
                                </span>
                              </div>
                            </div>
                          </div>

                          <div className="flex w-full flex-1 flex-col items-start gap-2 select-none">
                            <div className="w-full space-y-2">
                              <h3
                                title={p.nama}
                                className="wrap-break-words w-full text-lg leading-7 font-bold text-primary"
                              >
                                {p.nama}
                              </h3>
                            </div>

                            <div className="mt-auto flex w-full flex-row items-end justify-between gap-3">
                              <div className="min-w-0 text-lg font-bold text-accentThrd">
                                <span className="mb-1 block text-xs font-medium text-quaternary">
                                  {p.berat != null
                                    ? `Harga kemasan ${p.labelBerat}`
                                    : "Harga kemasan"}
                                </span>
                                <span>
                                  {p.harga != null
                                    ? rupiah(p.harga, "Rp. ")
                                    : p.pesanHarga ||
                                      (p.punyaVarian
                                        ? "Harga varian belum tersedia"
                                        : "Varian belum tersedia")}
                                </span>
                              </div>

                              <Link
                                to="/pesan"
                                className="group block shrink-0 rounded-full focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                                draggable={false}
                              >
                                <motion.div
                                  initial="rest"
                                  whileHover="hover"
                                  animate="rest"
                                  whileTap="tap"
                                  variants={{
                                    rest: {
                                      backgroundColor: "#ffffff",
                                      borderColor: "var(--color-accentThrd)",
                                    },
                                    tap: {
                                      backgroundColor: "var(--color-side)",
                                      borderColor: "var(--color-side)",
                                    },
                                  }}
                                  className="relative flex items-center justify-center overflow-hidden rounded-full border p-2 px-5 font-medium select-none"
                                >
                                  <motion.span
                                    variants={{
                                      rest: {
                                        color: "var(--color-accentThrd)",
                                      },
                                      hover: { color: "#ffffff" },
                                      tap: { color: "#ffffff" },
                                    }}
                                    className="relative z-1"
                                  >
                                    {satu("katalog").data.tombol_pesan}
                                  </motion.span>
                                  <motion.div
                                    variants={{
                                      rest: {
                                        scale: 0,
                                      },
                                      hover: {
                                        scale: 2.4,
                                      },
                                      tap: {
                                        scale: 0,
                                      },
                                    }}
                                    transition={{
                                      duration: 0.1,
                                    }}
                                    className="absolute h-10 w-10 rounded-full bg-accentThrd"
                                  />
                                </motion.div>
                              </Link>
                            </div>
                          </div>
                        </div>
                      </div>

                      <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
                    </div>
                  );
                })}
              </KatalogGeser>
            ) : (
              <p className="text-center font-medium text-quaternary">
                {satu("katalog").data.kosong}
              </p>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
// Catalogue //

// Nutrition Table //
function Nutrition() {
  const { satu, daftar } = useKonten("produk");
  return (
    <div className="nutrition">
      <section id="nutrisi" className="pt-36 pb-32">
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="mx-auto mb-20 flex flex-col items-center justify-center select-none">
              <div className="mb-3 flex items-center justify-center gap-3">
                <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                <h3 className="text-sm font-light text-side uppercase">
                  {satu("nutrisi_kepala").subjudul}
                </h3>
                <div className="h-0.5 w-5 rounded-lg bg-side"></div>
              </div>

              <div className="flex items-center justify-center gap-7">
                <div className="hidden items-center gap-3 lg:flex">
                  <div className="h-1 w-5 rounded-full bg-side" />
                  <div className="h-1 w-10 rounded-full bg-side" />
                  <div className="h-5 w-5 rounded-full bg-side" />
                </div>

                <h2 className="max-w-lg text-center text-3xl font-extrabold text-quaternary lg:max-w-xl lg:text-5xl">
                  {satu("nutrisi_kepala").judul}
                </h2>

                <div className="hidden items-center gap-3 lg:flex">
                  <div className="h-5 w-5 rounded-full bg-side" />
                  <div className="h-1 w-10 rounded-full bg-side" />
                  <div className="h-1 w-5 rounded-full bg-side" />
                </div>
              </div>

              <div className="mt-5 max-w-lg text-center text-xs lg:text-sm">
                <p className="text-primary">
                  {satu("nutrisi_kepala").deskripsi}
                </p>
              </div>
            </div>

            <div className="relative mx-auto h-fit">
              <div className="overflow-x-auto rounded-sm outline-2 outline-accentThrd lg:translate-x-3 lg:-translate-y-3">
                <table className="mx-auto min-w-175 table-fixed overflow-hidden bg-tertiary">
                  <thead className="bg-side text-xl font-bold text-white select-none">
                    <tr className="t-contain">
                      <th className="t-hnd">
                        {satu("nutrisi_kepala").data.kolom_varian}
                      </th>
                      <th className="t-hnd">
                        {satu("nutrisi_kepala").data.kolom_kalori}
                      </th>
                      <th className="t-hnd">
                        {satu("nutrisi_kepala").data.kolom_serat}
                      </th>
                      <th className="t-hnd">
                        {satu("nutrisi_kepala").data.kolom_gi}
                      </th>
                      <th className="t-hnd">
                        {satu("nutrisi_kepala").data.kolom_saran}
                      </th>
                      <th className="t-hnd">
                        {satu("nutrisi_kepala").data.kolom_manfaat}
                      </th>
                    </tr>
                  </thead>

                  <tbody className="font-medium text-quaternary">
                    {daftar("nutrisi").map((n) => (
                      <tr key={n.id} className="t-contain">
                        <td className="t-hnd t-content">{n.judul}</td>
                        <td className="t-hnd t-content">{n.data.kalori}</td>
                        <td className="t-hnd t-content">{n.data.serat}</td>
                        <td
                          className={`t-hnd t-content font-bold ${/rendah/i.test(n.data.gi || "") ? "text-primary" : "text-accentThrd"}`}
                        >
                          {n.data.gi}
                        </td>
                        <td className="t-hnd t-content">{n.data.saran}</td>
                        <td className="t-hnd t-content">{n.data.manfaat}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
// Nutrition Table //
