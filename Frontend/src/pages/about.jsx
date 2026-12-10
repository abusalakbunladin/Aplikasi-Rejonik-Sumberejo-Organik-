import { useEffect, useRef } from "react";
import { useMedia } from "../lib/useMedia.js";
import { animate } from "animejs";
import Navbar from "./components/navbar.jsx";
import Footer from "./components/footer.jsx";
import Order from "./components/order-section.jsx";
import GambarKonten from "./components/GambarKonten.jsx";
import { useKonten, latar } from "../lib/konten.js";

export default function About() {
  return (
    <div className="app">
      <Navbar />
      <Hero />
      <Value />
      <Story />
      <Commitment />
      <Order />
      <Footer />
    </div>
  );
}

// Hero //
function Hero() {
  const { satu } = useKonten("tentang");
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
      <div className="h-t-bg absolute h-full w-1/2 -translate-x-50 scale-x-150 -skew-x-20 bg-tertiary/20 lg:skew-x-0" />

      <section
        id="hero"
        className="bg-cover bg-center pt-90 pb-40"
        style={latar(satu("hero").gambar_url)}
      >
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="relative z-1 flex">
              <div className="flex flex-col justify-center gap-4">
                <div className="h-t-scd w-fit rounded-full bg-white p-0.5 px-3 outline-2 outline-side select-none">
                  <h1 className="font-semibold text-side">
                    {satu("hero").subjudul}
                  </h1>
                </div>

                <div className="flex flex-col justify-center gap-5">
                  <div className="flex items-center gap-2">
                    <div className="h-t-deco h-20 w-1 rounded-full bg-side" />

                    <span className="h-title relative h-fit w-fit max-w-2xl text-5xl font-extrabold text-white xl:text-6xl">
                      {satu("hero").judul}
                      <div className="h-t-aper absolute top-0 hidden h-full w-full rounded-sm bg-side lg:block" />
                    </span>
                  </div>

                  <div className="h-t-l h-1 w-1/2 rounded-full bg-tertiary" />

                  <div className="max-w-lg">
                    <p className="h-t-p font-medium text-white lg:text-slate-100">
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

// Value //
function Value() {
  const { satu } = useKonten("tentang");
  return (
    <div className="value">
      <section id="nilai" className="bg-side/20 pt-36 pb-30">
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="mx-auto mb-20 flex flex-col items-center justify-center select-none lg:hidden">
              <div className="flex flex-col items-center justify-center gap-2">
                <div className="mb-3 flex items-center justify-center gap-3">
                  <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                  <h3 className="text-sm font-light text-side uppercase">
                    {satu("nilai").subjudul}
                  </h3>
                  <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                </div>

                <h2 className="max-w-lg text-center text-3xl font-extrabold text-quaternary">
                  {satu("nilai").judul}
                </h2>

                <div className="mt-5 max-w-lg text-center text-xs lg:text-sm">
                  <p className="text-primary">{satu("nilai").deskripsi}</p>
                </div>
              </div>
            </div>

            <div className="flex items-center justify-center lg:hidden">
              <div className="relative z-2 h-fit w-full lg:max-w-lg">
                <div className="w-full rounded-sm border-2 border-accentThrd bg-tertiary p-5 lg:max-w-lg">
                  <div className="flex flex-col items-center justify-center gap-5">
                    <div
                      className="relative h-50 w-full overflow-hidden rounded-md bg-cover bg-center"
                      style={latar(satu("nilai").gambar_url)}
                    >
                      <div className="absolute bottom-0 m-2 w-fit rounded-sm bg-side p-2 px-3 select-none">
                        <span className="text-xl font-bold text-white">
                          {satu("nilai").data.sorotan}
                        </span>
                      </div>
                    </div>

                    <div className="flex flex-col items-center justify-center gap-5 select-none">
                      <div className="flex items-center gap-5">
                        <svg
                          width="40"
                          height="40"
                          viewBox="0 0 24 24"
                          xmlns="http://www.w3.org/2000/svg"
                        >
                          <rect width="24" height="24" rx="5" fill="#4AAB00" />
                          <path
                            d="M6.5 12.5 L10.5 16.5 L17.5 8"
                            stroke="white"
                            strokeWidth="2.5"
                            fill="none"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                          />
                        </svg>

                        <div className="max-w-md text-sm">
                          <p className="font-medium text-quaternary">
                            <span className="font-bold">
                              {satu("nilai_poin").judul}
                            </span>{" "}
                            {satu("nilai_poin").deskripsi}
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center gap-5">
                        <svg
                          width="40"
                          height="40"
                          viewBox="0 0 24 24"
                          xmlns="http://www.w3.org/2000/svg"
                        >
                          <rect width="24" height="24" rx="5" fill="#4AAB00" />
                          <path
                            d="M6.5 12.5 L10.5 16.5 L17.5 8"
                            stroke="white"
                            strokeWidth="2.5"
                            fill="none"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                          />
                        </svg>

                        <div className="max-w-md text-sm">
                          <p className="font-medium text-quaternary">
                            <span className="font-bold">
                              {satu("nilai_poin", 1).judul}
                            </span>{" "}
                            {satu("nilai_poin", 1).deskripsi}
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center gap-5">
                        <svg
                          width="40"
                          height="40"
                          viewBox="0 0 24 24"
                          xmlns="http://www.w3.org/2000/svg"
                        >
                          <rect width="24" height="24" rx="5" fill="#4AAB00" />
                          <path
                            d="M6.5 12.5 L10.5 16.5 L17.5 8"
                            stroke="white"
                            strokeWidth="2.5"
                            fill="none"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                          />
                        </svg>

                        <div className="max-w-md text-sm">
                          <p className="font-medium text-quaternary">
                            <span className="font-bold">
                              {satu("nilai_poin", 2).judul}
                            </span>{" "}
                            {satu("nilai_poin", 2).deskripsi}
                          </p>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </div>
            </div>

            <div className="hidden items-center justify-center lg:flex">
              <div className="flex flex-row items-center justify-between gap-10">
                <div className="relative h-fit w-fit select-none">
                  <div className="flex h-100 w-100 overflow-hidden rounded-sm">
                    <GambarKonten
                      src={satu("nilai").gambar_url}
                      alt={satu("nilai").gambar_alt}
                      className="h-full w-full object-cover"
                    />
                  </div>

                  <div className="absolute bottom-0 flex w-fit -translate-x-1/5 translate-y-10 flex-col items-center justify-center rounded-sm bg-side p-3 text-center">
                    <h4 className="text-3xl font-extrabold text-white">
                      {satu("nilai").data.sorotan}
                    </h4>

                    <p className="max-w-xs text-sm font-medium text-white">
                      {satu("nilai").deskripsi}
                    </p>
                  </div>
                </div>

                <div className="flex flex-col justify-center gap-10">
                  <div className="flex flex-col gap-2 select-none">
                    <div className="flex items-center gap-2">
                      <div className="h-1 w-3 rounded-full bg-side" />
                      <h3 className="text-side uppercase">
                        {satu("nilai").subjudul}
                      </h3>
                      <div className="h-1 w-3 rounded-full bg-side" />
                    </div>

                    <div className="max-w-md">
                      <h2 className="text-4xl font-extrabold text-quaternary">
                        {satu("nilai").judul}
                      </h2>
                    </div>
                  </div>

                  <div className="flex flex-col items-center justify-center gap-5 select-none">
                    <div className="flex items-center gap-5">
                      <svg
                        width="20"
                        height="20"
                        viewBox="0 0 24 24"
                        xmlns="http://www.w3.org/2000/svg"
                      >
                        <rect width="24" height="24" rx="5" fill="#4AAB00" />
                        <path
                          d="M6.5 12.5 L10.5 16.5 L17.5 8"
                          stroke="white"
                          strokeWidth="2.5"
                          fill="none"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>

                      <div className="max-w-md text-sm">
                        <p className="font-medium text-quaternary">
                          <span className="font-bold">
                            {satu("nilai_poin").judul}
                          </span>{" "}
                          {satu("nilai_poin").deskripsi}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-5">
                      <svg
                        width="20"
                        height="20"
                        viewBox="0 0 24 24"
                        xmlns="http://www.w3.org/2000/svg"
                      >
                        <rect width="24" height="24" rx="5" fill="#4AAB00" />
                        <path
                          d="M6.5 12.5 L10.5 16.5 L17.5 8"
                          stroke="white"
                          strokeWidth="2.5"
                          fill="none"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>

                      <div className="max-w-md text-sm">
                        <p className="font-medium text-quaternary">
                          <span className="font-bold">
                            {satu("nilai_poin", 1).judul}
                          </span>{" "}
                          {satu("nilai_poin", 1).deskripsi}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-5">
                      <svg
                        width="20"
                        height="20"
                        viewBox="0 0 24 24"
                        xmlns="http://www.w3.org/2000/svg"
                      >
                        <rect width="24" height="24" rx="5" fill="#4AAB00" />
                        <path
                          d="M6.5 12.5 L10.5 16.5 L17.5 8"
                          stroke="white"
                          strokeWidth="2.5"
                          fill="none"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>

                      <div className="max-w-md text-sm">
                        <p className="font-medium text-quaternary">
                          <span className="font-bold">
                            {satu("nilai_poin", 2).judul}
                          </span>{" "}
                          {satu("nilai_poin", 2).deskripsi}
                        </p>
                      </div>
                    </div>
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
// Value //

// Story //
function Story() {
  const { satu } = useKonten("tentang");
  return (
    <div className="story">
      <section id="kisah" className="pt-36 pb-30">
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="flex flex-col items-center justify-center gap-7 lg:hidden">
              <div className="relative h-fit w-full lg:max-w-lg">
                <div className="w-full rounded-sm border-2 border-accentThrd bg-tertiary p-5 lg:max-w-lg">
                  <div className="flex flex-col items-center justify-center gap-5">
                    <div className="flex flex-col items-center justify-center">
                      <div className="mb-3 flex items-center justify-center gap-3">
                        <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                        <h3 className="text-xs font-light text-side uppercase">
                          {satu("kisah").subjudul}
                        </h3>
                        <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                      </div>

                      <h2 className="w-full text-center text-2xl font-extrabold text-quaternary lg:max-w-lg">
                        {satu("kisah").judul}
                      </h2>
                    </div>

                    <div className="h-50 w-full overflow-hidden rounded-md bg-white">
                      <GambarKonten
                        src={satu("kisah").gambar_url}
                        alt={satu("kisah").gambar_alt}
                        className="h-full w-full object-cover"
                      />
                    </div>

                    <div className="flex flex-col items-center justify-center gap-5 text-justify text-sm font-medium text-quaternary select-none">
                      <p className="w-full lg:max-w-md">
                        {satu("kisah").deskripsi}
                      </p>
                      <p className="w-full lg:max-w-md">
                        {satu("kisah").data.paragraf2}
                      </p>
                    </div>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </div>

              <div className="relative h-fit w-full lg:max-w-lg">
                <div className="w-full rounded-sm border-2 border-accentThrd bg-tertiary p-5 lg:max-w-lg">
                  <div className="flex flex-col items-center justify-center gap-5">
                    <div className="flex flex-col items-center justify-center">
                      <div className="mb-3 flex items-center justify-center gap-3">
                        <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                        <h3 className="text-xs font-light text-side uppercase">
                          {satu("kisah", 1).subjudul}
                        </h3>
                        <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                      </div>

                      <h2 className="w-full text-center text-2xl font-extrabold text-quaternary lg:max-w-lg">
                        {satu("kisah", 1).judul}
                      </h2>
                    </div>

                    <div className="h-50 w-full overflow-hidden rounded-md bg-white">
                      <GambarKonten
                        src={satu("kisah", 1).gambar_url}
                        alt={satu("kisah", 1).gambar_alt}
                        className="h-full w-full object-cover"
                      />
                    </div>

                    <div className="flex flex-col items-center justify-center gap-5 text-justify text-sm font-medium text-quaternary select-none">
                      <p className="w-full lg:max-w-md">
                        {satu("kisah", 1).deskripsi}
                      </p>
                      <p className="w-full lg:max-w-md">
                        {satu("kisah", 1).data.paragraf2}
                      </p>
                    </div>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </div>
            </div>

            <div className="hidden flex-col items-center justify-center gap-7 lg:flex">
              <div className="flex flex-row-reverse items-center justify-between gap-20">
                <div className="flex h-100 w-100 overflow-hidden rounded-sm">
                  <GambarKonten
                    src={satu("kisah").gambar_url}
                    alt={satu("kisah").gambar_alt}
                    className="h-full w-full object-cover"
                  />
                </div>

                <div className="flex flex-col justify-center gap-10">
                  <div className="flex flex-col gap-2 select-none">
                    <div className="flex items-center gap-2">
                      <div className="h-1 w-3 rounded-full bg-side" />
                      <h3 className="text-side uppercase">
                        {satu("kisah").subjudul}
                      </h3>
                      <div className="h-1 w-3 rounded-full bg-side" />
                    </div>

                    <div className="max-w-md">
                      <h2 className="text-4xl font-extrabold text-quaternary">
                        {satu("kisah").judul}
                      </h2>
                    </div>
                  </div>

                  <div className="flex flex-col items-center justify-center gap-5 text-justify text-sm font-medium text-quaternary select-none">
                    <p className="max-w-md">{satu("kisah").deskripsi}</p>
                    <p className="max-w-md">{satu("kisah").data.paragraf2}</p>
                  </div>
                </div>
              </div>

              <div className="flex flex-row items-center justify-between gap-20">
                <div className="flex h-100 w-100 overflow-hidden rounded-sm">
                  <GambarKonten
                    src={satu("kisah", 1).gambar_url}
                    alt={satu("kisah", 1).gambar_alt}
                    className="h-full w-full object-cover"
                  />
                </div>

                <div className="flex flex-col justify-center gap-10">
                  <div className="flex flex-col gap-2 select-none">
                    <div className="flex items-center gap-2">
                      <div className="h-1 w-3 rounded-full bg-side" />
                      <h3 className="text-side uppercase">
                        {satu("kisah", 1).subjudul}
                      </h3>
                      <div className="h-1 w-3 rounded-full bg-side" />
                    </div>

                    <div className="max-w-md">
                      <h2 className="text-4xl font-extrabold text-quaternary">
                        {satu("kisah", 1).judul}
                      </h2>
                    </div>
                  </div>

                  <div className="flex flex-col items-center justify-center gap-5 text-justify text-sm font-medium text-quaternary select-none">
                    <p className="max-w-md">{satu("kisah", 1).deskripsi}</p>
                    <p className="max-w-md">
                      {satu("kisah", 1).data.paragraf2}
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
// Story //

// Commitment //
function Commitment() {
  const { satu } = useKonten("tentang");
  return (
    <div className="commitment">
      <section id="komitmen" className="pt-36 pb-36">
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="flex items-center justify-center">
              <div className="relative h-fit w-fit">
                <div className="max-w-2xl rounded-md border-2 border-accentThrd bg-tertiary p-5 select-none">
                  <div className="flex flex-col items-center justify-center gap-10">
                    <div className="flex flex-col items-center justify-center">
                      <div className="mb-3 flex items-center justify-center gap-3">
                        <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                        <h3 className="text-sm font-light text-side uppercase">
                          {satu("komitmen_kepala").subjudul}
                        </h3>
                        <div className="h-0.5 w-5 rounded-lg bg-side"></div>
                      </div>

                      <h2 className="max-w-xl text-center text-3xl font-extrabold text-quaternary">
                        {satu("komitmen_kepala").judul}
                      </h2>
                    </div>

                    <div className="flex w-full flex-col items-center justify-center gap-5">
                      <div className="w-full rounded-md border-2 border-primary bg-white p-5">
                        <div className="flex flex-col justify-center gap-3">
                          <h3 className="text-2xl font-extrabold text-side">
                            {satu("komitmen").judul}
                          </h3>

                          <p className="text-xs font-medium text-quaternary">
                            {satu("komitmen").deskripsi}
                          </p>
                        </div>
                      </div>

                      <div className="w-full rounded-md border-2 border-primary bg-white p-5">
                        <div className="flex flex-col justify-center gap-3">
                          <h3 className="text-2xl font-extrabold text-side">
                            {satu("komitmen", 1).judul}
                          </h3>

                          <p className="text-xs font-medium text-quaternary">
                            {satu("komitmen", 1).deskripsi}
                          </p>
                        </div>
                      </div>

                      <div className="w-full rounded-md border-2 border-primary bg-white p-5">
                        <div className="flex flex-col justify-center gap-3">
                          <h3 className="text-2xl font-extrabold text-side">
                            {satu("komitmen", 2).judul}
                          </h3>

                          <p className="text-xs font-medium text-quaternary">
                            {satu("komitmen", 2).deskripsi}
                          </p>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-md bg-primary" />
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
// Commitment //
