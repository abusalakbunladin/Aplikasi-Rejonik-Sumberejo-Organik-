import { useEffect, useRef, useState } from "react";
import { motion } from "motion/react";
import GambarKonten from "./components/GambarKonten.jsx";
import { animate } from "animejs";
import Navbar from "./components/navbar.jsx";
import Footer from "./components/footer.jsx";
import Order from "./components/order-section.jsx";
import { useKonten, latar } from "../lib/konten.js";
import { useMedia } from "../lib/useMedia.js";
import { pilihanUnduhanSertifikat, labelJenisDokumen } from "../lib/dokumen.js";
import { formatUkuranMedia } from "../admin/components/mediaUtils.js";
import { gulirKeElemenJikaPerlu } from "../lib/gulir.js";
import { potongTeks } from "../lib/teks.js";

export default function Certificate() {
  return (
    <div className="app">
      <Navbar />
      <Hero />
      <Title />
      <Rpath />
      <Why />
      <Content />
      <Order />
      <Footer />
    </div>
  );
}

// Hero //
function Hero() {
  const { satu } = useKonten("sertifikasi");
  const heroRef = useRef(null);
  const sudahAnimasi = useRef(false);
  const layarLebar = useMedia("(min-width: 1024px)");

  useEffect(() => {
    if (!heroRef.current || !layarLebar || sudahAnimasi.current) return;
    sudahAnimasi.current = true;

    animate(heroRef.current.querySelector(".h-t-bg"), {
      x: [-900, 0],
      skewX: -20,
      delay: 500,
      duration: 900,
      ease: "outElastic(1,1)",
    });

    animate(heroRef.current.querySelector(".h-title"), {
      x: [-750, 0],
      scaleX: [0.4, 0.8, 1],
      delay: 1500,
      duration: 800,
      ease: "outElastic(1,1)",

      onComplete: () => {
        animate(heroRef.current.querySelector(".h-t-aper"), {
          scaleX: [1, 0],
          duration: 500,
          ease: "inOutElastic(1,0.77)",
        });
      },
    });

    animate(heroRef.current.querySelector(".h-t-deco"), {
      scaleY: [0, 1],
      delay: 2800,
      duration: 600,
      ease: "outBounce",
    });

    animate(heroRef.current.querySelector(".h-t-scd"), {
      scaleX: [0, 1],
      delay: 2000,
      duration: 600,
      ease: "outElastic(0.85,0.7)",
    });

    animate(heroRef.current.querySelector(".h-t-l"), {
      scaleX: [0, 1],
      delay: 2300,
      duration: 600,
      ease: "outElastic(1,1)",
    });

    animate(heroRef.current.querySelector(".h-t-p"), {
      x: [-700, 0],
      delay: 2900,
      duration: 700,
      ease: "outElastic(1,0.76)",
    });
  }, [layarLebar]);

  return (
    <div className="hero relative h-fit" ref={heroRef}>
      <div className="h-t-bg absolute h-full w-1/2 -translate-x-50 scale-x-150 -skew-x-20 bg-white/40 lg:skew-x-0" />

      <section
        id="hero"
        className="bg-cover bg-center pt-90 pb-40"
        style={latar(satu("hero").gambar_url)}
      >
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="relative z-1 flex">
              <div className="flex flex-col justify-center gap-4">
                <div className="h-t-scd w-fit rounded-full bg-tertiary/40 p-0.5 px-3 outline-2 outline-accentThrd select-none">
                  <h1 className="font-semibold text-accentThrd">
                    {satu("hero").subjudul}
                  </h1>
                </div>

                <div className="flex flex-col justify-center gap-5">
                  <div className="flex items-center gap-2">
                    <div className="h-t-deco h-12 w-1 rounded-full bg-side" />

                    <span className="h-title relative h-fit w-fit text-5xl font-extrabold text-quaternary xl:text-6xl">
                      {satu("hero").judul}
                      <div className="h-t-aper absolute top-0 hidden h-full w-full rounded-sm bg-side lg:block" />
                    </span>
                  </div>

                  <div className="h-t-l h-1 w-1/2 rounded-full bg-primary/50" />

                  <div className="max-w-lg">
                    <p className="h-t-p font-medium text-white lg:text-slate-500">
                      {satu("hero").deskripsi}
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
// Hero //

// Title //
function Title() {
  const { satu } = useKonten("sertifikasi");
  return (
    <div className="title">
      <section id="title" className="py-10">
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="flex h-fit flex-col items-center justify-center gap-10 text-center lg:flex-row lg:justify-between lg:text-start">
              <div className="flex flex-col items-center justify-center gap-2 lg:items-start lg:justify-start">
                <div className="flex items-center gap-2 select-none">
                  <div className="h-2 w-2 rounded-full bg-side lg:h-1" />

                  <h3 className="text-side uppercase">
                    {satu("pengantar").subjudul}
                  </h3>

                  <div className="h-2 w-2 rounded-full bg-side lg:h-1" />
                </div>

                <div className="select-none">
                  <h2 className="text-3xl font-extrabold text-quaternary">
                    {satu("pengantar").judul}
                  </h2>
                </div>
              </div>

              <div className="hidden h-15 w-1 rounded-full bg-side lg:block" />

              <div className="max-w-md text-xs select-none lg:max-w-xl">
                <p className="font-medium text-primary">
                  {satu("pengantar").deskripsi}
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
// Title //

// R.Path //
function Rpath() {
  const { satu } = useKonten("sertifikasi");
  return (
    <div className="rpath">
      <section id="rpath" className="pt-36 pb-30">
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="mx-auto mb-20 flex flex-col items-center justify-center select-none">
              <div className="flex flex-col items-center justify-center gap-2">
                <div className="mb-3 flex items-center justify-center gap-3">
                  <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                  <h3 className="text-sm font-light text-side uppercase">
                    {satu("alur_kepala").subjudul}
                  </h3>
                  <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                </div>

                <div className="flex gap-7">
                  <div className="hidden items-center gap-3 lg:flex">
                    <div className="h-1 w-5 rounded-full bg-side" />
                    <div className="h-1 w-10 rounded-full bg-side" />
                    <div className="h-5 w-5 rounded-full bg-side" />
                  </div>

                  <h2 className="max-w-lg text-center text-3xl font-extrabold text-quaternary lg:max-w-xl lg:text-4xl">
                    {satu("alur_kepala").judul}
                  </h2>

                  <div className="hidden items-center gap-3 lg:flex">
                    <div className="h-5 w-5 rounded-full bg-side" />
                    <div className="h-1 w-10 rounded-full bg-side" />
                    <div className="h-1 w-5 rounded-full bg-side" />
                  </div>
                </div>
              </div>

              <div className="mt-5 max-w-lg text-center text-xs lg:text-sm">
                <p className="text-primary">{satu("alur_kepala").deskripsi}</p>
              </div>
            </div>

            <div className="flex flex-col items-center justify-center gap-7 lg:flex-row lg:gap-0">
              <div className="relative h-fit w-fit">
                <div className="flex h-50 w-full max-w-xs flex-col items-start justify-center gap-4 rounded-sm bg-tertiary p-4 outline-2 outline-accentThrd lg:h-auto lg:translate-x-0 lg:translate-y-0 lg:items-center lg:bg-transparent lg:outline-0">
                  <div className="flex flex-row items-center justify-center gap-5 select-none lg:flex-col lg:gap-2">
                    <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side select-none">
                      <span className="text-3xl font-bold text-white">1</span>
                    </div>

                    <h4 className="text-lg font-extrabold text-accentThrd">
                      {satu("alur").judul}
                    </h4>
                  </div>

                  <div className="max-w-md select-none lg:text-center">
                    <p className="text-sm font-medium text-quaternary">
                      {satu("alur").deskripsi}
                    </p>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary lg:hidden" />
              </div>

              <div className="relative h-fit w-fit">
                <div className="flex h-50 w-full max-w-xs flex-col items-start justify-center gap-4 rounded-sm bg-tertiary p-4 outline-2 outline-accentThrd lg:h-auto lg:translate-x-0 lg:translate-y-0 lg:items-center lg:bg-transparent lg:outline-0">
                  <div className="flex flex-row items-center justify-center gap-5 select-none lg:flex-col lg:gap-2">
                    <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side select-none">
                      <span className="text-3xl font-bold text-white">2</span>
                    </div>

                    <h4 className="text-lg font-extrabold text-accentThrd">
                      {satu("alur", 1).judul}
                    </h4>
                  </div>

                  <div className="max-w-md select-none lg:text-center">
                    <p className="text-sm font-medium text-quaternary">
                      {satu("alur", 1).deskripsi}
                    </p>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary lg:hidden" />
              </div>

              <div className="relative h-fit w-fit">
                <div className="flex h-50 w-full max-w-xs flex-col items-start justify-center gap-4 rounded-sm bg-tertiary p-4 outline-2 outline-accentThrd lg:h-auto lg:translate-x-0 lg:translate-y-0 lg:items-center lg:bg-transparent lg:outline-0">
                  <div className="flex flex-row items-center justify-center gap-5 select-none lg:flex-col lg:gap-2">
                    <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side select-none">
                      <span className="text-3xl font-bold text-white">3</span>
                    </div>

                    <h4 className="text-lg font-extrabold text-accentThrd">
                      {satu("alur", 2).judul}
                    </h4>
                  </div>

                  <div className="max-w-md select-none lg:text-center">
                    <p className="text-sm font-medium text-quaternary">
                      {satu("alur", 2).deskripsi}
                    </p>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary lg:hidden" />
              </div>

              <div className="relative h-fit w-fit">
                <div className="flex h-50 w-full max-w-xs flex-col items-start justify-center gap-4 rounded-sm bg-tertiary p-4 outline-2 outline-accentThrd lg:h-auto lg:translate-x-0 lg:translate-y-0 lg:items-center lg:bg-transparent lg:outline-0">
                  <div className="flex flex-row items-center justify-center gap-5 select-none lg:flex-col lg:gap-2">
                    <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side select-none">
                      <span className="text-3xl font-bold text-white">4</span>
                    </div>

                    <h4 className="text-lg font-extrabold text-accentThrd">
                      {satu("alur", 3).judul}
                    </h4>
                  </div>

                  <div className="max-w-md select-none lg:text-center">
                    <p className="text-sm font-medium text-quaternary">
                      {satu("alur", 3).deskripsi}
                    </p>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary lg:hidden" />
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
// R.Path //

// Why //
function Why() {
  const { satu } = useKonten("sertifikasi");
  return (
    <div className="why">
      <section id="mengapa" className="pt-36 pb-32">
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="mx-auto mb-20 flex flex-col items-center justify-center select-none">
              <div className="flex flex-col items-center justify-center gap-2">
                <div className="mb-3 flex items-center justify-center gap-3">
                  <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                  <h3 className="text-sm font-light text-side uppercase">
                    {satu("alasan_kepala").subjudul}
                  </h3>
                  <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                </div>

                <div className="flex gap-7">
                  <div className="hidden items-center gap-3 lg:flex">
                    <div className="h-1 w-5 rounded-full bg-side" />
                    <div className="h-1 w-10 rounded-full bg-side" />
                    <div className="h-5 w-5 rounded-full bg-side" />
                  </div>

                  <h2 className="max-w-lg text-center text-3xl font-extrabold text-quaternary lg:max-w-xl lg:text-4xl">
                    {satu("alasan_kepala").judul}
                  </h2>

                  <div className="hidden items-center gap-3 lg:flex">
                    <div className="h-5 w-5 rounded-full bg-side" />
                    <div className="h-1 w-10 rounded-full bg-side" />
                    <div className="h-1 w-5 rounded-full bg-side" />
                  </div>
                </div>
              </div>

              <div className="mt-5 max-w-lg text-center text-xs lg:text-sm">
                <p className="text-primary">
                  {satu("alasan_kepala").deskripsi}
                </p>
              </div>
            </div>

            <div className="flex flex-col items-stretch justify-center gap-7 lg:flex-row">
              <div className="relative h-fit w-full max-w-xs">
                <div className="min-h-60 w-full rounded-sm border-2 border-accentThrd bg-tertiary p-5 select-none">
                  <div className="flex flex-col items-center justify-center gap-7">
                    <div className="flex flex-col items-center justify-center gap-5">
                      <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side">
                        <svg
                          width="100"
                          height="100"
                          viewBox="0 0 100 100"
                          xmlns="http://www.w3.org/2000/svg"
                        >
                          <path
                            d="M30 52 L45 67 L72 35"
                            stroke="white"
                            strokeWidth="8"
                            fill="none"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                          />
                        </svg>
                      </div>

                      <h4 className="min-h-6 w-full text-center font-extrabold text-accentThrd">
                        {satu("alasan").judul}
                      </h4>
                    </div>

                    <div className="min-h-12 w-full max-w-xs text-center font-medium">
                      <p className="break-words text-sm text-quaternary">
                        {satu("alasan").deskripsi}
                      </p>
                    </div>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </div>

              <div className="relative h-fit w-full max-w-xs">
                <div className="min-h-60 w-full rounded-sm border-2 border-accentThrd bg-tertiary p-5 select-none">
                  <div className="flex flex-col items-center justify-center gap-7">
                    <div className="flex flex-col items-center justify-center gap-5">
                      <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side">
                        <svg
                          width="100"
                          height="100"
                          viewBox="0 0 100 100"
                          xmlns="http://www.w3.org/2000/svg"
                        >
                          <path
                            d="M30 52 L45 67 L72 35"
                            stroke="white"
                            strokeWidth="8"
                            fill="none"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                          />
                        </svg>
                      </div>

                      <h4 className="min-h-6 w-full text-center font-extrabold text-accentThrd">
                        {satu("alasan", 1).judul}
                      </h4>
                    </div>

                    <div className="min-h-12 w-full max-w-xs text-center font-medium">
                      <p className="break-words text-sm text-quaternary">
                        {satu("alasan", 1).deskripsi}
                      </p>
                    </div>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </div>

              <div className="relative h-fit w-full max-w-xs">
                <div className="min-h-60 w-full rounded-sm border-2 border-accentThrd bg-tertiary p-5 select-none">
                  <div className="flex flex-col items-center justify-center gap-7">
                    <div className="flex flex-col items-center justify-center gap-5">
                      <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side">
                        <svg
                          width="100"
                          height="100"
                          viewBox="0 0 100 100"
                          xmlns="http://www.w3.org/2000/svg"
                        >
                          <path
                            d="M30 52 L45 67 L72 35"
                            stroke="white"
                            strokeWidth="8"
                            fill="none"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                          />
                        </svg>
                      </div>

                      <h4 className="min-h-6 w-full text-center font-extrabold text-accentThrd">
                        {satu("alasan", 2).judul}
                      </h4>
                    </div>

                    <div className="min-h-12 w-full max-w-xs text-center font-medium">
                      <p className="break-words text-sm text-quaternary">
                        {satu("alasan", 2).deskripsi}
                      </p>
                    </div>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
// Why //

// Certificate //
function Content() {
  const { satu, daftar } = useKonten("sertifikasi");
  const certificatesData = daftar("sertifikat").slice(0, 4).map((k) => ({
    id: k.id,
    title: potongTeks(k.judul, 40),
    icon: k.gambar_url,
    description: potongTeks(k.deskripsi, 80),
    noCert: k.data.no_sertifikat,
    expired: k.data.berlaku_hingga,
    lembaga: k.data.lembaga,
    kategori: k.data.kategori,
    status: k.data.status,
    image: k.gambar2_url,
    ...pilihanUnduhanSertifikat(k),
    fileNama: k.dokumen_nama || "",
    fileJenis: labelJenisDokumen(k.dokumen_mime),
    fileUkuran: formatUkuranMedia(k.dokumen_ukuran),
  }));

  const [dipilihId, setDipilihId] = useState(null);
  const detailJudulRef = useRef(null);
  const selectedCert =
    certificatesData.find((c) => c.id === dipilihId) ?? certificatesData[0];

  const handleSelectedCert = (cert) => {
    setDipilihId(cert.id);

    const detailSection = document.getElementById("detail-sertifikat");
    if (!detailSection?.getClientRects().length) return;
    gulirKeElemenJikaPerlu(detailSection, { block: "start" });
    detailJudulRef.current?.focus({ preventScroll: true });
  };

  if (!selectedCert) {
    return (
      <div className="certificate">
        <section id="sertifikat" className="pt-36 pb-32">
          <p className="text-center font-medium text-quaternary">
            {satu("daftar_kepala").judul}
          </p>
        </section>
      </div>
    );
  }

  return (
    <div className="certificate">
      <section id="sertifikat" className="pt-36 pb-32">
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="mx-auto mb-20 flex flex-col items-center justify-center select-none">
              <div className="flex flex-col items-center justify-center gap-2">
                <div className="mb-3 flex items-center justify-center gap-3">
                  <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                  <h3 className="text-sm font-light text-side uppercase">
                    {satu("daftar_kepala").subjudul}
                  </h3>
                  <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                </div>

                <div className="flex gap-7">
                  <div className="hidden items-center gap-3 lg:flex">
                    <div className="h-1 w-5 rounded-full bg-side" />
                    <div className="h-1 w-10 rounded-full bg-side" />
                    <div className="h-5 w-5 rounded-full bg-side" />
                  </div>

                  <h2 className="max-w-lg text-center text-3xl font-extrabold text-quaternary lg:max-w-xl lg:text-4xl">
                    {satu("daftar_kepala").judul}
                  </h2>

                  <div className="hidden items-center gap-3 lg:flex">
                    <div className="h-5 w-5 rounded-full bg-side" />
                    <div className="h-1 w-10 rounded-full bg-side" />
                    <div className="h-1 w-5 rounded-full bg-side" />
                  </div>
                </div>
              </div>

              <div className="mt-5 max-w-lg text-center text-xs lg:text-sm">
                <p className="text-primary">
                  {satu("daftar_kepala").deskripsi}
                </p>
              </div>
            </div>

            <div className="mb-10 grid grid-cols-1 justify-items-center gap-7 lg:grid-cols-2 2xl:hidden 2xl:grid-cols-4">
              {certificatesData.map((cert) => {
                const isActive = selectedCert.id === cert.id;
                return (
                  <div key={cert.id} className="relative h-fit w-fit">
                    <motion.div
                      className={`relative min-h-75 w-80 translate-x-3 -translate-y-3 overflow-hidden rounded-sm border-2 bg-tertiary p-5 transition ${isActive ? "border-primary" : "border-accentThrd"}`}
                      initial="not"
                      animate={isActive ? "active" : "not"}
                    >
                      <div className="relative z-1 flex flex-col items-center justify-center gap-6">
                        <div className="flex flex-col items-center justify-center gap-5 select-none">
                          <div
                            className={`flex h-20 w-20 items-center justify-center overflow-hidden rounded-full border-2 border-accentThrd transition ${isActive ? "bg-white" : "bg-side"}`}
                          >
                            <GambarKonten src={cert.icon} alt={cert.title} />
                          </div>

                          <div className="flex flex-col gap-1">
                            <h3
                              className={`text-xl font-bold transition ${isActive ? "text-white" : "text-accentThrd"}`}
                            >
                              {cert.title}
                            </h3>

                            <p
                              className={`teks-kartu-sertifikat text-xs font-medium transition ${isActive ? "text-white" : "text-quaternary"}`}
                            >
                              {cert.description}
                            </p>
                          </div>
                        </div>

                        <div
                          className={`h-0.5 w-full rounded-full transition ${isActive ? "bg-white" : "bg-quaternary"}`}
                        />

                        <motion.button
                          type="button"
                          onClick={() => handleSelectedCert(cert)}
                          className="w-full cursor-pointer"
                          initial="not"
                          animate={isActive ? "active" : "not"}
                        >
                          <motion.div
                            className="relative flex w-full items-center justify-center gap-1 rounded-full border p-2 outline outline-side select-none"
                            variants={{
                              not: {
                                color: "#FFFFFF",
                                backgroundColor: "#4AAB00",
                                borderColor: "var(--color-side)",
                              },
                              active: {
                                color: "var(--color-primary)",
                                backgroundColor: "#ffffff",
                                borderColor: "var(--color-primary)",
                              },
                            }}
                            whileTap={{
                              opacity: 0.8,
                            }}
                          >
                            <span className="relative z-1">
                              {isActive
                                ? "Sedang Dilihat"
                                : satu("daftar_kepala").data.tombol_detail ||
                                  "Lihat Detail"}
                            </span>
                          </motion.div>
                        </motion.button>
                      </div>

                      <motion.div
                        className="absolute top-0 left-0 h-full w-230 -skew-x-48 bg-side"
                        variants={{
                          not: {
                            skewX: -48,
                            x: -1100,
                          },
                          active: {
                            x: -350,
                          },
                        }}
                        transition={{
                          duration: 0.2,
                        }}
                      />
                    </motion.div>

                    <div className="absolute top-0 -z-1 h-full w-full rounded-sm bg-primary" />
                  </div>
                );
              })}
            </div>

            <div
              id="detail-sertifikat"
              className="mb-10 flex scroll-mt-28 items-center justify-center gap-5 text-center select-none 2xl:hidden"
            >
              <div className="hidden h-0.5 w-full rounded-full bg-quaternary lg:block" />
              <div className="w-full max-w-sm">
                <h2
                  ref={detailJudulRef}
                  tabIndex={-1}
                  className="text-3xl font-bold text-quaternary outline-none focus-visible:ring-2 focus-visible:ring-side"
                >
                  {satu("daftar_kepala").data.judul_detail}
                </h2>
              </div>
              <div className="hidden h-0.5 w-full rounded-full bg-quaternary lg:block" />
            </div>

            <div className="flex flex-row items-center justify-center gap-20">
              <div className="hidden grid-cols-2 justify-items-center gap-10 2xl:grid">
                {certificatesData.map((cert) => {
                  const isActive = selectedCert.id === cert.id;
                  return (
                    <div key={cert.id} className="relative h-fit w-fit">
                      <motion.div
                        className={`relative min-h-75 w-80 translate-x-3 -translate-y-3 overflow-hidden rounded-sm border-2 bg-tertiary p-5 transition ${isActive ? "border-primary" : "border-accentThrd"}`}
                        initial="not"
                        animate={isActive ? "active" : "not"}
                      >
                        <div className="relative z-1 flex flex-col items-center justify-center gap-6">
                          <div className="flex flex-col items-center justify-center gap-5 select-none">
                            <div
                              className={`flex h-20 w-20 items-center justify-center overflow-hidden rounded-full border-2 border-accentThrd transition ${isActive ? "bg-white" : "bg-side"}`}
                            >
                              <GambarKonten src={cert.icon} alt={cert.title} />
                            </div>

                            <div className="flex flex-col gap-1">
                              <h3
                                className={`text-xl font-bold transition ${isActive ? "text-white" : "text-accentThrd"}`}
                              >
                                {cert.title}
                              </h3>

                              <p
                                className={`teks-kartu-sertifikat text-xs font-medium transition ${isActive ? "text-white" : "text-quaternary"}`}
                              >
                                {cert.description}
                              </p>
                            </div>
                          </div>

                          <div
                            className={`h-0.5 w-full rounded-full transition ${isActive ? "bg-white" : "bg-quaternary"}`}
                          />

                          <motion.button
                            type="button"
                            onClick={() => handleSelectedCert(cert)}
                            className="w-full cursor-pointer"
                            initial="not"
                            animate={isActive ? "active" : "not"}
                          >
                            <motion.div
                              className="relative flex w-full items-center justify-center gap-1 rounded-full border p-2 outline outline-side select-none"
                              variants={{
                                not: {
                                  color: "#FFFFFF",
                                  backgroundColor: "#4AAB00",
                                  borderColor: "var(--color-side)",
                                },
                                active: {
                                  color: "var(--color-primary)",
                                  backgroundColor: "#ffffff",
                                  borderColor: "var(--color-primary)",
                                },
                              }}
                              whileTap={{
                                opacity: 0.8,
                              }}
                            >
                              <span className="relative z-1">
                                {isActive
                                  ? "Sedang Dilihat"
                                  : satu("daftar_kepala").data.tombol_detail ||
                                    "Lihat Detail"}
                              </span>
                            </motion.div>
                          </motion.button>
                        </div>

                        <motion.div
                          className="absolute top-0 left-0 h-full w-230 -skew-x-48 bg-side"
                          variants={{
                            not: {
                              skewX: -48,
                              x: -1100,
                            },
                            active: {
                              x: -350,
                            },
                          }}
                          transition={{
                            duration: 0.2,
                          }}
                        />
                      </motion.div>

                      <div className="absolute top-0 -z-1 h-full w-full rounded-sm bg-primary" />
                    </div>
                  );
                })}
              </div>

              <div className="relative mx-auto h-fit w-full max-w-3xl">
                <div className="overflow-x-auto rounded-sm outline-2 outline-accentThrd lg:w-fit">
                  <div className="mx-auto h-fit max-w-3xl">
                    <div className="h-170 w-full min-w-165.5 rounded-sm bg-tertiary p-5">
                      <div className="flex flex-col items-center justify-center gap-3">
                        <div className="flex w-full items-center gap-5">
                          <div className="flex h-30 w-30 items-center justify-center rounded-full bg-side/40 outline-2 outline-accentThrd">
                            <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side">
                              <svg
                                width="100"
                                height="100"
                                viewBox="0 0 100 100"
                                xmlns="http://www.w3.org/2000/svg"
                              >
                                <path
                                  d="M30 52 L45 67 L72 35"
                                  stroke="white"
                                  strokeWidth="8"
                                  fill="none"
                                  strokeLinecap="round"
                                  strokeLinejoin="round"
                                />
                              </svg>
                            </div>
                          </div>

                          <div className="flex flex-col justify-center select-none">
                            <h4 className="text-sm text-side uppercase">
                              {satu("daftar_kepala").data.judul_dokumen}
                            </h4>
                            <div className="flex w-fit flex-col">
                              <h3 className="text-4xl font-bold text-accentThrd">
                                {selectedCert.title}
                              </h3>

                              <div className="h-1 w-full rounded-full bg-side" />
                            </div>
                          </div>
                        </div>

                        <div className="flex w-full justify-center gap-5">
                          <div className="w-full">
                            <table className="w-full table-fixed overflow-hidden rounded-md bg-white outline-2 outline-primary select-none">
                              <tbody className="text-xs">
                                <tr className="outline outline-primary">
                                  <td className="p-2 px-5 font-bold text-accentThrd">
                                    {satu("daftar_kepala").data.label_nomor}
                                  </td>
                                  <td className="p-2 px-5 text-quaternary">
                                    {selectedCert.noCert}
                                  </td>
                                </tr>
                                <tr className="outline outline-primary">
                                  <td className="p-2 px-5 font-bold text-accentThrd">
                                    {satu("daftar_kepala").data.label_lembaga}
                                  </td>
                                  <td className="p-2 px-5 text-quaternary">
                                    {selectedCert.lembaga}
                                  </td>
                                </tr>
                                <tr className="outline outline-primary">
                                  <td className="p-2 px-5 font-bold text-accentThrd">
                                    {satu("daftar_kepala").data.label_status}
                                  </td>
                                  <td className="flex items-center gap-2 p-2 px-5 text-side">
                                    <div className="h-2 w-2 rounded-full bg-side" />

                                    <span>{selectedCert.status}</span>
                                  </td>
                                </tr>
                              </tbody>
                            </table>
                          </div>

                          <div className="w-full">
                            <table className="w-full table-fixed overflow-hidden rounded-md bg-white outline-2 outline-primary select-none">
                              <tbody className="text-xs">
                                <tr className="outline outline-primary">
                                  <td className="p-2 px-5 font-bold text-accentThrd">
                                    {satu("daftar_kepala").data.label_berlaku}
                                  </td>
                                  <td className="p-2 px-5 text-quaternary">
                                    {selectedCert.expired}
                                  </td>
                                </tr>
                                <tr className="outline outline-primary">
                                  <td className="p-2 px-5 font-bold text-accentThrd">
                                    {satu("daftar_kepala").data.label_kategori}
                                  </td>
                                  <td className="p-2 px-5 text-quaternary">
                                    {selectedCert.kategori}
                                  </td>
                                </tr>
                              </tbody>
                            </table>
                          </div>
                        </div>

                        <div className="flex w-full justify-center gap-10 rounded-md bg-white p-5 outline-2 outline-primary">
                          <div className="h-fit w-80 overflow-hidden rounded-md bg-tertiary p-2 outline-2 outline-accentThrd select-none">
                            <GambarKonten
                              src={selectedCert.image}
                              alt={selectedCert.title}
                              className="rounded-md"
                            />
                          </div>
                          <div className="flex h-fit w-80 flex-col gap-5 overflow-hidden rounded-md bg-tertiary p-4 outline-2 outline-accentThrd select-none">
                            <span className="font-bold text-accentThrd">
                              {satu("daftar_kepala").data.judul_unduh}
                            </span>

                            {selectedCert.downloadUrl ? (
                              <motion.a
                                href={selectedCert.downloadUrl}
                                download={
                                  !selectedCert.downloadLegacy
                                    ? selectedCert.fileNama
                                    : undefined
                                }
                                target={
                                  selectedCert.downloadLegacy
                                    ? "_blank"
                                    : undefined
                                }
                                rel={
                                  selectedCert.downloadLegacy
                                    ? "noopener noreferrer"
                                    : undefined
                                }
                                initial={{
                                  color: "#FFFFFF",
                                  backgroundColor: "#4AAB00",
                                }}
                                whileHover={{
                                  color: "#4AAB00",
                                  backgroundColor: "#FFFFFF",
                                }}
                                whileTap={{ opacity: 0.8 }}
                                className="block w-full rounded-full p-2 text-center outline outline-side"
                              >
                                {satu("daftar_kepala").data.tombol_unduh}
                              </motion.a>
                            ) : (
                              <motion.button
                                type="button"
                                aria-disabled="true"
                                disabled
                                className="w-full cursor-not-allowed rounded-full bg-slate-300 p-2 text-slate-600 opacity-70 outline outline-slate-400"
                              >
                                {satu("daftar_kepala").data.tombol_unduh}
                              </motion.button>
                            )}
                            {selectedCert.downloadUrl &&
                              !selectedCert.downloadLegacy && (
                                <p className="text-center text-xs text-quaternary">
                                  {selectedCert.fileJenis} ·{" "}
                                  {selectedCert.fileUkuran}
                                </p>
                              )}
                            {!selectedCert.downloadUrl && (
                              <p className="text-center text-xs text-quaternary">
                                Dokumen belum tersedia untuk diunduh
                              </p>
                            )}
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
// Certificate //
