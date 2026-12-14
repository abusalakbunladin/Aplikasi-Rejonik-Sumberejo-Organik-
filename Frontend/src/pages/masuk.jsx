import { useState, useRef, useEffect } from "react";
import { animate, stagger } from "animejs";
import { useInView, motion } from "motion/react";
import { useLocation, useNavigate } from "react-router-dom";
import Navbar from "./components/navbar.jsx";
import Footer from "./components/footer.jsx";
import { usePelanggan } from "../lib/usePelanggan.js";
import CaptchaSendiri from "./pemesanan/CaptchaSendiri.jsx";
import { headerCaptcha } from "../lib/captcha.js";

const input =
  "w-full rounded-md border-2 border-primary bg-white px-4 py-3 text-base text-primary placeholder:text-slate-400 outline-none transition focus:border-side focus:ring-2 focus:ring-side/40 disabled:cursor-not-allowed";

export default function MasukPelanggan() {
  const { masuk, daftar, mintaResetKataSandi, resetKataSandi, status } = usePelanggan();
  const navigate = useNavigate();
  const location = useLocation();
  const [mode, setMode] = useState("masuk");
  const [nama, setNama] = useState("");
  const [telepon, setTelepon] = useState("");
  const [password, setPassword] = useState("");
  const [konfirmasiPassword, setKonfirmasiPassword] = useState("");
  const [kodeReset, setKodeReset] = useState("");
  const [galat, setGalat] = useState("");
  const [pesanSukses, setPesanSukses] = useState("");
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
    setPesanSukses("");
    try {
      if (mode === "lupa") {
        const hasil = await mintaResetKataSandi(telepon, headerCaptcha(captcha));
        setPesanSukses(hasil.pesan || "Permintaan telah dikirim untuk ditinjau admin.");
        setCaptcha({ id: null, jawaban: "" });
        setResetCaptcha((n) => n + 1);
        return;
      }
      if (mode === "reset") {
        if (password !== konfirmasiPassword) {
          setGalat("Konfirmasi kata sandi baru belum sama.");
          return;
        }
        const hasil = await resetKataSandi({ no_telepon: telepon, kode_reset: kodeReset, password }, headerCaptcha(captcha));
        setMode("masuk");
        setPassword("");
        setKonfirmasiPassword("");
        setKodeReset("");
        setCaptcha({ id: null, jawaban: "" });
        setPesanSukses(hasil.pesan || "Kata sandi berhasil diubah. Silakan masuk kembali.");
        setResetCaptcha((n) => n + 1);
        return;
      }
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
      setCaptcha({ id: null, jawaban: "" });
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
                  {mode === "masuk" ? "Masuk ke akun" : mode === "daftar" ? "Buat akun pelanggan" : mode === "lupa" ? "Lupa kata sandi" : "Atur kata sandi baru"}
                </h1>

                <p className="text-sm leading-6 text-accentThrd">
                  {mode === "lupa"
                    ? "Ajukan permintaan reset. Admin akan memverifikasi identitas Anda melalui WhatsApp terdaftar."
                    : mode === "reset"
                      ? "Masukkan kode sekali pakai yang diberikan admin setelah verifikasi."
                      : "Masuk untuk melanjutkan pemesanan dan melihat status pesanan Anda."}
                </p>
              </header>

              {(mode === "masuk" || mode === "daftar") ? <div className="grid grid-cols-2 rounded-full border-2 border-side bg-white p-1 text-sm font-bold">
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
              </div> : <button type="button" className="min-h-10 text-sm font-semibold text-primary underline" onClick={() => { setMode("masuk"); setGalat(""); setPesanSukses(""); }}>Kembali ke masuk</button>}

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
                  Nomor WhatsApp terdaftar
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
                {mode === "reset" && <label className="block text-sm font-bold text-accentThrd">
                  Kode reset dari admin
                  <input className={`${input} mt-2 font-mono`} autoComplete="one-time-code" minLength={20} maxLength={100} value={kodeReset} onChange={(e) => setKodeReset(e.target.value)} required disabled={sibuk} />
                </label>}
                {mode !== "lupa" && <>
                  <label className="block text-sm font-bold text-accentThrd">
                    {mode === "reset" ? "Kata sandi baru" : "Kata sandi"}
                    <input
                      className={`${input} mt-2`}
                      type="password"
                      autoComplete={mode === "masuk" ? "current-password" : "new-password"}
                      minLength={mode === "masuk" ? 1 : 8}
                      maxLength={72}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      required
                      disabled={sibuk}
                    />
                    {(mode === "daftar" || mode === "reset") && <span className="mt-1 block text-xs font-normal text-accentThrd">Gunakan minimal 8 karakter.</span>}
                  </label>
                  {mode === "reset" && <label className="block text-sm font-bold text-accentThrd">
                    Ulangi kata sandi baru
                    <input className={`${input} mt-2`} type="password" autoComplete="new-password" minLength={8} maxLength={72} value={konfirmasiPassword} onChange={(e) => setKonfirmasiPassword(e.target.value)} required disabled={sibuk} />
                  </label>}
                </>}
                {mode === "masuk" && <button type="button" className="-mt-3 min-h-8 text-left text-sm font-semibold text-primary underline" onClick={() => { setMode("lupa"); setPassword(""); setGalat(""); setPesanSukses(""); }}>Lupa kata sandi?</button>}

                {galat && (
                  <p
                    role="alert"
                    className="rounded-md border border-red-600 bg-red-50 px-4 py-3 text-sm text-red-600"
                  >
                    {galat}
                  </p>
                )}
                {pesanSukses && <p role="status" className="rounded-md border border-green-700/20 bg-green-50 px-4 py-3 text-sm text-green-800">{pesanSukses}</p>}

                <motion.button
                  type="submit"
                  disabled={sibuk || status === "memeriksa" || !captchaSiap}
                  className={`h-fit w-full cursor-pointer ${sibuk || status === "memeriksa" || !captchaSiap ? "disabled:cursor-not-allowed disabled:grayscale" : ""}`}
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
                          : mode === "daftar"
                            ? "Buat akun dan lanjutkan"
                            : mode === "lupa"
                              ? "Kirim permintaan ke admin"
                              : "Ubah kata sandi"}
                    </span>
                  </motion.div>
                </motion.button>
              </form>
              {mode === "lupa" && <div className="space-y-2 text-center text-sm">
                <p className="text-quaternary">Setelah admin memverifikasi identitas Anda, minta kode reset melalui WhatsApp yang terdaftar.</p>
                <button type="button" className="min-h-10 font-semibold text-primary underline" onClick={() => { setMode("reset"); setPassword(""); setKonfirmasiPassword(""); setGalat(""); setPesanSukses(""); }}>Saya sudah menerima kode dari admin</button>
              </div>}
              {(mode === "masuk" || mode === "daftar") && <p className="text-center text-xs leading-5 text-quaternary">
                Nomor WhatsApp menjadi identitas akun Anda dan digunakan untuk mengelola akun serta pesanan.
              </p>}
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
