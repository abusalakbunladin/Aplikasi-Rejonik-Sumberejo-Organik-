import { useEffect, useRef } from "react";
import GambarKonten from "./components/GambarKonten.jsx";
import { useMedia } from "../lib/useMedia.js";
import { animate, stagger } from "animejs";
import Navbar from "./components/navbar.jsx";
import Footer from "./components/footer.jsx";
import Order from "./components/order-section.jsx";
import { useKonten, latar } from "../lib/konten.js";

export default function Advantages() {
  return (
    <div className="app">
      <Navbar />
      <Hero />
      <Attribute />
      <Content />
      <Order />
      <Footer />
    </div>
  );
}

// Hero //
function Hero() {
  const { satu } = useKonten("keunggulan");
  const heroRef = useRef(null);
  const sudahAnimasi = useRef(false);
  const layarLebar = useMedia("(min-width: 1024px)");

  useEffect(() => {
    if (!heroRef.current || !layarLebar || sudahAnimasi.current) return;
    sudahAnimasi.current = true;

    animate(heroRef.current.querySelectorAll(".h-deco"), {
      scale: [0, 1],
      delay: 700,
      duration: 500,
      ease: "outElastic(1,0.6)",
    });

    animate(heroRef.current.querySelectorAll(".h-s-t"), {
      scaleY: [0, 1],
      delay: 500,
      duration: 700,
      ease: "outElastic(1,1)",
    });

    animate(heroRef.current.querySelectorAll(".h-title"), {
      y: [-150, 0],
      delay: stagger(300, { start: 1000, from: "last" }),
      duration: 700,
      ease: "outElastic(1,1)",
    });

    animate(heroRef.current.querySelector(".h-t-img1"), {
      x: [50],
      scale: [0, 1],
      delay: 1400,
      duration: 600,
      ease: "outElastic(1,1)",

      onComplete: () => {
        animate(heroRef.current.querySelector(".h-t-img1"), {
          x: [50, 0],
          duration: 800,
          ease: "outElastic(1,0.6)",
        });
      },
    });

    animate(heroRef.current.querySelector(".h-t-img2"), {
      x: [80],
      scale: [0, 1],
      delay: 1400,
      duration: 600,
      ease: "outElastic(1,1)",

      onComplete: () => {
        animate(heroRef.current.querySelector(".h-t-img2"), {
          x: [80, 28],
          duration: 800,
          ease: "outElastic(1,0.6)",
        });
      },
    });

    animate(heroRef.current.querySelectorAll(".h-t-deco1"), {
      scale: [0, 1],
      delay: 2300,
      duration: 600,
      ease: "outElastic(1,1)",
    });

    animate(heroRef.current.querySelectorAll(".h-t-deco2"), {
      scale: [0, 1],
      delay: 2600,
      duration: 600,
      ease: "outElastic(0.9,0.7)",
    });

    animate(heroRef.current.querySelectorAll(".h-l-deco"), {
      scaleX: [0, 1],
      delay: stagger(300, { start: 2900 }),
      duration: 600,
      ease: "outElastic(0.9,0.7)",
    });
  }, [layarLebar]);

  return (
    <div className="hero" ref={heroRef}>
      <section
        id="home"
        className="bg-cover bg-center bg-no-repeat pt-90 pb-40"
        style={latar(satu("hero").gambar_url)}
      >
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="mb-4 flex items-center justify-center gap-3">
              <div className="h-deco h-4 w-4 rounded-full bg-accentScnd" />

              <div className="h-s-t rounded-full bg-accent/50 p-1 px-3 outline-2 outline-accentScnd select-none">
                <span className="text-xl font-semibold text-white">
                  {satu("hero").subjudul}
                </span>
              </div>

              <div className="h-deco h-4 w-4 rounded-full bg-accentScnd" />
            </div>

            <div className="flex items-center justify-center gap-4 select-none">
              <div className="relative hidden h-50 w-50 items-center rounded-full lg:flex">
                <GambarKonten
                  src={satu("hero").gambar2_url}
                  alt={satu("hero").gambar2_alt}
                  width="170"
                  className="h-t-img1 relative z-1 scale-x-[-1]"
                />

                <div className="h-t-deco1 absolute left-1/2 h-30 w-30 -translate-x-1/2 rounded-full bg-side/30" />
                <div className="h-t-deco2 absolute bottom-1/2 h-15 w-15 -translate-y-10 rounded-full bg-white/20" />
              </div>

              <div className="flex flex-col items-center justify-center gap-2">
                <div className="flex flex-col items-center justify-center overflow-hidden text-5xl font-extrabold text-white lg:text-6xl xl:text-7xl">
                  <span className="h-title block">{satu("hero").judul}</span>
                  <span className="h-title mb-2 block">
                    {satu("hero").data.judul_baris2}
                  </span>
                </div>

                <div className="h-l-deco h-1 w-60 rounded-full bg-side/50" />
                <div className="h-l-deco h-1 w-30 rounded-full bg-side/50" />
              </div>

              <div className="relative hidden h-50 w-50 items-center rounded-full lg:flex">
                <GambarKonten
                  src={satu("hero").gambar2_url}
                  alt={satu("hero").gambar2_alt}
                  width="170"
                  className="h-t-img2 relative z-1"
                />

                <div className="h-t-deco1 absolute left-1/2 h-30 w-30 -translate-x-1/2 rounded-full bg-side/30" />
                <div className="h-t-deco2 absolute right-0 bottom-1/2 h-15 w-15 -translate-y-10 rounded-full bg-white/20" />
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
// Hero //

// Atribute //
function Attribute() {
  const { satu } = useKonten("keunggulan");
  return (
    <div className="attribute">
      <section
        id="kredit"
        className="border-t-3 border-b-3 border-side bg-primary py-5"
      >
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="flex items-center justify-center gap-4">
              <div className="hidden h-1 w-15 rounded-full bg-accentScnd md:block" />

              <a
                href={satu("atribusi").data.url}
                target="_blank"
                title={satu("atribusi").data.judul_tautan}
                className="font-bold text-white"
              >
                {satu("atribusi").data.awal}{" "}
                <span className="text-accent">{satu("atribusi").judul}</span>{" "}
                {satu("atribusi").data.akhir}
              </a>

              <div className="hidden h-1 w-15 rounded-full bg-accentScnd md:block" />
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
// Atribute //

// Advantages //
function Content() {
  const { satu } = useKonten("keunggulan");
  const advanCard =
    "h-fit w-full max-w-2xl rounded-sm border-2 border-accentThrd bg-tertiary p-5 ";
  const advanWrapper = "relative h-fit w-full max-w-2xl";

  return (
    <div className="advantages">
      <section id="keunggulan" className="mb-32 pt-36 xl:mb-0">
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="mx-auto mb-20 select-none">
              <div className="flex items-center justify-center gap-7">
                <div className="hidden items-center gap-3 lg:flex">
                  <div className="h-1 w-5 rounded-full bg-side" />
                  <div className="h-1 w-10 rounded-full bg-side" />
                  <div className="h-5 w-5 rounded-full bg-side" />
                </div>

                <h2 className="max-w-lg text-center text-3xl font-extrabold text-quaternary lg:max-w-xl lg:text-4xl">
                  {satu("kepala").judul}
                </h2>

                <div className="hidden items-center gap-3 lg:flex">
                  <div className="h-5 w-5 rounded-full bg-side" />
                  <div className="h-1 w-10 rounded-full bg-side" />
                  <div className="h-1 w-5 rounded-full bg-side" />
                </div>
              </div>

              <div className="mt-5 text-center text-xs lg:text-sm">
                <p className="text-primary">{satu("kepala").deskripsi}</p>
              </div>
            </div>

            <div className="flex flex-col items-center justify-center gap-7 xl:hidden">
              <div className={`${advanWrapper}`}>
                <div className={`${advanCard}`}>
                  <div className="flex flex-col items-center justify-center gap-5 md:flex-row">
                    <GambarKonten src={satu("keunggulan").gambar2_url} alt={satu("keunggulan").gambar2_alt} className="h-50 w-full rounded-sm bg-side object-cover md:w-50" />

                    <div className="flex min-w-0 flex-1 flex-col gap-5">
                      <div className="flex w-fit max-w-full flex-col items-center justify-center gap-1">
                        <h2 className="text-2xl font-bold text-quaternary select-none">
                          {satu("keunggulan").judul}
                        </h2>

                        <div className="h-1 w-full rounded-full bg-side" />
                      </div>

                      <div className="w-full max-w-full break-words text-xs font-medium text-slate-500 md:max-w-sm">
                        <p className="min-h-10">{satu("keunggulan").deskripsi}</p>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </div>

              <div className={`${advanWrapper}`}>
                <div className={`${advanCard}`}>
                  <div className="flex flex-col items-center justify-center gap-5 md:flex-row">
                    <GambarKonten src={satu("keunggulan", 1).gambar2_url} alt={satu("keunggulan", 1).gambar2_alt} className="h-50 w-full rounded-sm bg-side object-cover md:w-50" />

                    <div className="flex min-w-0 flex-1 flex-col gap-5">
                      <div className="flex w-fit max-w-full flex-col items-center justify-center gap-1">
                        <h2 className="text-2xl font-bold text-quaternary select-none">
                          {satu("keunggulan", 1).judul}
                        </h2>

                        <div className="h-1 w-full rounded-full bg-side" />
                      </div>

                      <div className="w-full max-w-full break-words text-xs font-medium text-slate-500 md:max-w-sm">
                        <p className="min-h-10">{satu("keunggulan", 1).deskripsi}</p>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </div>

              <div className={`${advanWrapper}`}>
                <div className={`${advanCard}`}>
                  <div className="flex flex-col items-center justify-center gap-5 md:flex-row">
                    <GambarKonten src={satu("keunggulan", 2).gambar2_url} alt={satu("keunggulan", 2).gambar2_alt} className="h-50 w-full rounded-sm bg-side object-cover md:w-50" />

                    <div className="flex min-w-0 flex-1 flex-col gap-5">
                      <div className="flex w-fit max-w-full flex-col items-center justify-center gap-1">
                        <h2 className="text-2xl font-bold text-quaternary select-none">
                          {satu("keunggulan", 2).judul}
                        </h2>

                        <div className="h-1 w-full rounded-full bg-side" />
                      </div>

                      <div className="w-full max-w-full break-words text-xs font-medium text-slate-500 md:max-w-sm">
                        <p className="min-h-10">{satu("keunggulan", 2).deskripsi}</p>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </div>

              <div className={`${advanWrapper}`}>
                <div className={`${advanCard}`}>
                  <div className="flex flex-col items-center justify-center gap-5 md:flex-row">
                    <GambarKonten src={satu("keunggulan", 3).gambar2_url} alt={satu("keunggulan", 3).gambar2_alt} className="h-50 w-full rounded-sm bg-side object-cover md:w-50" />

                    <div className="flex min-w-0 flex-1 flex-col gap-5">
                      <div className="flex w-fit max-w-full flex-col items-center justify-center gap-1">
                        <h2 className="text-2xl font-bold text-quaternary select-none">
                          {satu("keunggulan", 3).judul}
                        </h2>

                        <div className="h-1 w-full rounded-full bg-side" />
                      </div>

                      <div className="w-full max-w-full break-words text-xs font-medium text-slate-500 md:max-w-sm">
                        <p className="min-h-10">{satu("keunggulan", 3).deskripsi}</p>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </div>

              <div className={`${advanWrapper}`}>
                <div className={`${advanCard}`}>
                  <div className="flex flex-col items-center justify-center gap-5 md:flex-row">
                    <GambarKonten src={satu("keunggulan", 4).gambar2_url} alt={satu("keunggulan", 4).gambar2_alt} className="h-50 w-full rounded-sm bg-side object-cover md:w-50" />

                    <div className="flex min-w-0 flex-1 flex-col gap-5">
                      <div className="flex w-fit max-w-full flex-col items-center justify-center gap-1">
                        <h2 className="text-2xl font-bold text-quaternary select-none">
                          {satu("keunggulan", 4).judul}
                        </h2>

                        <div className="h-1 w-full rounded-full bg-side" />
                      </div>

                      <div className="w-full max-w-full break-words text-xs font-medium text-slate-500 md:max-w-sm">
                        <p className="min-h-10">{satu("keunggulan", 4).deskripsi}</p>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </div>

              <div className={`${advanWrapper}`}>
                <div className={`${advanCard}`}>
                  <div className="flex flex-col items-center justify-center gap-5 md:flex-row">
                    <GambarKonten src={satu("keunggulan", 5).gambar2_url} alt={satu("keunggulan", 5).gambar2_alt} className="h-50 w-full rounded-sm bg-side object-cover md:w-50" />

                    <div className="flex min-w-0 flex-1 flex-col gap-5">
                      <div className="flex w-fit max-w-full flex-col items-center justify-center gap-1">
                        <h2 className="text-2xl font-bold text-quaternary select-none">
                          {satu("keunggulan", 5).judul}
                        </h2>

                        <div className="h-1 w-full rounded-full bg-side" />
                      </div>

                      <div className="w-full max-w-full break-words text-xs font-medium text-slate-500 md:max-w-sm">
                        <p className="min-h-10">{satu("keunggulan", 5).deskripsi}</p>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </div>
            </div>
          </div>
        </div>

        <div className="hidden flex-col xl:flex">
          <div className="relative flex flex-row-reverse items-center justify-between overflow-hidden bg-linear-to-l from-secondary/50 from-20% to-white/0 to-50% p-10 px-20">
            <div className="absolute left-1/2 -z-1 flex h-80 w-80 -translate-x-1/2 scale-150 items-center justify-center rounded-full bg-side opacity-40 select-none">
              <GambarKonten
                src={satu("keunggulan").gambar_url}
                alt={satu("keunggulan").gambar_alt}
                width="220"
              />
            </div>

            <div className="flex h-120 w-120 overflow-hidden rounded-md bg-side select-none">
              <GambarKonten
                src={satu("keunggulan").gambar2_url}
                alt={satu("keunggulan").gambar2_alt}
                className="h-full w-full object-cover"
              />
            </div>

            <div className="flex w-full min-w-0 max-w-2xl flex-col gap-10">
              <div className="flex w-fit flex-col gap-2 select-none">
                <h2 className="text-5xl font-extrabold text-accentThrd">
                  {satu("keunggulan").judul}
                </h2>

                <div className="h-1 w-full rounded-full bg-linear-to-r from-primary from-30% to-side to-40%" />
              </div>

              <div className="relative h-fit w-full max-w-2xl">
                <div className="relative z-1 min-h-24 w-full max-w-xl translate-x-3 -translate-y-3 break-words rounded-sm bg-tertiary p-3 outline-2 outline-accentThrd 2xl:max-w-2xl">
                  <p className="min-h-16 break-words text-sm leading-6 text-quaternary">
                    {satu("keunggulan").deskripsi}
                  </p>
                </div>

                <div className="absolute top-0 h-full w-full rounded-sm bg-primary" />
              </div>
            </div>
          </div>

          <div className="relative flex flex-row items-center justify-between overflow-hidden bg-linear-to-r from-secondary/50 from-20% to-white/0 to-50% p-10 px-20">
            <div className="absolute left-1/2 -z-1 flex h-80 w-80 -translate-x-1/2 scale-150 items-center justify-center rounded-full bg-side opacity-40 select-none">
              <GambarKonten
                src={satu("keunggulan", 1).gambar_url}
                alt={satu("keunggulan", 1).gambar_alt}
                width="220"
              />
            </div>

            <div className="flex h-120 w-120 overflow-hidden rounded-md bg-side select-none">
              <GambarKonten
                src={satu("keunggulan", 1).gambar2_url}
                alt={satu("keunggulan", 1).gambar2_alt}
                className="h-full w-full object-cover"
              />
            </div>

            <div className="flex w-full min-w-0 max-w-2xl flex-col items-end gap-10">
              <div className="flex w-fit flex-col gap-2 select-none">
                <h2 className="text-5xl font-extrabold text-accentThrd">
                  {satu("keunggulan", 1).judul}
                </h2>

                <div className="h-1 w-full rounded-full bg-linear-to-l from-primary from-30% to-side to-40%" />
              </div>

              <div className="relative h-fit w-full max-w-2xl">
                <div className="relative z-1 min-h-24 w-full max-w-xl translate-x-3 -translate-y-3 break-words rounded-sm bg-tertiary p-3 outline-2 outline-accentThrd 2xl:max-w-2xl">
                  <p className="min-h-16 break-words text-sm leading-6 text-quaternary">
                    {satu("keunggulan", 1).deskripsi}
                  </p>
                </div>

                <div className="absolute top-0 h-full w-full rounded-sm bg-primary" />
              </div>
            </div>
          </div>

          <div className="relative flex flex-row-reverse items-center justify-between overflow-hidden bg-linear-to-l from-secondary/50 from-20% to-white/0 to-50% p-10 px-20">
            <div className="absolute left-1/2 -z-1 flex h-80 w-80 -translate-x-1/2 scale-150 items-center justify-center rounded-full bg-side opacity-40 select-none">
              <GambarKonten
                src={satu("keunggulan", 2).gambar_url}
                alt={satu("keunggulan", 2).gambar_alt}
                width="220"
              />
            </div>

            <div className="flex h-120 w-120 items-center justify-center overflow-hidden rounded-md bg-side select-none">
              <GambarKonten
                src={satu("keunggulan", 2).gambar2_url}
                alt={satu("keunggulan", 2).gambar2_alt}
                className="h-full w-full object-cover"
              />
            </div>

            <div className="flex w-full min-w-0 max-w-2xl flex-col gap-10">
              <div className="flex w-fit flex-col gap-2 select-none">
                <h2 className="text-5xl font-extrabold text-accentThrd">
                  {satu("keunggulan", 2).judul}
                </h2>

                <div className="h-1 w-full rounded-full bg-linear-to-r from-primary from-30% to-side to-40%" />
              </div>

              <div className="relative h-fit w-full max-w-2xl">
                <div className="relative z-1 min-h-24 w-full max-w-xl translate-x-3 -translate-y-3 break-words rounded-sm bg-tertiary p-3 outline-2 outline-accentThrd 2xl:max-w-2xl">
                  <p className="min-h-16 break-words text-sm leading-6 text-quaternary">
                    {satu("keunggulan", 2).deskripsi}
                  </p>
                </div>

                <div className="absolute top-0 h-full w-full rounded-sm bg-primary" />
              </div>
            </div>
          </div>

          <div className="relative flex flex-row items-center justify-between overflow-hidden bg-linear-to-r from-secondary/50 from-20% to-white/0 to-50% p-10 px-20">
            <div className="absolute left-1/2 -z-1 flex h-80 w-80 -translate-x-1/2 scale-150 items-center justify-center rounded-full bg-side opacity-40 select-none">
              <GambarKonten
                src={satu("keunggulan", 3).gambar_url}
                alt={satu("keunggulan", 3).gambar_alt}
                width="220"
              />
            </div>

            <div className="flex h-120 w-120 overflow-hidden rounded-md bg-side select-none">
              <GambarKonten
                src={satu("keunggulan", 3).gambar2_url}
                alt={satu("keunggulan", 3).gambar2_alt}
                className="h-full w-full object-cover"
              />
            </div>

            <div className="flex w-full min-w-0 max-w-2xl flex-col items-end gap-10">
              <div className="flex w-fit flex-col gap-2 select-none">
                <h2 className="text-5xl font-extrabold text-accentThrd">
                  {satu("keunggulan", 3).judul}
                </h2>

                <div className="h-1 w-full rounded-full bg-linear-to-l from-primary from-30% to-side to-40%" />
              </div>

              <div className="relative h-fit w-full max-w-2xl">
                <div className="relative z-1 min-h-24 w-full max-w-xl translate-x-3 -translate-y-3 break-words rounded-sm bg-tertiary p-3 outline-2 outline-accentThrd 2xl:max-w-2xl">
                  <p className="min-h-16 break-words text-sm leading-6 text-quaternary">
                    {satu("keunggulan", 3).deskripsi}
                  </p>
                </div>

                <div className="absolute top-0 h-full w-full rounded-sm bg-primary" />
              </div>
            </div>
          </div>

          <div className="relative flex flex-row-reverse items-center justify-between overflow-hidden bg-linear-to-l from-secondary/50 from-20% to-white/0 to-50% p-10 px-20">
            <div className="absolute left-1/2 -z-1 flex h-80 w-80 -translate-x-1/2 scale-150 items-center justify-center rounded-full bg-side opacity-40 select-none">
              <GambarKonten
                src={satu("keunggulan", 4).gambar_url}
                alt={satu("keunggulan", 4).gambar_alt}
                width="220"
              />
            </div>

            <div className="flex h-120 w-120 overflow-hidden rounded-md bg-side select-none">
              <GambarKonten
                src={satu("keunggulan", 4).gambar2_url}
                alt={satu("keunggulan", 4).gambar2_alt}
                className="h-full w-full object-cover"
              />
            </div>

            <div className="flex w-full min-w-0 max-w-2xl flex-col gap-10">
              <div className="flex w-fit flex-col gap-2 select-none">
                <h2 className="text-5xl font-extrabold text-accentThrd">
                  {satu("keunggulan", 4).judul}
                </h2>

                <div className="h-1 w-full rounded-full bg-linear-to-r from-primary from-30% to-side to-40%" />
              </div>

              <div className="relative h-fit w-full max-w-2xl">
                <div className="relative z-1 min-h-24 w-full max-w-xl translate-x-3 -translate-y-3 break-words rounded-sm bg-tertiary p-3 outline-2 outline-accentThrd 2xl:max-w-2xl">
                  <p className="min-h-16 break-words text-sm leading-6 text-quaternary">
                    {satu("keunggulan", 4).deskripsi}
                  </p>
                </div>

                <div className="absolute top-0 h-full w-full rounded-sm bg-primary" />
              </div>
            </div>
          </div>

          <div className="relative flex flex-row items-center justify-between overflow-hidden bg-linear-to-r from-secondary/50 from-20% to-white/0 to-50% p-10 px-20">
            <div className="absolute left-1/2 -z-1 flex h-80 w-80 -translate-x-1/2 scale-150 items-center justify-center rounded-full bg-side opacity-40 select-none">
              <GambarKonten
                src={satu("keunggulan", 5).gambar_url}
                alt={satu("keunggulan", 5).gambar_alt}
                width="220"
              />
            </div>

            <div className="flex h-120 w-120 overflow-hidden rounded-md bg-side select-none">
              <GambarKonten
                src={satu("keunggulan", 5).gambar2_url}
                alt={satu("keunggulan", 5).gambar2_alt}
                className="h-full w-full object-cover"
              />
            </div>

            <div className="flex w-full min-w-0 max-w-2xl flex-col items-end gap-10">
              <div className="flex w-fit flex-col gap-2 select-none">
                <h2 className="text-5xl font-extrabold text-accentThrd">
                  {satu("keunggulan", 5).judul}
                </h2>

                <div className="h-1 w-full rounded-full bg-linear-to-l from-primary from-30% to-side to-40%" />
              </div>

              <div className="relative h-fit w-full max-w-2xl">
                <div className="relative z-1 min-h-24 w-full max-w-xl translate-x-3 -translate-y-3 break-words rounded-sm bg-tertiary p-3 outline-2 outline-accentThrd 2xl:max-w-2xl">
                  <p className="min-h-16 break-words text-sm leading-6 text-quaternary">
                    {satu("keunggulan", 5).deskripsi}
                  </p>
                </div>

                <div className="absolute top-0 h-full w-full rounded-sm bg-primary" />
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
// Advantages //
