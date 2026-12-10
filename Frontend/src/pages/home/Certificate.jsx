import { useEffect, useRef, useState } from "react";
import { motion, useInView } from "motion/react";
import GambarKonten from "../components/GambarKonten.jsx";
import { animate, stagger } from "animejs";
import { useKonten } from "../../lib/konten.js";
import { potongTeks } from "../../lib/teks.js";

// Certificate //
export default function Certificate() {
  const { satu, daftar } = useKonten("home");
  const sertifikatBeranda = daftar("sertifikasi").slice(0, 4);
  const [isLg, setIsLg] = useState(false);

  useEffect(() => {
    const handleResize = () => setIsLg(window.innerWidth >= 1024);
    handleResize();
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);

  const certCard =
    "relative h-55 w-full max-w-[24rem] lg:max-w-90 overflow-hidden rounded-sm border-2 border-accentThrd bg-tertiary shadow-lg";

  const sectionRef = useRef(null);

  const isInView = useInView(sectionRef, {
    once: true,
    amount: "some",
    margin: "0px 0px -15% 0px",
  });
  const sudahAnimasi = useRef(false);

  useEffect(() => {
    if (!sectionRef.current || !isInView || !isLg || sudahAnimasi.current)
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

    // Certificate //
    animate(sectionRef.current.querySelectorAll(".s-content"), {
      opacity: [0, 1],
      scaleX: [0, 1],
      scaleY: [2, 1],
      delay: stagger(200, { start: 1700 }),
      duration: 1500,
      ease: "inOutElastic(1.86,1.23)",
    });
    // Certificate //
  }, [isInView, isLg]);

  return (
    <div className="certificate" ref={sectionRef}>
      <section id="sertifikat" className="pt-36 pb-50">
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="mx-auto mb-30 select-none">
              <div className="mb-3 flex items-center justify-center gap-3">
                <div className="s-t-deco h-0.5 w-5 rounded-lg bg-side lg:opacity-0"></div>
                <h3 className="s-title text-sm font-light text-side uppercase lg:text-lg lg:opacity-0">
                  {satu("sertifikasi_kepala").subjudul}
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
                  {satu("sertifikasi_kepala").judul}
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
          </div>

          <div className="flex flex-wrap items-center justify-center gap-15">
            <motion.div
              initial="rest"
              whileHover={isLg ? "hover" : "rest"}
              animate="rest"
              className="s-content relative w-full max-w-[24rem] lg:w-[calc((100%-3.75rem)/2)] lg:max-w-90 xl:w-[calc((100%-11.25rem)/4)] lg:opacity-0" style={{ display: sertifikatBeranda[0] ? undefined : "none" }}
            >
              <motion.div
                variants={{
                  rest: {
                    x: 0,
                    y: 0,
                    backgroundColor: "rgba(0, 0, 0, 0)",
                    scaleX: 0,
                    scaleY: 1.5,
                  },
                  hover: {
                    x: 33,
                    y: -33,
                    backgroundColor: "rgba(74, 171, 0, 0.7)",
                    scaleX: 1,
                    scaleY: 1,
                  },
                }}
                transition={{
                  duration: 0.4,
                  ease: "easeInOut",
                  type: "spring",
                  stiffness: 150,
                  damping: 10,
                }}
                className="absolute right-0 z-1 hidden h-25 w-25 items-center justify-center rounded-sm select-none lg:flex"
              >
                <GambarKonten animated
                  variants={{
                    rest: { opacity: 0, scaleX: 0, scaleY: 1.5 },
                    hover: { opacity: 1, scaleX: 1, scaleY: 1 },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 15,
                  }}
                  src={satu("sertifikasi").gambar_url}
                  alt={satu("sertifikasi").gambar_alt}
                  width="50"
                />
              </motion.div>

              <motion.div
                variants={{
                  rest: {
                    x: 0,
                    y: 0,
                    borderColor: isLg ? "#4AAB00" : "#4D2E00",
                  },
                  hover: { x: 10, y: -10, borderColor: "#4D2E00" },
                }}
                transition={{
                  duration: 0.3,
                  ease: "easeInOut",
                  type: "spring",
                  stiffness: 150,
                  damping: 10,
                }}
                className={`${certCard}`}
              >
                <motion.div
                  variants={{
                    rest: { scale: 2.4 },
                    hover: { scale: 0 },
                  }}
                  transition={{
                    duration: 0.2,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 15,
                  }}
                  className="absolute left-1/2 hidden h-54 w-54 -translate-x-1/2 items-center justify-center rounded-full bg-side lg:flex"
                >
                  <GambarKonten
                    src={satu("sertifikasi").gambar_url}
                    alt={satu("sertifikasi").gambar_alt}
                    width="30"
                  />
                </motion.div>

                <div className="mx-auto flex flex-col gap-5 p-5">
                  <div className="flex items-center gap-5 select-none">
                    <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side">
                      <GambarKonten
                        src={satu("sertifikasi").gambar_url}
                        alt={satu("sertifikasi").gambar_alt}
                        width="30"
                      />
                    </div>

                    <h3 className="text-xl font-bold text-accentThrd">
                      {potongTeks(satu("sertifikasi").judul, 40)}
                    </h3>
                  </div>

                  <div className="">
                    <p className="teks-kartu-sertifikat text-sm font-medium text-quaternary lg:text-xs xl:text-sm">
                      {potongTeks(satu("sertifikasi").deskripsi, 80)}
                    </p>
                  </div>
                </div>
              </motion.div>

              <motion.div
                variants={{
                  rest: {
                    x: 5,
                    y: -5,
                    backgroundColor: "rgba(0, 0, 0, 0)",
                    scaleX: 0,
                    scaleY: 1.5,
                  },
                  hover: {
                    x: -16,
                    y: 16,
                    backgroundColor: "rgba(74, 171, 0, 0.8)",
                    scaleX: 1,
                    scaleY: 1,
                  },
                }}
                transition={{
                  duration: 0.4,
                  ease: "easeInOut",
                  type: "spring",
                  stiffness: 150,
                  damping: 10,
                }}
                className="absolute bottom-0 z-1 hidden rounded-sm p-1 px-2 lg:block"
              >
                <motion.p
                  variants={{
                    rest: { opacity: 0 },
                    hover: { opacity: 1 },
                  }}
                  className="text-3xl font-bold text-white uppercase italic"
                >
                  {satu("sertifikasi_kepala").data.lencana}
                </motion.p>
              </motion.div>

              <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary lg:translate-x-0 lg:translate-y-0" />
            </motion.div>

            <motion.div
              initial="rest"
              whileHover={isLg ? "hover" : "rest"}
              animate="rest"
              className="s-content relative w-full max-w-[24rem] lg:w-[calc((100%-3.75rem)/2)] lg:max-w-90 xl:w-[calc((100%-11.25rem)/4)] lg:opacity-0" style={{ display: sertifikatBeranda[1] ? undefined : "none" }}
            >
              <motion.div
                variants={{
                  rest: {
                    x: 0,
                    y: 0,
                    backgroundColor: "rgba(0, 0, 0, 0)",
                    scaleX: 0,
                    scaleY: 1.5,
                  },
                  hover: {
                    x: 33,
                    y: -33,
                    backgroundColor: "rgba(74, 171, 0, 0.7)",
                    scaleX: 1,
                    scaleY: 1,
                  },
                }}
                transition={{
                  duration: 0.4,
                  ease: "easeInOut",
                  type: "spring",
                  stiffness: 150,
                  damping: 10,
                }}
                className="absolute right-0 z-1 hidden h-25 w-25 items-center justify-center rounded-sm select-none lg:flex"
              >
                <GambarKonten animated
                  variants={{
                    rest: { opacity: 0, scaleX: 0, scaleY: 1.5 },
                    hover: { opacity: 1, scaleX: 1, scaleY: 1 },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 15,
                  }}
                  src={satu("sertifikasi", 1).gambar_url}
                  alt={satu("sertifikasi", 1).gambar_alt}
                  width="40"
                />
              </motion.div>

              <motion.div
                variants={{
                  rest: {
                    x: 0,
                    y: 0,
                    borderColor: isLg ? "#4AAB00" : "#4D2E00",
                  },
                  hover: { x: 10, y: -10, borderColor: "#4D2E00" },
                }}
                transition={{
                  duration: 0.3,
                  ease: "easeInOut",
                  type: "spring",
                  stiffness: 150,
                  damping: 10,
                }}
                className={`${certCard}`}
              >
                <motion.div
                  variants={{
                    rest: { scale: 2.4 },
                    hover: { scale: 0 },
                  }}
                  transition={{
                    duration: 0.2,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 15,
                  }}
                  className="absolute left-1/2 hidden h-54 w-54 -translate-x-1/2 items-center justify-center rounded-full bg-side lg:flex"
                >
                  <GambarKonten
                    src={satu("sertifikasi", 1).gambar_url}
                    alt={satu("sertifikasi", 1).gambar_alt}
                    width="30"
                  />
                </motion.div>

                <div className="mx-auto flex flex-col gap-5 p-5">
                  <div className="flex items-center gap-5 select-none">
                    <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side">
                      <GambarKonten
                        src={satu("sertifikasi", 1).gambar_url}
                        alt={satu("sertifikasi", 1).gambar_alt}
                        width="20"
                      />
                    </div>

                    <h3 className="text-xl font-bold text-accentThrd">
                      {potongTeks(satu("sertifikasi", 1).judul, 40)}
                    </h3>
                  </div>

                  <div className="">
                    <p className="teks-kartu-sertifikat text-sm font-medium text-quaternary lg:text-xs xl:text-sm">
                      {potongTeks(satu("sertifikasi", 1).deskripsi, 80)}
                    </p>
                  </div>
                </div>
              </motion.div>

              <motion.div
                variants={{
                  rest: {
                    x: 5,
                    y: -5,
                    backgroundColor: "rgba(0, 0, 0, 0)",
                    scaleX: 0,
                    scaleY: 1.5,
                  },
                  hover: {
                    x: -16,
                    y: 16,
                    backgroundColor: "rgba(74, 171, 0, 0.8)",
                    scaleX: 1,
                    scaleY: 1,
                  },
                }}
                transition={{
                  duration: 0.4,
                  ease: "easeInOut",
                  type: "spring",
                  stiffness: 150,
                  damping: 10,
                }}
                className="absolute bottom-0 z-1 hidden rounded-sm p-1 px-2 lg:block"
              >
                <motion.p
                  variants={{
                    rest: { opacity: 0 },
                    hover: { opacity: 1 },
                  }}
                  className="text-3xl font-bold text-white uppercase italic"
                >
                  {satu("sertifikasi_kepala").data.lencana}
                </motion.p>
              </motion.div>

              <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary lg:translate-x-0 lg:translate-y-0" />
            </motion.div>

            <motion.div
              initial="rest"
              whileHover={isLg ? "hover" : "rest"}
              animate="rest"
              className="s-content relative w-full max-w-[24rem] lg:w-[calc((100%-3.75rem)/2)] lg:max-w-90 xl:w-[calc((100%-11.25rem)/4)] lg:opacity-0" style={{ display: sertifikatBeranda[2] ? undefined : "none" }}
            >
              <motion.div
                variants={{
                  rest: {
                    x: 0,
                    y: 0,
                    backgroundColor: "rgba(0, 0, 0, 0)",
                    scaleX: 0,
                    scaleY: 1.5,
                  },
                  hover: {
                    x: 33,
                    y: -33,
                    backgroundColor: "rgba(74, 171, 0, 0.7)",
                    scaleX: 1,
                    scaleY: 1,
                  },
                }}
                transition={{
                  duration: 0.4,
                  ease: "easeInOut",
                  type: "spring",
                  stiffness: 150,
                  damping: 10,
                }}
                className="absolute right-0 z-1 hidden h-25 w-25 items-center justify-center rounded-sm select-none lg:flex"
              >
                <GambarKonten animated
                  variants={{
                    rest: { opacity: 0, scaleX: 0, scaleY: 1.5 },
                    hover: { opacity: 1, scaleX: 1, scaleY: 1 },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 15,
                  }}
                  src={satu("sertifikasi", 2).gambar_url}
                  alt={satu("sertifikasi", 2).gambar_alt}
                  width="70"
                />
              </motion.div>

              <motion.div
                variants={{
                  rest: {
                    x: 0,
                    y: 0,
                    borderColor: isLg ? "#4AAB00" : "#4D2E00",
                  },
                  hover: { x: 10, y: -10, borderColor: "#4D2E00" },
                }}
                transition={{
                  duration: 0.3,
                  ease: "easeInOut",
                  type: "spring",
                  stiffness: 150,
                  damping: 10,
                }}
                className={`${certCard}`}
              >
                <motion.div
                  variants={{
                    rest: { scale: 2.4 },
                    hover: { scale: 0 },
                  }}
                  transition={{
                    duration: 0.2,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 15,
                  }}
                  className="absolute left-1/2 hidden h-54 w-54 -translate-x-1/2 items-center justify-center rounded-full bg-side lg:flex"
                >
                  <GambarKonten
                    src={satu("sertifikasi", 2).gambar2_url}
                    alt={satu("sertifikasi", 2).gambar2_alt}
                    width="40"
                  />
                </motion.div>

                <div className="mx-auto flex flex-col gap-5 p-5">
                  <div className="flex items-center gap-5 select-none">
                    <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side">
                      <GambarKonten
                        src={satu("sertifikasi", 2).gambar2_url}
                        alt={satu("sertifikasi", 2).gambar2_alt}
                        width="30"
                      />
                    </div>

                    <h3 className="text-xl font-bold text-accentThrd">
                      {potongTeks(satu("sertifikasi", 2).judul, 40)}
                    </h3>
                  </div>

                  <div className="">
                    <p className="teks-kartu-sertifikat text-sm font-medium text-quaternary lg:text-xs xl:text-sm">
                      {potongTeks(satu("sertifikasi", 2).deskripsi, 80)}
                    </p>
                  </div>
                </div>
              </motion.div>

              <motion.div
                variants={{
                  rest: {
                    x: 5,
                    y: -5,
                    backgroundColor: "rgba(0, 0, 0, 0)",
                    scaleX: 0,
                    scaleY: 1.5,
                  },
                  hover: {
                    x: -16,
                    y: 16,
                    backgroundColor: "rgba(74, 171, 0, 0.8)",
                    scaleX: 1,
                    scaleY: 1,
                  },
                }}
                transition={{
                  duration: 0.4,
                  ease: "easeInOut",
                  type: "spring",
                  stiffness: 150,
                  damping: 10,
                }}
                className="absolute bottom-0 z-1 hidden rounded-sm p-1 px-2 lg:block"
              >
                <motion.p
                  variants={{
                    rest: { opacity: 0 },
                    hover: { opacity: 1 },
                  }}
                  className="text-3xl font-bold text-white uppercase italic"
                >
                  {satu("sertifikasi_kepala").data.lencana}
                </motion.p>
              </motion.div>

              <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary lg:translate-x-0 lg:translate-y-0" />
            </motion.div>

            <motion.div
              initial="rest"
              whileHover={isLg ? "hover" : "rest"}
              animate="rest"
              className="s-content relative w-full max-w-[24rem] lg:w-[calc((100%-3.75rem)/2)] lg:max-w-90 xl:w-[calc((100%-11.25rem)/4)] lg:opacity-0" style={{ display: sertifikatBeranda[3] ? undefined : "none" }}
            >
              <motion.div
                variants={{
                  rest: {
                    x: 0,
                    y: 0,
                    backgroundColor: "rgba(0, 0, 0, 0)",
                    scaleX: 0,
                    scaleY: 1.5,
                  },
                  hover: {
                    x: 33,
                    y: -33,
                    backgroundColor: "rgba(74, 171, 0, 0.7)",
                    scaleX: 1,
                    scaleY: 1,
                  },
                }}
                transition={{
                  duration: 0.4,
                  ease: "easeInOut",
                  type: "spring",
                  stiffness: 150,
                  damping: 10,
                }}
                className="absolute right-0 z-1 hidden h-25 w-25 items-center justify-center rounded-sm select-none lg:flex"
              >
                <GambarKonten animated
                  variants={{
                    rest: { opacity: 0, scaleX: 0, scaleY: 1.5 },
                    hover: { opacity: 1, scaleX: 1, scaleY: 1 },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 15,
                  }}
                  src={satu("sertifikasi", 3).gambar_url}
                  alt={satu("sertifikasi", 3).gambar_alt}
                  width="70"
                />
              </motion.div>

              <motion.div
                variants={{
                  rest: {
                    x: 0,
                    y: 0,
                    borderColor: isLg ? "#4AAB00" : "#4D2E00",
                  },
                  hover: { x: 10, y: -10, borderColor: "#4D2E00" },
                }}
                transition={{
                  duration: 0.3,
                  ease: "easeInOut",
                  type: "spring",
                  stiffness: 150,
                  damping: 10,
                }}
                className={`${certCard}`}
              >
                <motion.div
                  variants={{
                    rest: { scale: 2.4 },
                    hover: { scale: 0 },
                  }}
                  transition={{
                    duration: 0.2,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 15,
                  }}
                  className="absolute left-1/2 hidden h-54 w-54 -translate-x-1/2 items-center justify-center rounded-full bg-side lg:flex"
                >
                  <GambarKonten
                    src={satu("sertifikasi", 3).gambar_url}
                    alt={satu("sertifikasi", 3).gambar_alt}
                    width="50"
                  />
                </motion.div>

                <div className="mx-auto flex flex-col gap-5 p-5">
                  <div className="flex items-center gap-5 select-none">
                    <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side">
                      <GambarKonten
                        src={satu("sertifikasi", 3).gambar_url}
                        alt={satu("sertifikasi", 3).gambar_alt}
                        width="40"
                      />
                    </div>

                    <h3 className="text-xl font-bold text-accentThrd">
                      {potongTeks(satu("sertifikasi", 3).judul, 40)}
                    </h3>
                  </div>

                  <div className="">
                    <p className="teks-kartu-sertifikat text-sm font-medium text-quaternary lg:text-xs xl:text-sm">
                      {potongTeks(satu("sertifikasi", 3).deskripsi, 80)}
                    </p>
                  </div>
                </div>
              </motion.div>

              <motion.div
                variants={{
                  rest: {
                    x: 5,
                    y: -5,
                    backgroundColor: "rgba(0, 0, 0, 0)",
                    scaleX: 0,
                    scaleY: 1.5,
                  },
                  hover: {
                    x: -16,
                    y: 16,
                    backgroundColor: "rgba(74, 171, 0, 0.8)",
                    scaleX: 1,
                    scaleY: 1,
                  },
                }}
                transition={{
                  duration: 0.4,
                  ease: "easeInOut",
                  type: "spring",
                  stiffness: 150,
                  damping: 10,
                }}
                className="absolute bottom-0 z-1 hidden rounded-sm p-1 px-2 lg:block"
              >
                <motion.p
                  variants={{
                    rest: { opacity: 0 },
                    hover: { opacity: 1 },
                  }}
                  className="text-3xl font-bold text-white uppercase italic"
                >
                  {satu("sertifikasi_kepala").data.lencana}
                </motion.p>
              </motion.div>

              <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary lg:translate-x-0 lg:translate-y-0" />
            </motion.div>
          </div>
        </div>
      </section>
    </div>
  );
}
// Certificate //
