import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import { Link, useLocation } from "react-router-dom";
import { useKonten } from "../../lib/konten.js";
import { gulirKeAtas } from "../../lib/gulir.js";
import { usePelanggan } from "../../lib/usePelanggan.js";

export default function Navbar() {
  const { satu } = useKonten("umum");
  const [isOpen, setIsOpen] = useState(false);
  const [isScrolled, setIsScrolled] = useState(false);
  const [isLg, setIsLg] = useState(false);
  const { status: statusPelanggan, pelanggan } = usePelanggan();

  const location = useLocation();

  const lightBgPages = ["/kontak", "/tentang", "/FAQ", "/sertifikat"];
  const isLightBg = lightBgPages.includes(location.pathname);

  const lightBtnPages = ["/FAQ", "/masuk", "/akun"];
  const isLightBackGrnd = lightBtnPages.includes(location.pathname);

  const isWhiteBg = location.pathname.startsWith("/pesan");

  const navItems = [
    { name: satu("menu").judul, path: "/" },
    { name: satu("menu", 1).judul, path: "/produk" },
    { name: satu("menu", 2).judul, path: "/keunggulan" },
    { name: satu("menu", 3).judul, path: "/sertifikat" },
    { name: satu("menu", 4).judul, path: "/tentang" },
    { name: satu("menu", 5).judul, path: "/kontak" },
  ];
  const handleNavClick = () => {
    gulirKeAtas();
  };
  const handleBrandClick = () => {
    if (window.location.pathname === "/") {
      window.location.reload();
    }
  };

  useEffect(() => {
    const handleScroll = () => {
      if (window.scrollY > 700) {
        setIsScrolled(true);
      } else {
        setIsScrolled(false);
      }
    };

    window.addEventListener("scroll", handleScroll);
    return () => window.removeEventListener("scroll", handleScroll);
  }, []);

  useEffect(() => {
    const handleResize = () => {
      setIsLg(window.innerWidth <= 1280);
    };

    handleResize();
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);

  return (
    <div className="navbar">
      <motion.header
        animate={isOpen ? "open" : isScrolled ? "scrolled" : "closed"}
        variants={{
          closed: {
            borderColor: isLightBackGrnd
              ? "#4D2E00"
              : isWhiteBg
                ? "var(--color-accentThrd)"
                : "rgb(255, 255, 255, 0.3)",
          },
          open: { backgroundColor: "#FFF9E3", borderColor: "#4D2E00" },
          scrolled: { backgroundColor: "#FFF9E3", borderColor: "#4D2E00" },
        }}
        className={`nav fixed z-1000 flex min-h-22 max-h-22 w-full items-center justify-center border-b-2 p-2 backdrop-blur-xl ${isOpen ? "" : "shadow-lg"} ${
          isLightBackGrnd
            ? "bg-[#FFF9E3]"
            : isWhiteBg
              ? "bg-[#FFF9E3]"
              : "bg-white/20"
        }`}
      >
        <div className="container mx-auto">
          <div className="relative flex w-full items-center justify-between px-4 select-none">
            <div
              className={
                isScrolled
                  ? ""
                  : isLightBackGrnd
                    ? ""
                    : isWhiteBg
                      ? ""
                      : "grayscale"
              }
            >
              <Link to="/" onClick={handleBrandClick}>
                <img
                  src={satu("situs").gambar_url}
                  alt={satu("situs").gambar_alt}
                  width="200"
                />
              </Link>
            </div>

            <motion.div
              animate={isScrolled ? "scrolled" : "closed"}
              className="hidden flex-row items-center gap-10 text-sm lg:flex"
            >
              {navItems.map((item) => {
                const isActive = location.pathname === item.path;

                return (
                  <Link
                    key={item.name}
                    className="w-fit"
                    to={item.path}
                    onClick={handleNavClick}
                  >
                    <motion.span
                      className={`transition-color duration-200 text-shadow-lg ${isScrolled ? "text-primary" : isLightBg ? "text-quaternary" : "text-white"}`}
                      variants={{
                        closed: {
                          color: isActive
                            ? "#4AAB00"
                            : isLightBackGrnd
                              ? "#1B5200"
                              : isWhiteBg
                                ? "#1B5200"
                                : "",
                        },
                        scrolled: { color: isActive ? "#1B5200" : "" },
                      }}
                      whileHover={{
                        color: "#4AAB00",
                      }}
                      whileTap={{
                        opacity: 0.8,
                      }}
                    >
                      {item.name}
                    </motion.span>

                    {isActive && (
                      <motion.div
                        layoutId="activeIndicator"
                        className={`-bottom-1 mx-auto mt-1 h-0.5 w-4 rounded-full ${isScrolled ? "bg-primary" : "bg-side"}`}
                        transition={{
                          duration: 0.3,
                        }}
                      />
                    )}
                  </Link>
                );
              })}

              <Link
                className="mx-auto w-fit"
                to={pelanggan ? "/akun" : "/masuk"}
                onClick={handleNavClick}
              >
                <motion.button
                  className="relative w-full cursor-pointer overflow-hidden rounded-full border p-2 px-5 text-sm font-medium"
                  initial="closed"
                  animate={isScrolled ? "scrolled" : "closed"}
                  whileHover="hover"
                  variants={{
                    closed: {
                      borderColor: isLightBackGrnd
                        ? "#4AAB00"
                        : isWhiteBg
                          ? "var(--color-side)"
                          : "#FFFFFF",
                      color: isLightBackGrnd
                        ? "#4AAB00"
                        : isWhiteBg
                          ? "var(--color-side)"
                          : "#FFFFFF",
                    },
                    scrolled: { borderColor: "#4AAB00", color: "#4AAB00" },
                    hover: {
                      borderColor: isScrolled ? "#4AAB00" : "#4AAB00",
                      color: isScrolled
                        ? "#FFFFFF"
                        : isLightBackGrnd
                          ? "#FFFFFF"
                          : isWhiteBg
                            ? "#FFFFFF"
                            : "var(--color-side)",
                    },
                  }}
                >
                  {statusPelanggan === "memeriksa"
                    ? "Memeriksa akun…"
                    : pelanggan
                      ? "Akun & Pesanan"
                      : isLg
                        ? "Login"
                        : "Masuk / Daftar"}
                  <motion.div
                    className="absolute top-0 left-1/2 -z-1 h-9 w-9 -translate-x-1/2 rounded-full"
                    variants={{
                      closed: {
                        backgroundColor: isLightBackGrnd
                          ? "#4AAB00"
                          : isWhiteBg
                            ? "var(--color-side)"
                            : "#FFFFFF",
                        scale: 0,
                      },
                      scrolled: { backgroundColor: "#4AAB00", scale: 0 },
                      hover: { scale: 4 },
                    }}
                    transition={{
                      duration: 0.07,
                    }}
                  />
                </motion.button>
              </Link>
            </motion.div>

            <div className="flex items-center gap-5 lg:hidden">
              <motion.button
                onClick={() => setIsOpen(!isOpen)}
                animate={isOpen ? "open" : isScrolled ? "scrolled" : "closed"}
                className="absolute right-4 flex cursor-pointer flex-col gap-2"
              >
                <motion.span
                  variants={{
                    closed: { rotate: 0, y: 0 },
                    open: { rotate: 45, y: 10, backgroundColor: "#4AAB00" },
                    scrolled: { backgroundColor: "#4D2E00" },
                  }}
                  className={`hamburg-line ${
                    isLightBackGrnd
                      ? "bg-quaternary"
                      : isWhiteBg
                        ? "bg-quaternary"
                        : "bg-white"
                  }`}
                ></motion.span>

                <motion.span
                  variants={{
                    closed: { scaleX: 1 },
                    open: { scaleX: 0 },
                    scrolled: { backgroundColor: "#4D2E00" },
                  }}
                  className={`hamburg-line ${
                    isLightBackGrnd
                      ? "bg-quaternary"
                      : isWhiteBg
                        ? "bg-quaternary"
                        : "bg-white"
                  }`}
                ></motion.span>

                <motion.span
                  variants={{
                    closed: { rotate: 0, y: 0 },
                    open: { rotate: -45, y: -10, backgroundColor: "#4AAB00" },
                    scrolled: { backgroundColor: "#4D2E00" },
                  }}
                  className={`hamburg-line ${
                    isLightBackGrnd
                      ? "bg-quaternary"
                      : isWhiteBg
                        ? "bg-quaternary"
                        : "bg-white"
                  }`}
                ></motion.span>
              </motion.button>
            </div>
          </div>
        </div>
      </motion.header>

      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{
              y: -12,
            }}
            animate={{
              y: 0,
            }}
            exit={{
              y: -12,
            }}
            transition={{
              duration: 0.2,
              ease: "easeOut",
            }}
            className="fixed top-22 z-10 flex max-h-[calc(100dvh-5.5rem)] w-full flex-col gap-2 overflow-y-auto border-b-2 border-side bg-white p-4 font-medium shadow-lg select-none lg:hidden"
          >
            <Link className="w-fit" to="/" onClick={handleNavClick}>
              <motion.span
                className="text-side lg:text-white"
                whileHover={{
                  color: "#1B5200",
                }}
                whileTap={{
                  opacity: 0.8,
                }}
              >
                {satu("menu").judul}
              </motion.span>
            </Link>

            <Link className="w-fit" to="/produk" onClick={handleNavClick}>
              <motion.span
                className="text-side lg:text-white"
                whileHover={{
                  color: "#1B5200",
                }}
                whileTap={{
                  opacity: 0.8,
                }}
              >
                {satu("menu", 1).judul}
              </motion.span>
            </Link>

            <Link className="w-fit" to="/keunggulan" onClick={handleNavClick}>
              <motion.span
                className="text-side lg:text-white"
                whileHover={{
                  color: "#1B5200",
                }}
                whileTap={{
                  opacity: 0.8,
                }}
              >
                {satu("menu", 2).judul}
              </motion.span>
            </Link>

            <Link className="w-fit" to="/sertifikat" onClick={handleNavClick}>
              <motion.span
                className="text-side lg:text-white"
                whileHover={{
                  color: "#1B5200",
                }}
                whileTap={{
                  opacity: 0.8,
                }}
              >
                {satu("menu", 3).judul}
              </motion.span>
            </Link>

            <Link className="w-fit" to="/tentang" onClick={handleNavClick}>
              <motion.span
                className="text-side lg:text-white"
                whileHover={{
                  color: "#1B5200",
                }}
                whileTap={{
                  opacity: 0.8,
                }}
              >
                {satu("menu", 4).judul}
              </motion.span>
            </Link>

            <Link className="w-fit" to="/kontak" onClick={handleNavClick}>
              <motion.span
                className="text-side lg:text-white"
                whileHover={{
                  color: "#1B5200",
                }}
                whileTap={{
                  opacity: 0.8,
                }}
              >
                {satu("menu", 5).judul}
              </motion.span>
            </Link>

            <Link
              className="mx-auto mt-5 w-full"
              to={pelanggan ? "/akun" : "/masuk"}
              onClick={handleNavClick}
            >
              <motion.button
                className="w-full cursor-pointer rounded-full border-2 p-2"
                initial={{
                  color: "#ffffff",
                  backgroundColor: "#4AAB00",
                  borderColor: "#1B5200",
                }}
                whileHover={{
                  color: "#4D2E00",
                  backgroundColor: "#ffffff",
                  borderColor: "#4D2E00",
                }}
              >
                {statusPelanggan === "memeriksa"
                  ? "Memeriksa akun…"
                  : pelanggan
                    ? "Akun & Pesanan"
                    : "Masuk / Daftar"}
              </motion.button>
            </Link>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
