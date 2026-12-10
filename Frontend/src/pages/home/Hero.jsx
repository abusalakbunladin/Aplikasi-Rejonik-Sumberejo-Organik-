import { Fragment, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "motion/react";
import { animate, stagger } from "animejs";
import { useKonten } from "../../lib/konten.js";
import { api } from "../../lib/api.js";
import { bukaPesan } from "./bukaPesan.js";
import GambarProduk from "../components/GambarProduk.jsx";

// Hero //
export default function Hero() {
  const { satu } = useKonten("home");
  const heroRef = useRef(null);
  const [statistik, setStatistik] = useState(null);

  useEffect(() => {
    let masihAktif = true;

    api("/produk/statistik-beranda")
      .then((data) => {
        if (!masihAktif) return;
        setStatistik({
          karung_terjual: Number(data?.karung_terjual),
          stok_beras: Number(data?.stok_beras),
          petani_mitra: Number(data?.petani_mitra),
        });
      })
      .catch(() => {
        // Tetap tampilkan tanda belum tersedia bila backend belum dapat dihubungi.
        if (masihAktif) setStatistik(null);
      });

    return () => {
      masihAktif = false;
    };
  }, []);

  const angkaStatistik = (nilai) => {
    const angka = Number(nilai);
    return Number.isFinite(angka) ? angka.toLocaleString("id-ID") : "—";
  };

  const itemStatistik = [
    { label: "Karung Terjual", value: statistik?.karung_terjual },
    { label: "Stok Beras", value: statistik?.stok_beras },
    { label: "Petani Mitra", value: statistik?.petani_mitra },
  ];

  useEffect(() => {
    if (!heroRef.current) return;

    if (window.innerWidth < 1024) return;

    // Title //
    animate(heroRef.current.querySelector(".h-t-deco"), {
      scaleY: [0, 1],
      delay: 1100,
      duration: 500,
      ease: "outBounce",
    });

    animate(heroRef.current.querySelectorAll(".hero-title"), {
      translateX: [-700, 0],
      scaleX: [0.2, 0.8, 1],
      delay: stagger(650),
      duration: 1200,
      ease: "outElastic(1,1)",
    });

    animate(heroRef.current.querySelector(".h-main-deco"), {
      scaleY: [0, 1],
      scaleX: [2, 1],
      delay: 1000,
      duration: 650,
      ease: "outElastic(1,1)",
    });

    animate(heroRef.current.querySelectorAll(".h-t-deco2"), {
      scaleY: [0, 1],
      scaleX: [0, 1.2, 1],
      delay: 1300,
      duration: 700,
      ease: "outElastic(1.21,0.66)",
    });

    animate(heroRef.current.querySelector(".h-text"), {
      scaleY: [0, 1],
      delay: 1100,
      duration: 600,
      ease: "outElastic(1,1)",
    });

    animate(heroRef.current.querySelector(".order-btn"), {
      scaleY: [0, 1],
      scaleX: [1.2, 1],
      delay: 1500,
      duration: 600,
      ease: "outElastic(1,1)",
    });

    animate(heroRef.current.querySelector(".check-btn"), {
      scaleY: [0, 1],
      scaleX: [1.2, 1],
      delay: 1800,
      duration: 600,
      ease: "outElastic(1,1)",
    });
    // Title //

    // Achievment //
    animate(heroRef.current.querySelector(".acv-title"), {
      y: [-75, 0],
      scaleY: {
        from: 0,
        to: 1,
        delay: 1600,
      },
      scaleX: {
        from: 1.5,
        to: 1,
        delay: 1600,
      },
      delay: 1500,
      duration: 700,
      ease: "outElastic(1,1)",
    });

    animate(heroRef.current.querySelectorAll(".acv-deco"), {
      scaleY: [0, 1],
      delay: 1800,
      duration: 500,
      ease: "outBounce",
    });

    animate(heroRef.current.querySelector(".acv-content"), {
      scaleX: [0, 1],
      delay: 1700,
      duration: 700,
      ease: "outElastic(1.04,0.66)",
    });

    animate(heroRef.current.querySelectorAll(".acv-t-content"), {
      scale: {
        from: 0,
        to: 1,
        delay: stagger(300, { start: 1900 }),
      },
      duration: 700,
      ease: "outElastic(1.04,0.66)",
    });
    // Achievment //
  }, []);

  return (
    <div className="hero" ref={heroRef}>
      <section
        id="home"
        className="relative overflow-hidden bg-primary pt-90 pb-10 md:pb-30"
      >
        <div className="relative z-2 container mx-auto">
          <div className="w-full px-4">
            <div className="flex flex-col md:mt-35 lg:mt-40 lg:flex-row lg:items-end lg:justify-center lg:gap-10 xl:gap-30">
              <div className="mb-10 xl:mb-0">
                <div className="flex flex-col">
                  <div className="relative">
                    <div className="h-t-deco2 absolute top-0 -z-2 hidden h-60 w-40 -translate-x-30 -translate-y-20 scale-70 rounded-sm bg-white/20 xl:block xl:scale-100"></div>

                    <div className="mb-4 flex items-center gap-3">
                      <div className="h-t-deco h-13 w-1 rounded-lg bg-side lg:h-15 xl:h-20"></div>

                      <div className="flex flex-col overflow-hidden">
                        <h2 className="hero-title text-sm font-semibold text-side lg:text-lg">
                          {satu("hero").subjudul}
                        </h2>

                        <h1 className="hero-title inline-block text-3xl font-black text-white uppercase lg:text-4xl xl:text-5xl 2xl:text-6xl">
                          {satu("hero").judul}
                        </h1>
                      </div>
                    </div>

                    <div className="h-main-deco absolute top-0 -z-1 hidden -translate-x-30 -translate-y-14 scale-70 rounded-sm bg-side/30 lg:block lg:h-75 lg:w-170 xl:h-55 xl:w-150 xl:-translate-x-10 xl:-translate-y-10 xl:scale-100"></div>

                    <div className="h-t-deco2 absolute right-0 -z-2 hidden h-30 w-50 scale-70 rounded-sm bg-white/20 xl:block xl:scale-100"></div>
                  </div>

                  <p className="h-text mb-7 max-w-md text-xs font-medium text-white xl:text-base">
                    {satu("hero").deskripsi}
                  </p>
                </div>

                <div className="flex flex-col items-start gap-5 sm:flex-row sm:items-center">
                  <a href="/pesan" onClick={bukaPesan}>
                    <motion.button
                      className="order-btn relative min-h-11 cursor-pointer overflow-hidden rounded-full border bg-tertiary px-4 select-none"
                      initial="rest"
                      whileHover="hover"
                      whileTap="tap"
                      animate="rest"
                      variants={{
                        rest: {
                          color: "#4D2E00",
                          borderColor: "#4D2E00",
                        },
                        hover: {
                          color: "#FFFFFF",
                          borderColor: "#FFFFFF",
                        },
                        tap: {
                          color: "#4D2E00",
                          borderColor: "#4D2E00",
                        },
                      }}
                    >
                      <span>{satu("hero").data.tombol}</span>

                      <motion.div
                        className="absolute top-0 left-1/2 -z-1 h-10.5 w-10.5 -translate-x-1/2 rounded-full bg-side"
                        variants={{
                          rest: {
                            scale: 0,
                          },
                          hover: {
                            scale: 4.3,
                          },
                          tap: {
                            scale: 0,
                          },
                        }}
                        transition={{
                          duration: 0.1,
                        }}
                      />
                    </motion.button>
                  </a>

                  <Link to="/cek-pesanan" className="h-fit w-fit">
                    <motion.button
                      className="check-btn relative flex min-h-11 cursor-pointer items-center overflow-hidden rounded-full border bg-tertiary px-4 select-none"
                      initial="rest"
                      whileHover="hover"
                      whileTap="tap"
                      animate="rest"
                      variants={{
                        rest: {
                          color: "#4D2E00",
                          borderColor: "#4D2E00",
                        },
                        hover: {
                          color: "#FFFFFF",
                          borderColor: "#FFFFFF",
                        },
                        tap: {
                          color: "#4D2E00",
                          borderColor: "#4D2E00",
                        },
                      }}
                    >
                      <span className="relative z-1">
                        {satu("hero").data.tombol_cek || "Cek Pesanan"}
                      </span>

                      <motion.div
                        className="absolute top-0 left-1/2 h-10.5 w-10.5 -translate-x-1/2 rounded-full bg-side"
                        variants={{
                          rest: {
                            scale: 0,
                          },
                          hover: {
                            scale: 4.3,
                          },
                          tap: {
                            scale: 0,
                          },
                        }}
                        transition={{
                          duration: 0.1,
                        }}
                      />
                    </motion.button>
                  </Link>
                </div>
              </div>

              <div className="flex w-full min-w-0 flex-col gap-2 lg:max-w-100 lg:flex-none xl:max-w-xl">
                <div className="block items-center justify-end gap-2 xl:flex xl:flex-row">
                  <div className="acv-deco hidden h-13 w-1 rounded-sm bg-white/50 xl:block"></div>

                  <div className="acv-title rounded-sm bg-side/50 p-2 text-center font-bold text-white uppercase outline outline-white select-none sm:p-3 sm:text-2xl xl:p-4 xl:text-3xl xl:outline-0">
                    <p>{satu("hero").data.judul_pencapaian || "Pencapaian"}</p>
                  </div>

                  <div className="acv-deco hidden h-13 w-1 rounded-sm bg-white/50 xl:block"></div>
                </div>

                <div className="relative flex flex-col gap-0 select-none">
                  <div className="acv-content rounded-sm outline-white sm:bg-white/15 sm:p-2 sm:outline lg:bg-white/0 lg:p-0 lg:outline-0 xl:bg-white/15 xl:p-3 xl:px-4">
                    <div className="grid grid-cols-1 items-center gap-2 sm:grid-cols-[1fr_auto_1fr_auto_1fr] sm:gap-3 lg:grid-cols-1 xl:grid-cols-[1fr_auto_1fr_auto_1fr]">
                      {itemStatistik.map(({ label, value }, index) => (
                        <Fragment key={label}>
                          <div className="flex flex-col lg:hidden xl:block">
                            <p className="w-fit rounded-t-sm bg-side p-0.5 px-3 text-xs font-semibold text-white outline outline-side sm:hidden sm:text-sm xl:hidden">
                              {label}
                            </p>

                            <div className="flex flex-col rounded-sm rounded-tl-none bg-white/20 p-2 px-2 outline outline-white sm:items-center sm:justify-center sm:rounded-tl-sm sm:bg-white/0 sm:p-0 sm:outline-0 lg:max-w-100 lg:bg-white/20 xl:gap-1 xl:bg-white/0">
                              <p className="flex min-w-0 items-center px-1 py-1 text-center text-xl leading-none font-extrabold whitespace-nowrap text-white tabular-nums sm:min-h-15 sm:justify-center sm:text-2xl md:text-[1.75rem] lg:text-2xl xl:text-3xl">
                                {angkaStatistik(value)}
                              </p>

                              <p className="hidden w-fit rounded-full bg-side p-0.5 px-3 text-xs font-semibold text-white sm:block sm:text-sm xl:hidden">
                                {label}
                              </p>
                            </div>
                          </div>

                          <div className="hidden flex-col lg:flex xl:hidden">
                            <div className="relative overflow-hidden rounded-sm bg-white/20 outline outline-white">
                              <div className="p-3 px-4">
                                <p className="text-2xl font-extrabold text-white">
                                  {angkaStatistik(value)}
                                </p>
                              </div>

                              <div className="absolute top-0 right-0 rounded-bl-sm bg-side p-0.5 px-3">
                                <p className="text-sm font-bold text-white">
                                  {label}
                                </p>
                              </div>
                            </div>
                          </div>
                          {index < 2 && (
                            <span className="hidden h-13 w-1 rounded-full bg-white sm:block lg:hidden xl:block" />
                          )}
                        </Fragment>
                      ))}
                    </div>
                  </div>

                  <div className="grid grid-cols-1 gap-2 sm:-mt-2 sm:grid-cols-3 sm:gap-0">
                    {itemStatistik.map(({ label }) => (
                      <div
                        key={label}
                        className="acv-t-content hidden justify-center xl:flex"
                      >
                        <p className="w-fit max-w-full rounded-full bg-side p-1 px-3 text-center text-xs leading-tight font-semibold text-white sm:text-sm">
                          {label}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
        <GambarProduk
          src={satu("hero").gambar_url}
          alt={satu("hero").gambar_alt}
          width="600"
          className="absolute top-70 right-0 opacity-50 select-none sm:top-30 md:top-70 lg:top-15 xl:top-1/7 xl:right-30"
        />
      </section>
    </div>
  );
}
// Hero //
