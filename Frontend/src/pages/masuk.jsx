import { useState, useRef, useEffect } from "react";
import { animate, stagger } from "animejs";
import { useInView, motion } from "motion/react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import Navbar from "./components/navbar.jsx";
import Footer from "./components/footer.jsx";
import { usePelanggan } from "../lib/usePelanggan.js";
import CaptchaSendiri from "./pemesanan/CaptchaSendiri.jsx";
import { headerCaptcha } from "../lib/captcha.js";

const input =
  "w-full rounded-md border-2 border-primary bg-white px-4 py-3 text-base text-primary placeholder:text-slate-400 outline-none transition focus:border-side focus:ring-2 focus:ring-side/40 disabled:cursor-not-allowed";

export default function MasukPelanggan() {
  const { masuk, daftar, status } = usePelanggan();
  const navigate = useNavigate();
  const location = useLocation();
  const [mode, setMode] = useState("masuk");
  const [nama, setNama] = useState("");
  const [telepon, setTelepon] = useState("");
  const [password, setPassword] = useState("");
  const [galat, setGalat] = useState("");
  const [sibuk, setSibuk] = useState(false);
  const [captcha, setCaptcha] = useState({ id: null, jawaban: "" });
  const [resetCaptcha, setResetCaptcha] = useState(0);
  const captchaSiap = Boolean(captcha.id && captcha.jawaban);

  const sectionRef = useRef(null);
  const sudahAnimasiRef = useRef(false);
  const isInView = useInView(sectionRef, {
    once: true,
    amount: "some",
    margin: "0px 0px -15% 0px",
  });

  async function kirim(e) {
    e.preventDefault();
    if (sibuk) return;
    if (!captchaSiap) {
      setGalat("Selesaikan CAPTCHA terlebih dahulu.");
      return;
    }
    setSibuk(true);
    setGalat("");
    try {
      if (mode === "daftar")
        await daftar(nama, telepon, password, headerCaptcha(captcha));
      else await masuk(telepon, password, headerCaptcha(captcha));
      const tujuan = location.state?.from;
      navigate(
        tujuan?.pathname
          ? `${tujuan.pathname}${tujuan.search || ""}${tujuan.hash || ""}`
          : "/akun",
        { replace: true },
      );
    } catch (error) {
      setGalat(
        error.message || "Tidak dapat memproses akun. Silakan coba lagi.",
      );
      setResetCaptcha((n) => n + 1);
    } finally {
      setSibuk(false);
    }
  }

  useEffect(() => {
    if (!sectionRef.current || !isInView || sudahAnimasiRef.current) return;
    if (window.innerWidth < 1024) return;

    sudahAnimasiRef.current = true;

    // TITLE //
    animate(sectionRef.current.querySelector(".title"), {
      y: [-200, 0],
      scaleY: {
        from: 3,
        to: 1,
        duration: 600,
        delay: 350,
        ease: "outElastic(1,0.48)",
      },
      delay: 300,
      duration: 300,
      ease: "outBack(1.84)",
    });

    animate(sectionRef.current.querySelector(".t-deco-r-1"), {
      x: [-800, 0],
      scaleX: {
        from: 10,
        to: 1,
        duration: 300,
        delay: 310,
        ease: "inExpo",
      },
      delay: 500,
      duration: 300,
      ease: "outElastic(1,1.70)",
    });

    animate(sectionRef.current.querySelector(".t-deco-r-2"), {
      x: [800, 0],
      scaleX: {
        from: 10,
        to: 1,
        duration: 300,
        delay: 310,
        ease: "inExpo",
      },
      delay: 500,
      duration: 300,
      ease: "outElastic(1,1.70)",
    });

    animate(sectionRef.current.querySelector(".t-deco-l-1"), {
      x: [-900, 0],
      scaleX: {
        from: 20,
        to: 1,
        duration: 300,
        delay: 610,
        ease: "inExpo",
      },
      delay: 800,
      duration: 300,
      ease: "outElastic(1,1.70)",
    });

    animate(sectionRef.current.querySelector(".t-deco-l-2"), {
      x: [900, 0],
      scaleX: {
        from: 20,
        to: 1,
        duration: 300,
        delay: 610,
        ease: "inExpo",
      },
      delay: 800,
      duration: 300,
      ease: "outElastic(1,1.70)",
    });

    animate(sectionRef.current.querySelectorAll(".t-deco-b"), {
      scaleX: [0, 1],
      delay: stagger(200, { start: 900 }),
      duration: 400,
      ease: "inExpo",
    });
    // TITLE //

    // LEFT CARD //
    animate(sectionRef.current.querySelectorAll(".contain-l"), {
      x: [-5000, 0],
      scaleX: {
        from: 6,
        to: 1,
        duration: 400,
        delay: 1450,
        ease: "outElastic(1,2)",
      },
      scaleY: {
        from: 0.5,
        to: 1,
        duration: 400,
        delay: 1450,
        ease: "outElastic(1,2)",
      },
      delay: 1400,
      duration: 400,
      ease: "outElastic(1,2)",
    });
    // LEFT CARD //
    // RIGHT CARD //
    animate(sectionRef.current.querySelectorAll(".contain-r"), {
      x: [-5000, 0],
      scaleX: {
        from: 6,
        to: 1,
        duration: 400,
        delay: 1250,
        ease: "outElastic(1,2)",
      },
      scaleY: {
        from: 0.5,
        to: 1,
        duration: 400,
        delay: 1250,
        ease: "outElastic(1,2)",
      },
      delay: 1200,
      duration: 400,
      ease: "outElastic(1,2)",
    });
    // RIGHT CARD //
  });

  return (
    <div className="app" ref={sectionRef}>
      <Navbar />
      <main className="min-h-dvh space-y-6 bg-linear-to-b from-side/40 from-10% to-[#f6f7eb] to-50% px-4 pt-32 pb-20 sm:pt-40">
        <div className="flex flex-col items-center gap-2">
          <div className="mx-auto flex w-fit items-center justify-center gap-3 select-none">
            <div className="t-deco-l-1 h-1 w-3 rounded-full bg-side hidden md:block" />
            <div className="t-deco-r-1 h-5 w-5 rounded-full bg-side hidden md:block" />

            <p className="title text-2xl font-bold tracking-[0.18em] text-quaternary uppercase sm:text-3xl md:text-4xl">
              Sumberejo Organik
            </p>

            <div className="t-deco-r-2 h-5 w-5 rounded-full bg-side hidden md:block" />
            <div className="t-deco-l-2 h-1 w-3 rounded-full bg-side hidden md:block" />
          </div>

          <div className="flex flex-col items-center gap-1">
            <div className="t-deco-b h-0.5 w-65 rounded-full bg-primary" />
            <div className="t-deco-b h-0.5 w-30 rounded-full bg-primary" />
          </div>
        </div>

        <section className="flex flex-col justify-center gap-5 lg:flex-row">
          <section className="relative h-fit w-full lg:w-fit select-none">
            <div className="contain-l relative z-1 w-full max-w-full lg:max-w-xl space-y-6 rounded-sm border-2 border-accentThrd bg-tertiary p-4">
              <header className="space-y-2 text-center">
                <h1 className="mx-auto w-fit rounded-lg bg-primary p-1 px-3 text-3xl font-extrabold text-white">
                  {mode === "masuk" ? "Masuk ke akun" : "Buat akun pelanggan"}
                </h1>

                <p className="text-sm leading-6 text-accentThrd">
                  Masuk untuk melanjutkan pemesanan dan melihat status pesanan
                  Anda.
                </p>
              </header>

              <div className="grid grid-cols-2 rounded-full border-2 border-side bg-white p-1 text-sm font-bold">
                <button
                  type="button"
                  onClick={() => {
                    setMode("masuk");
                    setGalat("");
                  }}
                  className={`relative min-h-11 cursor-pointer rounded-full transition ${mode === "masuk" ? "text-white" : "text-side"}`}
                >
                  {mode === "masuk" && (
                    <motion.span
                      layoutId="pill-mode-akun"
                      transition={{
                        type: "spring",
                        stiffness: 400,
                        damping: 35,
                      }}
                      className="absolute inset-0 rounded-full bg-side"
                    />
                  )}
                  <span className="relative z-2">Masuk</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMode("daftar");
                    setGalat("");
                  }}
                  className={`relative min-h-11 cursor-pointer rounded-full transition ${mode === "daftar" ? "text-white" : "text-side"}`}
                >
                  {mode === "daftar" && (
                    <motion.span
                      layoutId="pill-mode-akun"
                      transition={{
                        type: "spring",
                        stiffness: 400,
                        damping: 35,
                      }}
                      className="absolute inset-0 rounded-full bg-side"
                    />
                  )}
                  <span className="relative z-2">Daftar</span>
                </button>
              </div>

              <form onSubmit={kirim} className="space-y-5" aria-busy={sibuk}>
                {mode === "daftar" && (
                  <label className="block text-sm font-bold text-accentThrd">
                    Nama lengkap
                    <input
                      className={`${input} mt-2`}
                      autoComplete="name"
                      maxLength={60}
                      value={nama}
                      onChange={(e) => setNama(e.target.value)}
                      required
                      disabled={sibuk}
                    />
                  </label>
                )}
                <label className="block text-sm font-bold text-accentThrd">
                  Nomor WhatsApp
                  <input
                    className={`${input} mt-2`}
                    type="tel"
                    inputMode="tel"
                    autoComplete="tel"
                    placeholder="081234567890"
                    maxLength={25}
                    value={telepon}
                    onChange={(e) => setTelepon(e.target.value)}
                    required
                    disabled={sibuk}
                  />
                </label>
                <label className="block text-sm font-bold text-accentThrd">
                  Kata sandi
                  <input
                    className={`${input} mt-2`}
                    type="password"
                    autoComplete={
                      mode === "daftar" ? "new-password" : "current-password"
                    }
                    minLength={mode === "daftar" ? 8 : 1}
                    maxLength={72}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                    disabled={sibuk}
                  />
                  {mode === "daftar" && (
                    <span className="mt-1 block text-xs font-normal text-accentThrd">
                      Gunakan minimal 8 karakter.
                    </span>
                  )}
                </label>

                {galat && (
                  <p
                    role="alert"
                    className="rounded-md border border-red-600 bg-red-50 px-4 py-3 text-sm text-red-600"
                  >
                    {galat}
                  </p>
                )}

                <motion.button
                  type="submit"
                  disabled={sibuk || status === "memeriksa" || !captchaSiap}
                  className={`h-fit w-full cursor-pointer ${[!captchaSiap, status] ? "disabled:cursor-not-allowed disabled:grayscale" : status === "memeriksa" ? "disabled:cursor-wait disabled:grayscale" : ""}`}
                  initial="rest"
                  whileTap="tap"
                  animate="rest"
                >
                  <motion.div
                    className="rounded-full border p-2 px-4"
                    variants={{
                      rest: {
                        color: "#ffffff",
                        backgroundColor: "var(--color-side)",
                        borderColor: "var(--color-side)",
                      },
                      tap: {
                        color: "var(--color-side)",
                        backgroundColor: "#ffffff",
                      },
                    }}
                    transition={{
                      duration: 0,
                    }}
                  >
                    <span className="flex items-center justify-center gap-3">
                      {sibuk
                        ? "Memproses…"
                        : mode === "masuk"
                          ? "Masuk dan lanjutkan"
                          : "Buat akun dan lanjutkan"}
                    </span>
                  </motion.div>
                </motion.button>
              </form>
              <p className="text-center text-xs leading-5 text-quaternary">
                Nomor WhatsApp menjadi identitas akun Anda. Dengan membuat akun,
                Anda menyetujui pemrosesan data sesuai{" "}
                <Link
                  to="/kebijakan-privasi"
                  className="font-semibold underline"
                >
                  Kebijakan Privasi
                </Link>
                .
              </p>
            </div>

            <div className="contain-l absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
          </section>

          <section className="relative h-fit w-full lg:w-fit select-none">
            <div className="contain-r relative z-1 space-y-5 rounded-sm border-2 border-accentThrd bg-tertiary p-4">
              <CaptchaSendiri
                onChange={setCaptcha}
                resetKey={resetCaptcha}
                disabled={sibuk}
                endpoint="/captcha/login"
              />

              {galat && (
                <p
                  role="alert"
                  className="rounded-xl border border-red-600 bg-red-50 px-4 py-3 text-sm text-red-600"
                >
                  {galat}
                </p>
              )}
            </div>

            <div className="contain-r absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
          </section>
        </section>
      </main>
      <Footer />
    </div>
  );
}
