import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import Navbar from "./components/navbar.jsx";
import Footer from "./components/footer.jsx";
import { usePelanggan } from "../lib/usePelanggan.js";
import CaptchaSendiri from "./pemesanan/CaptchaSendiri.jsx";
import { headerCaptcha } from "../lib/captcha.js";

const input = "w-full rounded-xl border border-[#d8e0d0] bg-white px-4 py-3 text-base text-[#33442b] outline-none transition focus:border-[#446c31] focus:ring-2 focus:ring-[#446c31]/15 disabled:opacity-60";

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
      if (mode === "daftar") await daftar(nama, telepon, password, headerCaptcha(captcha));
      else await masuk(telepon, password, headerCaptcha(captcha));
      const tujuan = location.state?.from;
      navigate(tujuan?.pathname ? `${tujuan.pathname}${tujuan.search || ""}${tujuan.hash || ""}` : "/akun", { replace: true });
    } catch (error) {
      setGalat(error.message || "Tidak dapat memproses akun. Silakan coba lagi.");
      setResetCaptcha((n) => n + 1);
    } finally {
      setSibuk(false);
    }
  }

  return (
    <div className="app">
      <Navbar />
      <main className="min-h-screen min-h-dvh bg-linear-to-b from-[#f2f5f0] to-[#f6f7eb] px-4 pt-28 pb-20 sm:pt-32">
        <section className="mx-auto w-full max-w-xl space-y-6 rounded-3xl border border-[#dce5d4] bg-white p-6 shadow-sm sm:p-9">
          <header className="space-y-2 text-center">
            <p className="text-xs font-bold tracking-[0.18em] text-[#78936a] uppercase">Sumberejo Organik</p>
            <h1 className="text-3xl font-extrabold text-[#1e4800]">{mode === "masuk" ? "Masuk ke akun" : "Buat akun pelanggan"}</h1>
            <p className="text-sm leading-6 text-[#68735f]">Masuk untuk melanjutkan pemesanan dan melihat status pesanan Anda.</p>
          </header>

          <div className="grid grid-cols-2 rounded-full bg-[#f2f5f0] p-1 text-sm font-bold">
            <button type="button" onClick={() => { setMode("masuk"); setGalat(""); }} className={`min-h-11 rounded-full ${mode === "masuk" ? "bg-[#1e4800] text-white" : "text-[#52634a]"}`}>Masuk</button>
            <button type="button" onClick={() => { setMode("daftar"); setGalat(""); }} className={`min-h-11 rounded-full ${mode === "daftar" ? "bg-[#1e4800] text-white" : "text-[#52634a]"}`}>Daftar</button>
          </div>

          <form onSubmit={kirim} className="space-y-5" aria-busy={sibuk}>
            {mode === "daftar" && (
              <label className="block text-sm font-bold text-[#3b4c32]">Nama lengkap
                <input className={`${input} mt-2`} autoComplete="name" maxLength={60} value={nama} onChange={(e) => setNama(e.target.value)} required disabled={sibuk} />
              </label>
            )}
            <label className="block text-sm font-bold text-[#3b4c32]">Nomor WhatsApp
              <input className={`${input} mt-2`} type="tel" inputMode="tel" autoComplete="tel" placeholder="081234567890" maxLength={25} value={telepon} onChange={(e) => setTelepon(e.target.value)} required disabled={sibuk} />
            </label>
            <label className="block text-sm font-bold text-[#3b4c32]">Kata sandi
              <input className={`${input} mt-2`} type="password" autoComplete={mode === "daftar" ? "new-password" : "current-password"} minLength={mode === "daftar" ? 8 : 1} maxLength={72} value={password} onChange={(e) => setPassword(e.target.value)} required disabled={sibuk} />
              {mode === "daftar" && <span className="mt-1 block text-xs font-normal text-[#68735f]">Gunakan minimal 8 karakter.</span>}
            </label>
            <CaptchaSendiri onChange={setCaptcha} resetKey={resetCaptcha} disabled={sibuk} endpoint="/captcha/login" />
            {galat && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{galat}</p>}
            <button type="submit" disabled={sibuk || status === "memeriksa" || !captchaSiap} className="min-h-12 w-full rounded-full bg-[#1e4800] px-6 py-3 font-bold text-white transition hover:bg-[#2a5f05] disabled:cursor-wait disabled:opacity-60">
              {sibuk ? "Memproses…" : mode === "masuk" ? "Masuk dan lanjutkan" : "Buat akun dan lanjutkan"}
            </button>
          </form>
          <p className="text-center text-xs leading-5 text-[#68735f]">Nomor WhatsApp menjadi identitas akun Anda. Dengan membuat akun, Anda menyetujui pemrosesan data sesuai <Link to="/kebijakan-privasi" className="font-semibold underline">Kebijakan Privasi</Link>.</p>
        </section>
      </main>
      <Footer />
    </div>
  );
}
