import { useEffect, useRef, useState } from "react";
import { motion, useInView } from "motion/react";
import { animate, stagger } from "animejs";
import { useKonten } from "../../lib/konten.js";
import { potongTeks } from "../../lib/teks.js";

function AvatarUlasan({ src, alt, nama }) {
  const [sumberGagal, setSumberGagal] = useState("");
  const sumber = typeof src === "string" ? src.trim() : "";
  const inisial = String(nama || "Rejonik")
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((bagian) => Array.from(bagian)[0])
    .join("")
    .toUpperCase();
  const pakaiInisial = !sumber || sumberGagal === sumber;

  return (
    <div
      className="grid h-15 w-15 shrink-0 place-items-center overflow-hidden rounded-full bg-primary text-lg font-bold text-white"
      role={pakaiInisial ? "img" : undefined}
      aria-label={pakaiInisial ? `Inisial ${nama || "Rejonik"}` : undefined}
    >
      {pakaiInisial ? (
        <span aria-hidden="true">{inisial || "R"}</span>
      ) : (
        <img
          src={sumber}
          alt={alt || `Foto ${nama || "pelanggan"}`}
          loading="lazy"
          decoding="async"
          onError={() => setSumberGagal(sumber)}
          className="h-full w-full object-cover object-center"
        />
      )}
    </div>
  );
}

// Review //
export default function Review() {
  const { satu, daftar } = useKonten("home");
  const ulasanBeranda = daftar("ulasan").slice(0, 3);
  const [isLg, setIsLg] = useState(false);

  useEffect(() => {
    const handleResize = () => setIsLg(window.innerWidth >= 1024);
    handleResize();
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);

  const revCard =
    "relative h-63 w-full max-w-[24rem] overflow-hidden rounded-sm border-2 bg-tertiary";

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

    // Reviews //
    animate(sectionRef.current.querySelectorAll(".r-content"), {
      opacity: [0, 1],
      scaleX: [0, 1],
      scaleY: [1.5, 1],
      delay: stagger(200, { start: 1800 }),
      duration: 600,
      ease: "outElastic(1.86,1.23)",
    });
    // Reviews //
  }, [isInView, isLg]);

  return (
    <div className="review" ref={sectionRef}>
      <section id="review" className="pt-36 pb-50">
        <div className="container mx-auto">
          <div className="w-full px-4">
            <div className="mx-auto mb-30 select-none">
              <div className="mb-3 flex items-center justify-center gap-3">
                <div className="s-t-deco h-0.5 w-5 rounded-lg bg-side lg:opacity-0"></div>
                <h3 className="s-title text-sm font-light text-side uppercase lg:text-lg lg:opacity-0">
                  {satu("ulasan_kepala").subjudul}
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

                <h2 className="s-t-main max-w-xl text-center text-3xl font-extrabold text-quaternary lg:max-w-2xl lg:text-5xl lg:opacity-0">
                  {satu("ulasan_kepala").judul}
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

            <div className="flex flex-col flex-wrap items-center justify-center gap-15 lg:flex-row">
              <motion.div
                initial="rest"
                whileHover={isLg ? "hover" : "rest"}
                animate="rest"
                className="r-content relative h-fit w-full max-w-[24rem] lg:opacity-0" style={{ display: ulasanBeranda[0] ? undefined : "none" }}
              >
                <motion.div
                  variants={{
                    rest: {
                      x: 0,
                      y: 0,
                      scaleX: 0,
                      scaleY: 1.5,
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      transition: {
                        duration: 0.3,
                        ease: "easeOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0,
                      },
                    },
                    hover: {
                      x: 34,
                      y: -34,
                      scaleX: 1,
                      scaleY: 1,
                      backgroundColor: "rgba(74, 171, 0, 0.7)",
                      transition: {
                        duration: 0.3,
                        ease: "easeOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0.95,
                      },
                    },
                  }}
                  className="absolute right-0 z-1 hidden h-27 w-27 rounded-sm lg:block"
                />

                <motion.div
                  variants={{
                    rest: {
                      borderColor: isLg ? "#4AAB00" : "#4D2E00",
                      transition: {
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0,
                      },
                    },
                    hover: {
                      x: 10,
                      y: -10,
                      borderColor: "#4D2E00",
                      transition: {
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0.9,
                      },
                    },
                  }}
                  className={`${revCard}`}
                >
                  <motion.div
                    variants={{
                      rest: {
                        scale: 2.4,
                        transition: {
                          duration: 0.1,
                          ease: "easeOut",
                          type: "spring",
                          stiffness: 150,
                          damping: 15,
                        },
                      },
                      hover: {
                        scale: 0,
                        transition: {
                          duration: 0.3,
                          ease: "linear",
                          delay: 0.9,
                        },
                      },
                    }}
                    className="absolute left-1/2 hidden h-62 w-62 -translate-x-1/2 items-center justify-center rounded-full bg-side lg:flex"
                  >
                    <motion.svg
                      variants={{
                        rest: { x: 0 },
                        hover: { x: 50 },
                      }}
                      transition={{
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 100,
                        damping: 15,
                        delay: 0.3,
                      }}
                      width="15"
                      viewBox="0 0 100 100"
                      xmlns="http://www.w3.org/2000/svg"
                    >
                      <path
                        d="M50 5
                          L61.5 36.5
                          L95 38
                          L68.5 59.5
                          L77 92
                          L50 73
                          L23 92
                          L31.5 59.5
                          L5 38
                          L38.5 36.5
                          Z"
                        fill="#ffffff"
                      />
                    </motion.svg>

                    <motion.svg
                      variants={{
                        rest: { x: 0 },
                        hover: { x: 33 },
                      }}
                      transition={{
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 100,
                        damping: 15,
                        delay: 0,
                      }}
                      width="25"
                      viewBox="0 0 100 100"
                      xmlns="http://www.w3.org/2000/svg"
                    >
                      <path
                        d="M50 5
                          L61.5 36.5
                          L95 38
                          L68.5 59.5
                          L77 92
                          L50 73
                          L23 92
                          L31.5 59.5
                          L5 38
                          L38.5 36.5
                          Z"
                        fill="#ffffff"
                      />
                    </motion.svg>

                    <motion.svg
                      variants={{
                        rest: {
                          scale: 1,
                          rotate: 0,
                          transition: {
                            duration: 0.3,
                            ease: "easeIn",
                            type: "spring",
                            stiffness: 100,
                            damping: 15,
                            delay: 0.1,
                          },
                        },
                        hover: {
                          scale: 2,
                          rotate: 360,
                          transition: {
                            duration: 0.3,
                            ease: "easeIn",
                            type: "spring",
                            stiffness: 100,
                            damping: 15,
                            delay: 0.7,
                          },
                        },
                      }}
                      width="40"
                      viewBox="0 0 100 100"
                      xmlns="http://www.w3.org/2000/svg"
                    >
                      <path
                        d="M50 5
                          L61.5 36.5
                          L95 38
                          L68.5 59.5
                          L77 92
                          L50 73
                          L23 92
                          L31.5 59.5
                          L5 38
                          L38.5 36.5
                          Z"
                        fill="#ffffff"
                      />
                    </motion.svg>

                    <motion.svg
                      variants={{
                        rest: { x: 0 },
                        hover: { x: -33 },
                      }}
                      transition={{
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 100,
                        damping: 15,
                        delay: 0,
                      }}
                      width="25"
                      viewBox="0 0 100 100"
                      xmlns="http://www.w3.org/2000/svg"
                    >
                      <path
                        d="M50 5
                          L61.5 36.5
                          L95 38
                          L68.5 59.5
                          L77 92
                          L50 73
                          L23 92
                          L31.5 59.5
                          L5 38
                          L38.5 36.5
                          Z"
                        fill="#ffffff"
                      />
                    </motion.svg>

                    <motion.svg
                      variants={{
                        rest: { x: 0 },
                        hover: { x: -50 },
                      }}
                      transition={{
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 100,
                        damping: 15,
                        delay: 0.3,
                      }}
                      width="15"
                      viewBox="0 0 100 100"
                      xmlns="http://www.w3.org/2000/svg"
                    >
                      <path
                        d="M50 5
                          L61.5 36.5
                          L95 38
                          L68.5 59.5
                          L77 92
                          L50 73
                          L23 92
                          L31.5 59.5
                          L5 38
                          L38.5 36.5
                          Z"
                        fill="#ffffff"
                      />
                    </motion.svg>
                  </motion.div>

                  <div className="mx-auto p-5">
                    <div className="mb-2">
                      <div className="mb-3 flex flex-row items-center gap-5 select-none">
                        <AvatarUlasan
                          src={satu("ulasan").gambar_url}
                          alt={satu("ulasan").gambar_alt}
                          nama={satu("ulasan").judul}
                        />

                        <h2 className="text-lg font-bold text-accentThrd">
                          {potongTeks(satu("ulasan").judul, 35)}
                        </h2>
                      </div>

                      <div className="flex flex-row items-center gap-5">
                        <div className="flex flex-row gap-0">
                          <svg
                            width="20"
                            viewBox="0 0 100 100"
                            xmlns="http://www.w3.org/2000/svg"
                          >
                            <path
                              d="M50 5
                                L61.5 36.5
                                L95 38
                                L68.5 59.5
                                L77 92
                                L50 73
                                L23 92
                                L31.5 59.5
                                L5 38
                                L38.5 36.5
                                Z"
                              fill="#4AAB00"
                            />
                          </svg>

                          <svg
                            width="20"
                            viewBox="0 0 100 100"
                            xmlns="http://www.w3.org/2000/svg"
                          >
                            <path
                              d="M50 5
                                L61.5 36.5
                                L95 38
                                L68.5 59.5
                                L77 92
                                L50 73
                                L23 92
                                L31.5 59.5
                                L5 38
                                L38.5 36.5
                                Z"
                              fill="#4AAB00"
                            />
                          </svg>

                          <svg
                            width="20"
                            viewBox="0 0 100 100"
                            xmlns="http://www.w3.org/2000/svg"
                          >
                            <path
                              d="M50 5
                                L61.5 36.5
                                L95 38
                                L68.5 59.5
                                L77 92
                                L50 73
                                L23 92
                                L31.5 59.5
                                L5 38
                                L38.5 36.5
                                Z"
                              fill="#4AAB00"
                            />
                          </svg>

                          <svg
                            width="20"
                            viewBox="0 0 100 100"
                            xmlns="http://www.w3.org/2000/svg"
                          >
                            <path
                              d="M50 5
                                L61.5 36.5
                                L95 38
                                L68.5 59.5
                                L77 92
                                L50 73
                                L23 92
                                L31.5 59.5
                                L5 38
                                L38.5 36.5
                                Z"
                              fill="#4AAB00"
                            />
                          </svg>

                          <svg
                            width="20"
                            viewBox="0 0 100 100"
                            xmlns="http://www.w3.org/2000/svg"
                          >
                            <path
                              d="M50 5
                                L61.5 36.5
                                L95 38
                                L68.5 59.5
                                L77 92
                                L50 73
                                L23 92
                                L31.5 59.5
                                L5 38
                                L38.5 36.5
                                Z"
                              fill="#4AAB00"
                            />
                          </svg>
                        </div>

                        <p className="text-sm font-medium text-accentThrd">
                          {potongTeks(satu("ulasan").subjudul, 20)}
                        </p>
                      </div>
                    </div>

                    <div className="max-w-sm select-none">
                      <p className="teks-kartu-ulasan text-sm font-medium text-accentThrd">
                        {potongTeks(satu("ulasan").deskripsi, 100)}
                      </p>
                    </div>
                  </div>
                </motion.div>

                <motion.div
                  variants={{
                    rest: {
                      x: 5,
                      y: -5,
                      scaleX: 0,
                      scaleY: 1.5,
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      transition: {
                        duration: 0.3,
                        ease: "easeOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0,
                      },
                    },
                    hover: {
                      x: -15,
                      y: 15,
                      scaleX: 1,
                      scaleY: 1,
                      backgroundColor: "rgba(74, 171, 0, 0.7)",
                      transition: {
                        duration: 0.3,
                        ease: "easeOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0.95,
                      },
                    },
                  }}
                  className="absolute bottom-0 z-1 hidden h-13 w-40 rounded-sm lg:block"
                />

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary lg:translate-x-0 lg:translate-y-0" />
              </motion.div>

              <motion.div
                initial="rest"
                whileHover={isLg ? "hover" : "rest"}
                animate="rest"
                className="r-content relative h-fit w-full max-w-[24rem] lg:opacity-0" style={{ display: ulasanBeranda[1] ? undefined : "none" }}
              >
                <motion.div
                  variants={{
                    rest: {
                      x: 0,
                      y: 0,
                      scaleX: 0,
                      scaleY: 1.5,
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      transition: {
                        duration: 0.3,
                        ease: "easeOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0,
                      },
                    },
                    hover: {
                      x: 34,
                      y: -34,
                      scaleX: 1,
                      scaleY: 1,
                      backgroundColor: "rgba(74, 171, 0, 0.7)",
                      transition: {
                        duration: 0.3,
                        ease: "easeOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0.95,
                      },
                    },
                  }}
                  className="absolute right-0 z-1 hidden h-27 w-27 rounded-sm lg:block"
                />

                <motion.div
                  variants={{
                    rest: {
                      borderColor: isLg ? "#4AAB00" : "#4D2E00",
                      transition: {
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0,
                      },
                    },
                    hover: {
                      x: 10,
                      y: -10,
                      borderColor: "#4D2E00",
                      transition: {
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0.9,
                      },
                    },
                  }}
                  className={`${revCard}`}
                >
                  <motion.div
                    variants={{
                      rest: {
                        scale: 2.4,
                        transition: {
                          duration: 0.1,
                          ease: "easeOut",
                          type: "spring",
                          stiffness: 150,
                          damping: 15,
                        },
                      },
                      hover: {
                        scale: 0,
                        transition: {
                          duration: 0.3,
                          ease: "linear",
                          delay: 0.9,
                        },
                      },
                    }}
                    className="absolute left-1/2 hidden h-62 w-62 -translate-x-1/2 items-center justify-center rounded-full bg-side lg:flex"
                  >
                    <motion.svg
                      variants={{
                        rest: { x: 0 },
                        hover: { x: 50 },
                      }}
                      transition={{
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 100,
                        damping: 15,
                        delay: 0.3,
                      }}
                      width="15"
                      viewBox="0 0 100 100"
                      xmlns="http://www.w3.org/2000/svg"
                    >
                      <path
                        d="M50 5
                          L61.5 36.5
                          L95 38
                          L68.5 59.5
                          L77 92
                          L50 73
                          L23 92
                          L31.5 59.5
                          L5 38
                          L38.5 36.5
                          Z"
                        fill="#ffffff"
                      />
                    </motion.svg>

                    <motion.svg
                      variants={{
                        rest: { x: 0 },
                        hover: { x: 33 },
                      }}
                      transition={{
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 100,
                        damping: 15,
                        delay: 0,
                      }}
                      width="25"
                      viewBox="0 0 100 100"
                      xmlns="http://www.w3.org/2000/svg"
                    >
                      <path
                        d="M50 5
                          L61.5 36.5
                          L95 38
                          L68.5 59.5
                          L77 92
                          L50 73
                          L23 92
                          L31.5 59.5
                          L5 38
                          L38.5 36.5
                          Z"
                        fill="#ffffff"
                      />
                    </motion.svg>

                    <motion.svg
                      variants={{
                        rest: {
                          scale: 1,
                          rotate: 0,
                          transition: {
                            duration: 0.3,
                            ease: "easeIn",
                            type: "spring",
                            stiffness: 100,
                            damping: 15,
                            delay: 0.1,
                          },
                        },
                        hover: {
                          scale: 2,
                          rotate: 360,
                          transition: {
                            duration: 0.3,
                            ease: "easeIn",
                            type: "spring",
                            stiffness: 100,
                            damping: 15,
                            delay: 0.7,
                          },
                        },
                      }}
                      width="40"
                      viewBox="0 0 100 100"
                      xmlns="http://www.w3.org/2000/svg"
                    >
                      <path
                        d="M50 5
                          L61.5 36.5
                          L95 38
                          L68.5 59.5
                          L77 92
                          L50 73
                          L23 92
                          L31.5 59.5
                          L5 38
                          L38.5 36.5
                          Z"
                        fill="#ffffff"
                      />
                    </motion.svg>

                    <motion.svg
                      variants={{
                        rest: { x: 0 },
                        hover: { x: -33 },
                      }}
                      transition={{
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 100,
                        damping: 15,
                        delay: 0,
                      }}
                      width="25"
                      viewBox="0 0 100 100"
                      xmlns="http://www.w3.org/2000/svg"
                    >
                      <path
                        d="M50 5
                          L61.5 36.5
                          L95 38
                          L68.5 59.5
                          L77 92
                          L50 73
                          L23 92
                          L31.5 59.5
                          L5 38
                          L38.5 36.5
                          Z"
                        fill="#ffffff"
                      />
                    </motion.svg>

                    <motion.svg
                      variants={{
                        rest: { x: 0 },
                        hover: { x: -50 },
                      }}
                      transition={{
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 100,
                        damping: 15,
                        delay: 0.3,
                      }}
                      width="15"
                      viewBox="0 0 100 100"
                      xmlns="http://www.w3.org/2000/svg"
                    >
                      <path
                        d="M50 5
                          L61.5 36.5
                          L95 38
                          L68.5 59.5
                          L77 92
                          L50 73
                          L23 92
                          L31.5 59.5
                          L5 38
                          L38.5 36.5
                          Z"
                        fill="#ffffff"
                      />
                    </motion.svg>
                  </motion.div>

                  <div className="mx-auto p-5">
                    <div className="mb-2">
                      <div className="mb-3 flex flex-row items-center gap-5 select-none">
                        <AvatarUlasan
                          src={satu("ulasan", 1).gambar_url}
                          alt={satu("ulasan", 1).gambar_alt}
                          nama={satu("ulasan", 1).judul}
                        />

                        <h2 className="text-lg font-bold text-accentThrd">
                          {potongTeks(satu("ulasan", 1).judul, 35)}
                        </h2>
                      </div>

                      <div className="flex flex-row items-center gap-5">
                        <div className="flex flex-row gap-0">
                          <svg
                            width="20"
                            viewBox="0 0 100 100"
                            xmlns="http://www.w3.org/2000/svg"
                          >
                            <path
                              d="M50 5
                                L61.5 36.5
                                L95 38
                                L68.5 59.5
                                L77 92
                                L50 73
                                L23 92
                                L31.5 59.5
                                L5 38
                                L38.5 36.5
                                Z"
                              fill="#4AAB00"
                            />
                          </svg>

                          <svg
                            width="20"
                            viewBox="0 0 100 100"
                            xmlns="http://www.w3.org/2000/svg"
                          >
                            <path
                              d="M50 5
                                L61.5 36.5
                                L95 38
                                L68.5 59.5
                                L77 92
                                L50 73
                                L23 92
                                L31.5 59.5
                                L5 38
                                L38.5 36.5
                                Z"
                              fill="#4AAB00"
                            />
                          </svg>

                          <svg
                            width="20"
                            viewBox="0 0 100 100"
                            xmlns="http://www.w3.org/2000/svg"
                          >
                            <path
                              d="M50 5
                                L61.5 36.5
                                L95 38
                                L68.5 59.5
                                L77 92
                                L50 73
                                L23 92
                                L31.5 59.5
                                L5 38
                                L38.5 36.5
                                Z"
                              fill="#4AAB00"
                            />
                          </svg>

                          <svg
                            width="20"
                            viewBox="0 0 100 100"
                            xmlns="http://www.w3.org/2000/svg"
                          >
                            <path
                              d="M50 5
                                L61.5 36.5
                                L95 38
                                L68.5 59.5
                                L77 92
                                L50 73
                                L23 92
                                L31.5 59.5
                                L5 38
                                L38.5 36.5
                                Z"
                              fill="#4AAB00"
                            />
                          </svg>

                          <svg
                            width="20"
                            viewBox="0 0 100 100"
                            xmlns="http://www.w3.org/2000/svg"
                          >
                            <path
                              d="M50 5
                                L61.5 36.5
                                L95 38
                                L68.5 59.5
                                L77 92
                                L50 73
                                L23 92
                                L31.5 59.5
                                L5 38
                                L38.5 36.5
                                Z"
                              fill="#4AAB00"
                            />
                          </svg>
                        </div>

                        <p className="text-sm font-medium text-accentThrd">
                          {potongTeks(satu("ulasan", 1).subjudul, 20)}
                        </p>
                      </div>
                    </div>

                    <div className="max-w-sm select-none">
                      <p className="teks-kartu-ulasan text-sm font-medium text-accentThrd">
                        {potongTeks(satu("ulasan", 1).deskripsi, 100)}
                      </p>
                    </div>
                  </div>
                </motion.div>

                <motion.div
                  variants={{
                    rest: {
                      x: 5,
                      y: -5,
                      scaleX: 0,
                      scaleY: 1.5,
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      transition: {
                        duration: 0.3,
                        ease: "easeOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0,
                      },
                    },
                    hover: {
                      x: -15,
                      y: 15,
                      scaleX: 1,
                      scaleY: 1,
                      backgroundColor: "rgba(74, 171, 0, 0.7)",
                      transition: {
                        duration: 0.3,
                        ease: "easeOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0.95,
                      },
                    },
                  }}
                  className="absolute bottom-0 z-1 hidden h-13 w-40 rounded-sm lg:block"
                />

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary lg:translate-x-0 lg:translate-y-0" />
              </motion.div>

              <motion.div
                initial="rest"
                whileHover={isLg ? "hover" : "rest"}
                animate="rest"
                className="r-content relative h-fit w-full max-w-[24rem] lg:opacity-0" style={{ display: ulasanBeranda[2] ? undefined : "none" }}
              >
                <motion.div
                  variants={{
                    rest: {
                      x: 0,
                      y: 0,
                      scaleX: 0,
                      scaleY: 1.5,
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      transition: {
                        duration: 0.3,
                        ease: "easeOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0,
                      },
                    },
                    hover: {
                      x: 34,
                      y: -34,
                      scaleX: 1,
                      scaleY: 1,
                      backgroundColor: "rgba(74, 171, 0, 0.7)",
                      transition: {
                        duration: 0.3,
                        ease: "easeOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0.95,
                      },
                    },
                  }}
                  className="absolute right-0 z-1 hidden h-27 w-27 rounded-sm lg:block"
                />

                <motion.div
                  variants={{
                    rest: {
                      borderColor: isLg ? "#4AAB00" : "#4D2E00",
                      transition: {
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0,
                      },
                    },
                    hover: {
                      x: 10,
                      y: -10,
                      borderColor: "#4D2E00",
                      transition: {
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0.9,
                      },
                    },
                  }}
                  className={`${revCard}`}
                >
                  <motion.div
                    variants={{
                      rest: {
                        scale: 2.4,
                        transition: {
                          duration: 0.1,
                          ease: "easeOut",
                          type: "spring",
                          stiffness: 150,
                          damping: 15,
                        },
                      },
                      hover: {
                        scale: 0,
                        transition: {
                          duration: 0.3,
                          ease: "linear",
                          delay: 0.9,
                        },
                      },
                    }}
                    className="absolute left-1/2 hidden h-62 w-62 -translate-x-1/2 items-center justify-center rounded-full bg-side lg:flex"
                  >
                    <motion.svg
                      variants={{
                        rest: { x: 0 },
                        hover: { x: 50 },
                      }}
                      transition={{
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 100,
                        damping: 15,
                        delay: 0.3,
                      }}
                      width="15"
                      viewBox="0 0 100 100"
                      xmlns="http://www.w3.org/2000/svg"
                    >
                      <path
                        d="M50 5
                          L61.5 36.5
                          L95 38
                          L68.5 59.5
                          L77 92
                          L50 73
                          L23 92
                          L31.5 59.5
                          L5 38
                          L38.5 36.5
                          Z"
                        fill="#ffffff"
                      />
                    </motion.svg>

                    <motion.svg
                      variants={{
                        rest: { x: 0 },
                        hover: { x: 33 },
                      }}
                      transition={{
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 100,
                        damping: 15,
                        delay: 0,
                      }}
                      width="25"
                      viewBox="0 0 100 100"
                      xmlns="http://www.w3.org/2000/svg"
                    >
                      <path
                        d="M50 5
                          L61.5 36.5
                          L95 38
                          L68.5 59.5
                          L77 92
                          L50 73
                          L23 92
                          L31.5 59.5
                          L5 38
                          L38.5 36.5
                          Z"
                        fill="#ffffff"
                      />
                    </motion.svg>

                    <motion.svg
                      variants={{
                        rest: {
                          scale: 1,
                          rotate: 0,
                          transition: {
                            duration: 0.3,
                            ease: "easeIn",
                            type: "spring",
                            stiffness: 100,
                            damping: 15,
                            delay: 0.1,
                          },
                        },
                        hover: {
                          scale: 2,
                          rotate: 360,
                          transition: {
                            duration: 0.3,
                            ease: "easeIn",
                            type: "spring",
                            stiffness: 100,
                            damping: 15,
                            delay: 0.7,
                          },
                        },
                      }}
                      width="40"
                      viewBox="0 0 100 100"
                      xmlns="http://www.w3.org/2000/svg"
                    >
                      <path
                        d="M50 5
                          L61.5 36.5
                          L95 38
                          L68.5 59.5
                          L77 92
                          L50 73
                          L23 92
                          L31.5 59.5
                          L5 38
                          L38.5 36.5
                          Z"
                        fill="#ffffff"
                      />
                    </motion.svg>

                    <motion.svg
                      variants={{
                        rest: { x: 0 },
                        hover: { x: -33 },
                      }}
                      transition={{
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 100,
                        damping: 15,
                        delay: 0,
                      }}
                      width="25"
                      viewBox="0 0 100 100"
                      xmlns="http://www.w3.org/2000/svg"
                    >
                      <path
                        d="M50 5
                          L61.5 36.5
                          L95 38
                          L68.5 59.5
                          L77 92
                          L50 73
                          L23 92
                          L31.5 59.5
                          L5 38
                          L38.5 36.5
                          Z"
                        fill="#ffffff"
                      />
                    </motion.svg>

                    <motion.svg
                      variants={{
                        rest: { x: 0 },
                        hover: { x: -50 },
                      }}
                      transition={{
                        duration: 0.3,
                        ease: "easeInOut",
                        type: "spring",
                        stiffness: 100,
                        damping: 15,
                        delay: 0.3,
                      }}
                      width="15"
                      viewBox="0 0 100 100"
                      xmlns="http://www.w3.org/2000/svg"
                    >
                      <path
                        d="M50 5
                          L61.5 36.5
                          L95 38
                          L68.5 59.5
                          L77 92
                          L50 73
                          L23 92
                          L31.5 59.5
                          L5 38
                          L38.5 36.5
                          Z"
                        fill="#ffffff"
                      />
                    </motion.svg>
                  </motion.div>

                  <div className="mx-auto p-5">
                    <div className="mb-2">
                      <div className="mb-3 flex flex-row items-center gap-5 select-none">
                        <AvatarUlasan
                          src={satu("ulasan", 2).gambar_url}
                          alt={satu("ulasan", 2).gambar_alt}
                          nama={satu("ulasan", 2).judul}
                        />

                        <h2 className="text-lg font-bold text-accentThrd">
                          {potongTeks(satu("ulasan", 2).judul, 35)}
                        </h2>
                      </div>

                      <div className="flex flex-row items-center gap-5">
                        <div className="flex flex-row gap-0">
                          <svg
                            width="20"
                            viewBox="0 0 100 100"
                            xmlns="http://www.w3.org/2000/svg"
                          >
                            <path
                              d="M50 5
                                L61.5 36.5
                                L95 38
                                L68.5 59.5
                                L77 92
                                L50 73
                                L23 92
                                L31.5 59.5
                                L5 38
                                L38.5 36.5
                                Z"
                              fill="#4AAB00"
                            />
                          </svg>

                          <svg
                            width="20"
                            viewBox="0 0 100 100"
                            xmlns="http://www.w3.org/2000/svg"
                          >
                            <path
                              d="M50 5
                                L61.5 36.5
                                L95 38
                                L68.5 59.5
                                L77 92
                                L50 73
                                L23 92
                                L31.5 59.5
                                L5 38
                                L38.5 36.5
                                Z"
                              fill="#4AAB00"
                            />
                          </svg>

                          <svg
                            width="20"
                            viewBox="0 0 100 100"
                            xmlns="http://www.w3.org/2000/svg"
                          >
                            <path
                              d="M50 5
                                L61.5 36.5
                                L95 38
                                L68.5 59.5
                                L77 92
                                L50 73
                                L23 92
                                L31.5 59.5
                                L5 38
                                L38.5 36.5
                                Z"
                              fill="#4AAB00"
                            />
                          </svg>

                          <svg
                            width="20"
                            viewBox="0 0 100 100"
                            xmlns="http://www.w3.org/2000/svg"
                          >
                            <path
                              d="M50 5
                                L61.5 36.5
                                L95 38
                                L68.5 59.5
                                L77 92
                                L50 73
                                L23 92
                                L31.5 59.5
                                L5 38
                                L38.5 36.5
                                Z"
                              fill="#4AAB00"
                            />
                          </svg>

                          <svg
                            width="20"
                            viewBox="0 0 100 100"
                            xmlns="http://www.w3.org/2000/svg"
                          >
                            <path
                              d="M50 5
                                L61.5 36.5
                                L95 38
                                L68.5 59.5
                                L77 92
                                L50 73
                                L23 92
                                L31.5 59.5
                                L5 38
                                L38.5 36.5
                                Z"
                              fill="#4AAB00"
                            />
                          </svg>
                        </div>

                        <p className="text-sm font-medium text-accentThrd">
                          {potongTeks(satu("ulasan", 2).subjudul, 20)}
                        </p>
                      </div>
                    </div>

                    <div className="max-w-sm select-none">
                      <p className="teks-kartu-ulasan text-sm font-medium text-accentThrd">
                        {potongTeks(satu("ulasan", 2).deskripsi, 100)}
                      </p>
                    </div>
                  </div>
                </motion.div>

                <motion.div
                  variants={{
                    rest: {
                      x: 5,
                      y: -5,
                      scaleX: 0,
                      scaleY: 1.5,
                      backgroundColor: "rgba(0, 0, 0, 0)",
                      transition: {
                        duration: 0.3,
                        ease: "easeOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0,
                      },
                    },
                    hover: {
                      x: -15,
                      y: 15,
                      scaleX: 1,
                      scaleY: 1,
                      backgroundColor: "rgba(74, 171, 0, 0.7)",
                      transition: {
                        duration: 0.3,
                        ease: "easeOut",
                        type: "spring",
                        stiffness: 150,
                        damping: 10,
                        delay: 0.95,
                      },
                    },
                  }}
                  className="absolute bottom-0 z-1 hidden h-13 w-40 rounded-sm lg:block"
                />

                <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary lg:translate-x-0 lg:translate-y-0" />
              </motion.div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
// Review //
