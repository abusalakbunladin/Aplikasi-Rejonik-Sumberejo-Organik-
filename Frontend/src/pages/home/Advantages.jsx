import { useEffect, useRef, useState } from "react";
import { motion, useInView } from "motion/react";
import GambarKonten from "../components/GambarKonten.jsx";
import { animate, stagger } from "animejs";
import { useKonten } from "../../lib/konten.js";

// Advantages //
export default function Advantages() {
  const { satu } = useKonten("home");
  const [isLg, setIsLg] = useState(false);

  useEffect(() => {
    const handleResize = () => setIsLg(window.innerWidth >= 1024);
    handleResize();
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);

  const advanCard =
    "w-full max-w-[24rem] h-50 bg-tertiary rounded-sm border-2 relative overflow-hidden";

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

    // Advantages //
    animate(sectionRef.current.querySelectorAll(".advan-anim"), {
      opacity: [0, 1],
      scale: [0, 1],
      delay: stagger(200, { start: 1800 }),
      duration: 1000,
      ease: "outElastic(1,0.55)",
    });
    // Advantages //

    // Deco //
    animate(sectionRef.current.querySelectorAll(".deco"), {
      opacity: [0, 1],
      scale: [0, 1],
      delay: 3000,
      duration: 600,
      ease: "outElastic(1,1)",
    });

    // Deco A1 //
    animate(sectionRef.current.querySelector(".deco-a1a"), {
      scaleX: [0, 1],
      x: [0, -100],
      opacity: [0, 1],
      delay: 3000,
      duration: 600,

      onComplete: () => {
        animate(sectionRef.current.querySelector(".deco-a1a"), {
          x: [-100, 0],
          duration: 400,
          ease: "outBounce",
        });
      },
    });
    animate(sectionRef.current.querySelector(".deco-a1b"), {
      scaleX: [0, 1],
      x: [0, 100],
      opacity: [0, 1],
      delay: 3000,
      duration: 600,

      onComplete: () => {
        animate(sectionRef.current.querySelector(".deco-a1b"), {
          x: [100, 0],
          duration: 400,
          ease: "outBounce",
        });
      },
    });
    // Deco A1 //

    // Deco A2 //
    animate(sectionRef.current.querySelector(".deco-a2a"), {
      scaleX: [0, 1],
      x: [0, -200],
      opacity: [0, 1],
      delay: 3500,
      duration: 600,

      onComplete: () => {
        animate(sectionRef.current.querySelector(".deco-a2a"), {
          x: [-200, 0],
          duration: 400,
          ease: "outBounce",
        });
      },
    });
    animate(sectionRef.current.querySelector(".deco-a2b"), {
      scaleX: [0, 1],
      x: [0, 200],
      opacity: [0, 1],
      delay: 3500,
      duration: 600,

      onComplete: () => {
        animate(sectionRef.current.querySelector(".deco-a2b"), {
          x: [200, 0],
          duration: 400,
          ease: "outBounce",
        });
      },
    });
    // Deco A2 //

    // Deco A3 //
    animate(sectionRef.current.querySelector(".deco-a3a"), {
      scaleX: [0, 1],
      x: [0, -300],
      opacity: [0, 1],
      delay: 4000,
      duration: 600,

      onComplete: () => {
        animate(sectionRef.current.querySelector(".deco-a3a"), {
          x: [-300, 0],
          duration: 400,
          ease: "outBounce",
        });
      },
    });
    animate(sectionRef.current.querySelector(".deco-a3b"), {
      scaleX: [0, 1],
      x: [0, 300],
      opacity: [0, 1],
      delay: 4000,
      duration: 600,

      onComplete: () => {
        animate(sectionRef.current.querySelector(".deco-a3b"), {
          x: [300, 0],
          duration: 400,
          ease: "outBounce",
        });
      },
    });
    // Deco A3 //
    // Deco //
  }, [isInView, isLg]);

  return (
    <div className="advantages" ref={sectionRef}>
      <section id="keunggulan" className="relative bg-side/40 pt-36 pb-20">
        <div className="container mx-auto mb-20">
          <div className="w-full px-10">
            <div className="mx-auto mb-30 select-none">
              <div className="mb-3 flex items-center justify-center gap-3">
                <div className="s-t-deco h-0.5 w-5 rounded-lg bg-side lg:opacity-0"></div>
                <h3 className="s-title text-sm font-light text-side uppercase lg:text-lg lg:opacity-0">
                  {satu("keunggulan_kepala").subjudul}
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

                <h2 className="s-t-main max-w-lg text-3xl font-extrabold text-quaternary lg:text-5xl lg:opacity-0">
                  {satu("keunggulan_kepala").judul}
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

            <div className="grid grid-cols-1 justify-items-center gap-10 select-none lg:grid-cols-2 xl:grid-cols-3">
              <motion.div
                initial="rest"
                whileHover={isLg ? "hover" : "rest"}
                animate="rest"
                className="advan-anim group relative w-full max-w-[24rem] lg:opacity-0"
              >
                <motion.div
                  variants={{
                    rest: {
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      x: 0,
                      y: 0,
                      scaleX: 0,
                      scaleY: 1.5,
                    },
                    hover: {
                      backgroundColor: "rgba(74, 171, 0, 0.5)",
                      x: 36,
                      y: -36,
                      scaleX: 1,
                      scaleY: 1,
                    },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 15,
                  }}
                  className="absolute right-0 z-2 hidden h-30 w-30 items-center justify-center rounded-sm lg:flex lg:scale-70 xl:scale-100"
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
                    src={satu("keunggulan").gambar_url}
                    alt={satu("keunggulan").gambar_alt}
                    width="100"
                  />
                </motion.div>

                <motion.div
                  variants={{
                    rest: {
                      x: 0,
                      y: 0,
                      borderColor: isLg ? "#4AAB00" : "#4D2E00",
                    },
                    hover: { x: 15, y: -15, borderColor: "#4D2E00" },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 100,
                    damping: 10,
                  }}
                  className={`${advanCard}`}
                >
                  <motion.div
                    variants={{
                      rest: { scale: 2.3 },
                      hover: { scale: 0 },
                    }}
                    transition={{
                      duration: 0.3,
                      ease: "easeInOut",
                      type: "spring",
                      stiffness: 100,
                      damping: 15,
                    }}
                    className="absolute top-1/2 left-1/2 z-2 hidden h-49 w-49 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-side lg:flex"
                  >
                    <GambarKonten
                      src={satu("keunggulan").gambar_url}
                      alt={satu("keunggulan").gambar_alt}
                      width="50"
                    />
                  </motion.div>

                  <div className="h-full w-full p-5">
                    <div className="mb-5 flex items-center gap-5">
                      <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side">
                        <GambarKonten
                          src={satu("keunggulan").gambar_url}
                          alt={satu("keunggulan").gambar_alt}
                          width="40"
                        />
                      </div>

                      <h3 className="font-extrabold text-accentThrd">
                        {satu("keunggulan").judul}
                      </h3>
                    </div>

                    <div>
                      <p className="text-xs font-medium text-slate-500">
                        {satu("keunggulan").deskripsi}
                      </p>
                    </div>
                  </div>
                </motion.div>

                <motion.div
                  variants={{
                    rest: {
                      x: 0,
                      y: -40,
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      scaleX: 0,
                      scaleY: 1.5,
                    },
                    hover: {
                      x: -20,
                      y: -28,
                      backgroundColor: "rgba(74, 171, 0, 0.5)",
                      scaleX: 1,
                      scaleY: 1,
                    },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 10,
                  }}
                  className="absolute z-2 hidden h-10 w-40 rounded-sm lg:block"
                />

                <div className="absolute -z-1 h-50 w-full max-w-sm top-0 rounded-sm bg-primary -translate-x-3 translate-y-3 lg:translate-x-0 lg:translate-y-0"></div>
              </motion.div>

              <motion.div
                initial="rest"
                whileHover={isLg ? "hover" : "rest"}
                animate="rest"
                className="advan-anim group relative w-full max-w-[24rem] lg:opacity-0"
              >
                <motion.div
                  variants={{
                    rest: {
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      x: 0,
                      y: 0,
                      scaleX: 0,
                      scaleY: 1.5,
                    },
                    hover: {
                      backgroundColor: "rgba(74, 171, 0, 0.5)",
                      x: 36,
                      y: -36,
                      scaleX: 1,
                      scaleY: 1,
                    },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 15,
                  }}
                  className="absolute right-0 z-2 hidden h-30 w-30 items-center justify-center rounded-sm lg:flex lg:scale-70 xl:scale-100"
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
                    src={satu("keunggulan", 1).gambar_url}
                    alt={satu("keunggulan", 1).gambar_alt}
                    width="100"
                  />
                </motion.div>

                <motion.div
                  variants={{
                    rest: {
                      x: 0,
                      y: 0,
                      borderColor: isLg ? "#4AAB00" : "#4D2E00",
                    },
                    hover: { x: 15, y: -15, borderColor: "#4D2E00" },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 100,
                    damping: 10,
                  }}
                  className={`${advanCard}`}
                >
                  <motion.div
                    variants={{
                      rest: { scale: 2.3 },
                      hover: { scale: 0 },
                    }}
                    transition={{
                      duration: 0.3,
                      ease: "easeInOut",
                      type: "spring",
                      stiffness: 100,
                      damping: 15,
                    }}
                    className="absolute top-1/2 left-1/2 z-2 hidden h-49 w-49 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-side lg:flex"
                  >
                    <GambarKonten
                      src={satu("keunggulan", 1).gambar_url}
                      alt={satu("keunggulan", 1).gambar_alt}
                      width="50"
                    />
                  </motion.div>

                  <div className="h-full w-full p-5">
                    <div className="mb-5 flex items-center gap-5">
                      <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side">
                        <GambarKonten
                          src={satu("keunggulan", 1).gambar_url}
                          alt={satu("keunggulan", 1).gambar_alt}
                          width="40"
                        />
                      </div>

                      <h3 className="font-extrabold text-accentThrd">
                        {satu("keunggulan", 1).judul}
                      </h3>
                    </div>

                    <div>
                      <p className="text-xs font-medium text-slate-500">
                        {satu("keunggulan", 1).deskripsi}
                      </p>
                    </div>
                  </div>
                </motion.div>

                <motion.div
                  variants={{
                    rest: {
                      x: 0,
                      y: -40,
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      scaleX: 0,
                      scaleY: 1.5,
                    },
                    hover: {
                      x: -20,
                      y: -28,
                      backgroundColor: "rgba(74, 171, 0, 0.5)",
                      scaleX: 1,
                      scaleY: 1,
                    },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 10,
                  }}
                  className="absolute z-2 hidden h-10 w-40 rounded-sm lg:block"
                />

                <div className="absolute -z-1 h-50 w-full max-w-sm top-0 rounded-sm bg-primary -translate-x-3 translate-y-3 lg:translate-x-0 lg:translate-y-0"></div>
              </motion.div>

              <motion.div
                initial="rest"
                whileHover={isLg ? "hover" : "rest"}
                animate="rest"
                className="advan-anim group relative w-full max-w-[24rem] lg:opacity-0"
              >
                <motion.div
                  variants={{
                    rest: {
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      x: 0,
                      y: 0,
                      scaleX: 0,
                      scaleY: 1.5,
                    },
                    hover: {
                      backgroundColor: "rgba(74, 171, 0, 0.5)",
                      x: 36,
                      y: -36,
                      scaleX: 1,
                      scaleY: 1,
                    },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 15,
                  }}
                  className="absolute right-0 z-2 hidden h-30 w-30 items-center justify-center rounded-sm lg:flex lg:scale-70 xl:scale-100"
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
                    src={satu("keunggulan", 2).gambar_url}
                    alt={satu("keunggulan", 2).gambar_alt}
                    width="100"
                  />
                </motion.div>

                <motion.div
                  variants={{
                    rest: {
                      x: 0,
                      y: 0,
                      borderColor: isLg ? "#4AAB00" : "#4D2E00",
                    },
                    hover: { x: 15, y: -15, borderColor: "#4D2E00" },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 100,
                    damping: 10,
                  }}
                  className={`${advanCard}`}
                >
                  <motion.div
                    variants={{
                      rest: { scale: 2.3 },
                      hover: { scale: 0 },
                    }}
                    transition={{
                      duration: 0.3,
                      ease: "easeInOut",
                      type: "spring",
                      stiffness: 100,
                      damping: 15,
                    }}
                    className="absolute top-1/2 left-1/2 z-2 hidden h-49 w-49 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-side lg:flex"
                  >
                    <GambarKonten
                      src={satu("keunggulan", 2).gambar_url}
                      alt={satu("keunggulan", 2).gambar_alt}
                      width="50"
                    />
                  </motion.div>

                  <div className="h-full w-full p-5">
                    <div className="mb-5 flex items-center gap-5">
                      <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side">
                        <GambarKonten
                          src={satu("keunggulan", 2).gambar_url}
                          alt={satu("keunggulan", 2).gambar_alt}
                          width="40"
                        />
                      </div>

                      <h3 className="font-extrabold text-accentThrd">
                        {satu("keunggulan", 2).judul}
                      </h3>
                    </div>

                    <div>
                      <p className="text-xs font-medium text-slate-500">
                        {satu("keunggulan", 2).deskripsi}
                      </p>
                    </div>
                  </div>
                </motion.div>

                <motion.div
                  variants={{
                    rest: {
                      x: 0,
                      y: -40,
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      scaleX: 0,
                      scaleY: 1.5,
                    },
                    hover: {
                      x: -20,
                      y: -28,
                      backgroundColor: "rgba(74, 171, 0, 0.5)",
                      scaleX: 1,
                      scaleY: 1,
                    },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 10,
                  }}
                  className="absolute z-2 hidden h-10 w-40 rounded-sm lg:block"
                />

                <div className="absolute -z-1 h-50 w-full max-w-sm top-0 rounded-sm bg-primary -translate-x-3 translate-y-3 lg:translate-x-0 lg:translate-y-0"></div>
              </motion.div>

              <motion.div
                initial="rest"
                whileHover={isLg ? "hover" : "rest"}
                animate="rest"
                className="advan-anim group relative w-full max-w-[24rem] lg:opacity-0"
              >
                <motion.div
                  variants={{
                    rest: {
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      x: 0,
                      y: 0,
                      scaleX: 0,
                      scaleY: 1.5,
                    },
                    hover: {
                      backgroundColor: "rgba(74, 171, 0, 0.5)",
                      x: 36,
                      y: -36,
                      scaleX: 1,
                      scaleY: 1,
                    },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 15,
                  }}
                  className="absolute right-0 z-2 hidden h-30 w-30 items-center justify-center rounded-sm lg:flex lg:scale-70 xl:scale-100"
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
                    src={satu("keunggulan", 3).gambar_url}
                    alt={satu("keunggulan", 3).gambar_alt}
                    width="100"
                  />
                </motion.div>

                <motion.div
                  variants={{
                    rest: {
                      x: 0,
                      y: 0,
                      borderColor: isLg ? "#4AAB00" : "#4D2E00",
                    },
                    hover: { x: 15, y: -15, borderColor: "#4D2E00" },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 100,
                    damping: 10,
                  }}
                  className={`${advanCard}`}
                >
                  <motion.div
                    variants={{
                      rest: { scale: 2.3 },
                      hover: { scale: 0 },
                    }}
                    transition={{
                      duration: 0.3,
                      ease: "easeInOut",
                      type: "spring",
                      stiffness: 100,
                      damping: 15,
                    }}
                    className="absolute top-1/2 left-1/2 z-2 hidden h-49 w-49 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-side lg:flex"
                  >
                    <GambarKonten
                      src={satu("keunggulan", 3).gambar_url}
                      alt={satu("keunggulan", 3).gambar_alt}
                      width="50"
                    />
                  </motion.div>

                  <div className="h-full w-full p-5">
                    <div className="mb-5 flex items-center gap-5">
                      <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side">
                        <GambarKonten
                          src={satu("keunggulan", 3).gambar_url}
                          alt={satu("keunggulan", 3).gambar_alt}
                          width="40"
                        />
                      </div>

                      <h3 className="font-extrabold text-accentThrd">
                        {satu("keunggulan", 3).judul}
                      </h3>
                    </div>

                    <div>
                      <p className="text-xs font-medium text-slate-500">
                        {satu("keunggulan", 3).deskripsi}
                      </p>
                    </div>
                  </div>
                </motion.div>

                <motion.div
                  variants={{
                    rest: {
                      x: 0,
                      y: -40,
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      scaleX: 0,
                      scaleY: 1.5,
                    },
                    hover: {
                      x: -20,
                      y: -28,
                      backgroundColor: "rgba(74, 171, 0, 0.5)",
                      scaleX: 1,
                      scaleY: 1,
                    },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 10,
                  }}
                  className="absolute z-2 hidden h-10 w-40 rounded-sm lg:block"
                />

                <div className="absolute -z-1 h-50 w-full max-w-sm top-0 rounded-sm bg-primary -translate-x-3 translate-y-3 lg:translate-x-0 lg:translate-y-0"></div>
              </motion.div>

              <motion.div
                initial="rest"
                whileHover={isLg ? "hover" : "rest"}
                animate="rest"
                className="advan-anim group relative w-full max-w-[24rem] lg:opacity-0"
              >
                <motion.div
                  variants={{
                    rest: {
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      x: 0,
                      y: 0,
                      scaleX: 0,
                      scaleY: 1.5,
                    },
                    hover: {
                      backgroundColor: "rgba(74, 171, 0, 0.5)",
                      x: 36,
                      y: -36,
                      scaleX: 1,
                      scaleY: 1,
                    },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 15,
                  }}
                  className="absolute right-0 z-2 hidden h-30 w-30 items-center justify-center rounded-sm lg:flex lg:scale-70 xl:scale-100"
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
                    src={satu("keunggulan", 4).gambar_url}
                    alt={satu("keunggulan", 4).gambar_alt}
                    width="100"
                  />
                </motion.div>

                <motion.div
                  variants={{
                    rest: {
                      x: 0,
                      y: 0,
                      borderColor: isLg ? "#4AAB00" : "#4D2E00",
                    },
                    hover: { x: 15, y: -15, borderColor: "#4D2E00" },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 100,
                    damping: 10,
                  }}
                  className={`${advanCard}`}
                >
                  <motion.div
                    variants={{
                      rest: { scale: 2.3 },
                      hover: { scale: 0 },
                    }}
                    transition={{
                      duration: 0.3,
                      ease: "easeInOut",
                      type: "spring",
                      stiffness: 100,
                      damping: 15,
                    }}
                    className="absolute top-1/2 left-1/2 z-2 hidden h-49 w-49 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-side lg:flex"
                  >
                    <GambarKonten
                      src={satu("keunggulan", 4).gambar_url}
                      alt={satu("keunggulan", 4).gambar_alt}
                      width="50"
                    />
                  </motion.div>

                  <div className="h-full w-full p-5">
                    <div className="mb-5 flex items-center gap-5">
                      <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side">
                        <GambarKonten
                          src={satu("keunggulan", 4).gambar_url}
                          alt={satu("keunggulan", 4).gambar_alt}
                          width="40"
                        />
                      </div>

                      <h3 className="font-extrabold text-accentThrd">
                        {satu("keunggulan", 4).judul}
                      </h3>
                    </div>

                    <div>
                      <p className="text-xs font-medium text-slate-500">
                        {satu("keunggulan", 4).deskripsi}
                      </p>
                    </div>
                  </div>
                </motion.div>

                <motion.div
                  variants={{
                    rest: {
                      x: 0,
                      y: -40,
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      scaleX: 0,
                      scaleY: 1.5,
                    },
                    hover: {
                      x: -20,
                      y: -28,
                      backgroundColor: "rgba(74, 171, 0, 0.5)",
                      scaleX: 1,
                      scaleY: 1,
                    },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 10,
                  }}
                  className="absolute z-2 hidden h-10 w-40 rounded-sm lg:block"
                />

                <div className="absolute -z-1 h-50 w-full max-w-sm top-0 rounded-sm bg-primary -translate-x-3 translate-y-3 lg:translate-x-0 lg:translate-y-0"></div>
              </motion.div>

              <motion.div
                initial="rest"
                whileHover={isLg ? "hover" : "rest"}
                animate="rest"
                className="advan-anim group relative w-full max-w-[24rem] lg:opacity-0"
              >
                <motion.div
                  variants={{
                    rest: {
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      x: 0,
                      y: 0,
                      scaleX: 0,
                      scaleY: 1.5,
                    },
                    hover: {
                      backgroundColor: "rgba(74, 171, 0, 0.5)",
                      x: 36,
                      y: -36,
                      scaleX: 1,
                      scaleY: 1,
                    },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 15,
                  }}
                  className="absolute right-0 z-2 hidden h-30 w-30 items-center justify-center rounded-sm lg:flex lg:scale-70 xl:scale-100"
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
                    src={satu("keunggulan", 5).gambar_url}
                    alt={satu("keunggulan", 5).gambar_alt}
                    width="100"
                  />
                </motion.div>

                <motion.div
                  variants={{
                    rest: {
                      x: 0,
                      y: 0,
                      borderColor: isLg ? "#4AAB00" : "#4D2E00",
                    },
                    hover: { x: 15, y: -15, borderColor: "#4D2E00" },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 100,
                    damping: 10,
                  }}
                  className={`${advanCard}`}
                >
                  <motion.div
                    variants={{
                      rest: { scale: 2.3 },
                      hover: { scale: 0 },
                    }}
                    transition={{
                      duration: 0.3,
                      ease: "easeInOut",
                      type: "spring",
                      stiffness: 100,
                      damping: 15,
                    }}
                    className="absolute top-1/2 left-1/2 z-2 hidden h-49 w-49 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-side lg:flex"
                  >
                    <GambarKonten
                      src={satu("keunggulan", 5).gambar_url}
                      alt={satu("keunggulan", 5).gambar_alt}
                      width="50"
                    />
                  </motion.div>

                  <div className="h-full w-full p-5">
                    <div className="mb-5 flex items-center gap-5">
                      <div className="flex h-15 w-15 items-center justify-center rounded-full bg-side">
                        <GambarKonten
                          src={satu("keunggulan", 5).gambar_url}
                          alt={satu("keunggulan", 5).gambar_alt}
                          width="40"
                        />
                      </div>

                      <h3 className="font-extrabold text-accentThrd">
                        {satu("keunggulan", 5).judul}
                      </h3>
                    </div>

                    <div>
                      <p className="text-xs font-medium text-slate-500">
                        {satu("keunggulan", 5).deskripsi}
                      </p>
                    </div>
                  </div>
                </motion.div>

                <motion.div
                  variants={{
                    rest: {
                      x: 0,
                      y: -40,
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      scaleX: 0,
                      scaleY: 1.5,
                    },
                    hover: {
                      x: -20,
                      y: -28,
                      backgroundColor: "rgba(74, 171, 0, 0.5)",
                      scaleX: 1,
                      scaleY: 1,
                    },
                  }}
                  transition={{
                    duration: 0.3,
                    ease: "easeInOut",
                    type: "spring",
                    stiffness: 150,
                    damping: 10,
                  }}
                  className="absolute z-2 hidden h-10 w-40 rounded-sm lg:block"
                />

                <div className="absolute -z-1 h-50 w-full max-w-sm top-0 rounded-sm bg-primary -translate-x-3 translate-y-3 lg:translate-x-0 lg:translate-y-0"></div>
              </motion.div>
            </div>
          </div>
        </div>

        <div className="hidden items-center justify-center gap-3 lg:flex">
          <div className="deco-a3a hidden h-3 w-3 rounded-full bg-side lg:block lg:opacity-0" />
          <div className="deco-a2a hidden h-2 w-20 rounded-full bg-side lg:block lg:opacity-0" />
          <div className="deco-a1a hidden h-2 w-30 rounded-full bg-side lg:block lg:opacity-0" />
          <div className="deco hidden h-6 w-6 rounded-full bg-side lg:block lg:opacity-0" />
          <div className="deco-a1b hidden h-2 w-30 rounded-full bg-side lg:block lg:opacity-0" />
          <div className="deco-a2b hidden h-2 w-20 rounded-full bg-side lg:block lg:opacity-0" />
          <div className="deco-a3b hidden h-3 w-3 rounded-full bg-side lg:block lg:opacity-0" />
        </div>
      </section>
    </div>
  );
}
// Advantages //
