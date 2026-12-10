import { useEffect, useRef } from "react";
import { useMedia } from "../../lib/useMedia.js";
import { useInView } from "motion/react";
import { animate, stagger } from "animejs";
import { useKonten } from "../../lib/konten.js";
import GambarKonten from "../components/GambarKonten.jsx";

// About //
export default function About() {
  const { satu } = useKonten("home");
  const sectionRef = useRef(null);

  const isInView = useInView(sectionRef, {
    once: true,
    amount: "some",
    margin: "0px 0px -15% 0px",
  });
  const layarLebar = useMedia("(min-width: 1024px)");
  const sudahAnimasi = useRef(false);

  useEffect(() => {
    if (!sectionRef.current || !isInView || !layarLebar || sudahAnimasi.current)
      return;
    sudahAnimasi.current = true;

    // Title //
    animate(sectionRef.current.querySelector(".s-title"), {
      opacity: [0, 1],
      scaleX: [0, 1],
      delay: 300,
      duration: 600,
      ease: "outElastic(1,1)",
    });

    animate(sectionRef.current.querySelectorAll(".s-t-deco"), {
      opacity: [0, 1],
      scaleY: [0, 1],
      scaleX: [2, 1],
      delay: 600,
      duration: 700,
      ease: "outElastic(1.19,0.66)",
    });

    animate(sectionRef.current.querySelector(".s-t-main"), {
      opacity: [0, 1],
      scaleX: [0, 1],
      scaleY: [1.2, 1],
      delay: 800,
      duration: 600,
      ease: "outElastic(1,1)",
    });

    animate(sectionRef.current.querySelectorAll(".s-t-m-deco"), {
      opacity: [0, 1],
      scaleX: [0, 1],
      delay: 1200,
      duration: 600,
      ease: "outElastic(1,1)",
    });

    animate(sectionRef.current.querySelector(".deco-p1"), {
      x: [-100, 0],
      delay: 1500,
      duration: 600,
      ease: "outBounce",
    });
    animate(sectionRef.current.querySelector(".deco-p2"), {
      x: [100, 0],
      delay: 1500,
      duration: 600,
      ease: "outBounce",
    });
    // Title //

    // History //
    // Title //
    animate(sectionRef.current.querySelector(".h-title"), {
      opacity: [0, 1],
      scaleX: [0, 1],
      delay: 1600,
      duration: 600,
      ease: "outElastic(1,0.46)",

      onComplete: () => {
        animate(sectionRef.current.querySelector(".h-deco"), {
          scaleX: [1, 0],
          duration: 800,
          ease: "inElastic(1,0.36)",

          onComplete: () => {
            animate(sectionRef.current.querySelector(".h-t-deco"), {
              opacity: [0, 1],
              scaleX: [0, 1],
              delay: 200,
              duration: 700,
              ease: "outElastic(1.12,0.46)",

              onComplete: () => {
                animate(sectionRef.current.querySelectorAll(".h-t-deco2"), {
                  opacity: [0, 1],
                  scaleY: [2, 1],
                  scaleX: [0, 1],
                  duration: 600,
                  ease: "outElastic(1,1)",
                });
              },
            });
          },
        });
      },
    });
    // Title //

    // Content //
    animate(sectionRef.current.querySelector(".h-content"), {
      opacity: [0, 1],
      scaleY: [1.3, 1],
      scaleX: [0, 1],
      delay: 2800,
      duration: 700,
      ease: "outElastic(1,1)",

      onComplete: () => {
        animate(sectionRef.current.querySelector(".h-p-box"), {
          x: [0, 7],
          y: [0, -7],
          duration: 700,
          ease: "inOutElastic(1.81,0.93)",
        });
      },
    });

    animate(sectionRef.current.querySelector(".h-parag"), {
      y: [250, 0],
      delay: 4000,
      duration: 700,
      ease: "outElastic(1,1)",

      onComplete: () => {
        animate(sectionRef.current.querySelectorAll(".h-c-deco1"), {
          opacity: [0, 1],
          scaleY: [1.5, 1],
          scaleX: [0, 1],
          delay: stagger(400),
          duration: 700,
          ease: "outElastic(2,1.18)",
        });
        animate(sectionRef.current.querySelectorAll(".h-c-deco2"), {
          opacity: [0, 1],
          scaleY: [1.5, 1],
          scaleX: [0, 1],
          delay: stagger(400, { start: 700 }),
          duration: 700,
          ease: "outElastic(2,1.18)",
        });
      },
    });
    // Content //

    // Image //
    animate(sectionRef.current.querySelector(".swh-img"), {
      opacity: [0, 1],
      scaleX: [0, 1],
      scaleY: [2, 1],
      delay: 3000,
      duration: 700,
      ease: "outElastic(1,1)",

      onComplete: () => {
        animate(sectionRef.current.querySelectorAll(".h-image-deco1"), {
          opacity: [0, 1],
          scaleX: [2, 1],
          scaleY: [0, 1],
          duration: 700,
          ease: "outElastic(1,1)",

          onComplete: () => {
            animate(sectionRef.current.querySelectorAll(".h-image-deco2"), {
              opacity: [0, 1],
              scaleX: [2, 1],
              scaleY: [0, 1],
              duration: 700,
              ease: "outElastic(1,1)",
            });
          },
        });
        animate(sectionRef.current.querySelectorAll(".h-img-deco1"), {
          opacity: [0, 1],
          scaleX: [1.5, 1],
          scaleY: [0, 1],
          delay: stagger(300),
          duration: 700,
          ease: "outElastic(2,1.78)",
        });
        animate(sectionRef.current.querySelectorAll(".h-img-deco2"), {
          opacity: [0, 1],
          scaleX: [0, 1],
          scaleY: [2, 1],
          delay: stagger(300, { start: 600 }),
          duration: 700,
          ease: "outElastic(2,1.78)",
        });
        animate(sectionRef.current.querySelectorAll(".h-img-deco3"), {
          opacity: [0, 1],
          scaleX: [1.5, 1],
          scaleY: [0, 1],
          delay: stagger(300, { start: 1200 }),
          duration: 700,
          ease: "outElastic(2,1.78)",
        });
      },
    });
    // Image //
    // History //
  }, [isInView, layarLebar]);

  return (
    <div className="about" ref={sectionRef}>
      <section id="tentang" className="pt-36 pb-32">
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="mx-auto mb-10 select-none lg:mb-30">
              <div className="mb-3 flex items-center justify-center gap-3">
                <div className="s-t-deco h-0.5 w-5 rounded-lg bg-side lg:opacity-0"></div>
                <h3 className="s-title text-sm font-light text-side uppercase lg:text-lg lg:opacity-0">
                  {satu("tentang").subjudul}
                </h3>
                <div className="s-t-deco h-0.5 w-5 rounded-lg bg-side lg:opacity-0"></div>
              </div>

              <div className="flex items-center justify-center gap-7">
                <div className="hidden md:block">
                  <div className="s-t-m-deco deco-p1 flex gap-2 lg:opacity-0">
                    <div className="h-1 w-2.5 rounded-lg bg-side"></div>
                    <div className="h-1 w-5 rounded-lg bg-side"></div>
                    <div className="h-1 w-10 rounded-lg bg-side"></div>
                  </div>
                </div>

                <h2 className="s-t-main max-w-lg text-center text-3xl font-extrabold text-quaternary lg:max-w-xl lg:text-5xl lg:opacity-0">
                  {satu("tentang").judul}
                </h2>

                <div className="hidden md:block">
                  <div className="s-t-m-deco deco-p2 flex gap-2 lg:opacity-0">
                    <div className="h-1 w-10 rounded-lg bg-side"></div>
                    <div className="h-1 w-5 rounded-lg bg-side"></div>
                    <div className="h-1 w-2.5 rounded-lg bg-side"></div>
                  </div>
                </div>
              </div>
            </div>

            <div className="flex flex-col items-center justify-center gap-10 lg:flex-row lg:gap-12">
              <div className="mx-auto w-full min-w-0 max-w-2xl lg:flex-1">
                <div className="relative mx-auto h-fit w-fit lg:hidden">
                  <div className="mb-5 w-full max-w-md translate-x-3 -translate-y-3 overflow-hidden rounded-sm outline-2 outline-accentThrd">
                    <GambarKonten
                      src={satu("tentang").gambar_url}
                      alt={satu("tentang").gambar_alt}
                      className="w-full object-cover object-center"
                    />
                  </div>

                  <div className="absolute top-0 -z-1 h-full w-full rounded-sm bg-primary" />
                </div>

                <div className="h-title relative mb-5 w-fit lg:mb-10 lg:opacity-0">
                  <div className="relative w-fit">
                    <div className="h-t-deco2 absolute -top-1/5 -left-1/7 -z-1 hidden h-10 w-20 rounded-sm bg-primary/50 lg:block lg:opacity-0" />

                    <h2 className="text-2xl font-extrabold text-accentThrd uppercase lg:text-5xl">
                      {satu("tentang").data.label_sejarah}
                    </h2>

                    <div className="h-t-deco2 absolute -right-1/7 -bottom-1/5 -z-1 hidden h-10 w-30 rounded-sm bg-primary/50 lg:block lg:opacity-0" />

                    <div className="h-t-deco h-1 w-full rounded-full bg-side lg:opacity-0" />
                  </div>

                  <div className="h-deco absolute top-0 hidden h-13 w-full rounded-sm bg-side lg:block" />
                </div>

                <div className="h-content relative h-fit w-full max-w-lg lg:max-w-2xl lg:opacity-0">
                  <div className="h-c-deco1 absolute -top-1/8 -left-1/13 -z-1 hidden h-50 w-40 scale-60 rounded-sm bg-side/50 lg:block lg:opacity-0 xl:scale-100" />
                  <div className="h-c-deco1 absolute -right-1/12 -bottom-1/8 -z-2 hidden h-50 w-40 scale-60 rounded-sm bg-accentThrd/50 lg:block lg:opacity-0 xl:scale-100" />
                  <div className="h-c-deco2 absolute -top-1/9 left-1/2 -z-1 hidden h-2 w-40 scale-60 rounded-sm bg-side/50 lg:block lg:opacity-0 xl:scale-100" />
                  <div className="h-c-deco2 absolute right-1/2 -bottom-1/9 -z-1 hidden h-2 w-40 scale-60 rounded-sm bg-primary/50 lg:block lg:opacity-0 xl:scale-100" />

                  <div className="h-p-box min-h-24 translate-x-1 -translate-y-1 overflow-hidden rounded-sm border-2 border-accentThrd bg-tertiary p-3 shadow-lg lg:min-h-36 lg:translate-x-0 lg:translate-y-0">
                    <p className="h-parag break-words text-justify text-xs font-medium text-quaternary select-none lg:text-sm">
                      {satu("tentang").deskripsi}
                    </p>
                  </div>

                  <div className="absolute top-0 -z-2 h-full w-full rounded-sm bg-primary" />
                </div>
              </div>

              <div className="mx-auto hidden w-full min-w-0 max-w-2xl lg:block lg:flex-1">
                <div className="relative">
                  <div className="swh-img relative col-span-2 row-span-4 w-full max-w-2xl overflow-hidden rounded-sm bg-white select-none lg:opacity-0">
                    <GambarKonten
                      src={satu("tentang").gambar_url}
                      alt={satu("tentang").gambar_alt}
                      className="h-full w-full object-cover object-center"
                    />

                    <div className="h-image-deco2 absolute top-5 left-1/5 z-2 h-2 w-80 rounded-full bg-white/70 lg:opacity-0" />
                    <div className="h-image-deco2 absolute right-1/5 bottom-5 z-2 h-2 w-80 rounded-full bg-white/70 lg:opacity-0" />
                    <div className="h-image-deco1 absolute top-5 right-5 z-2 h-10 w-10 rounded-sm bg-white/70 lg:opacity-0" />
                    <div className="h-image-deco1 absolute bottom-5 left-5 z-2 h-10 w-10 rounded-sm bg-white/70 lg:opacity-0" />
                  </div>

                  <div className="h-img-deco1 absolute -top-1/7 -left-1/8 -z-1 h-60 w-80 rounded-sm bg-linear-to-tr from-primary/70 to-side/70 lg:opacity-0" />
                  <div className="h-img-deco1 absolute -top-1/9 left-1/2 -z-1 h-20 w-20 scale-60 rounded-sm bg-side/70 lg:opacity-0 xl:scale-100" />
                  <div className="h-img-deco2 absolute -top-1/7 -right-1/15 -z-1 h-90 w-40 scale-60 rounded-sm bg-primary/70 lg:opacity-0 xl:scale-100" />
                  <div className="h-img-deco2 absolute -bottom-1/7 left-1/8 -z-1 h-70 w-80 scale-60 rounded-sm bg-tertiary/70 lg:opacity-0 xl:scale-100" />
                  <div className="h-img-deco3 absolute -bottom-1/9 left-1/3 -z-1 h-90 w-80 scale-60 rounded-sm bg-linear-to-tr from-side/70 to-primary/70 lg:opacity-0 xl:scale-100" />
                  <div className="h-img-deco3 absolute -bottom-1/9 -left-1/12 -z-1 h-20 w-20 scale-60 rounded-sm bg-side/70 lg:opacity-0 xl:scale-100" />
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
// About //
