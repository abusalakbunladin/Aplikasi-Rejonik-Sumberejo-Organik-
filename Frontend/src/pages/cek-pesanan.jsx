import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Navbar from "./components/navbar.jsx";
import Footer from "./components/footer.jsx";
import { api } from "../lib/api.js";
import { ambilKonfigurasi } from "../lib/konfigurasi.js";
import { headerCaptcha, pesanGalatCaptcha } from "../lib/captcha.js";
import { useKontak } from "../lib/konten.js";
import CaptchaSendiri from "./pemesanan/CaptchaSendiri.jsx";
import { adaTokenPesananLokal, labelTahapPesanan, rp } from "./pemesanan/util.js";
import { PesanGalat } from "./pemesanan/ui.jsx";
import "./pemesanan/pemesanan.css";

const input = "w-full rounded-xl border border-[#d8e0d0] bg-white px-4 py-3 text-base text-[#33442b] outline-none transition focus:border-[#446c31] focus:ring-2 focus:ring-[#446c31]/15 disabled:opacity-60";
const label = "mb-2 block text-sm font-bold text-[#3b4c32]";
const labelStatus = {
  menunggu_alamat: "bg-amber-100 text-amber-900",
  menunggu_pembayaran: "bg-orange-100 text-orange-900",
  dikonfirmasi: "bg-green-100 text-green-900",
  ditolak: "bg-red-100 text-red-900",
  dibatalkan: "bg-stone-200 text-stone-800",
  kedaluwarsa: "bg-stone-200 text-stone-800",
};
const bantuanTahap = {
  menunggu_alamat: "Pesanan menunggu pemeriksaan dan konfirmasi admin.",
  menunggu_pembayaran: "Alamat atau pengambilan sudah dikonfirmasi. Selesaikan pembayaran melalui WhatsApp admin.",
  dikonfirmasi: "Pembayaran sudah dikonfirmasi oleh admin. Terima kasih telah berbelanja.",
  ditolak: "Pesanan ini ditolak. Hubungi kami melalui WhatsApp bila memerlukan penjelasan.",
  dibatalkan: "Pesanan ini sudah dibatalkan.",
  kedaluwarsa: "Pesanan ini sudah kedaluwarsa.",
};

function tanggalWIB(nilai) {
  const tanggal = new Date(nilai);
  if (Number.isNaN(tanggal.getTime())) return "Tanggal tidak tersedia";
  return new Intl.DateTimeFormat("id-ID", {
    dateStyle: "long",
    timeStyle: "short",
    timeZone: "Asia/Jakarta",
  }).format(tanggal) + " WIB";
}

function KartuPesanan({ pesanan }) {
  const tokenLokal = adaTokenPesananLokal(pesanan.id);
  const namaTahap = labelTahapPesanan(pesanan.tahap);
  return (
    <article className="space-y-5 rounded-3xl border border-[#dce5d4] bg-white p-5 shadow-sm sm:p-7" data-testid={`hasil-pesanan-${pesanan.id}`}>
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <p className="text-xs font-semibold tracking-wide text-[#74816d] uppercase">Nomor Pesanan</p>
          <h2 className="text-2xl font-extrabold text-[#1e4800]">#{pesanan.id}</h2>
          <p className="text-sm text-[#68735f]">{tanggalWIB(pesanan.tanggal)}</p>
          <p className="text-sm font-medium text-[#52634a]">
            {pesanan.metode === "kirim" ? "Dikirim ke alamat" : pesanan.metode === "ambil" ? "Diambil di lokasi toko" : pesanan.metode}
          </p>
        </div>
        <span className={`inline-flex min-h-8 items-center rounded-full px-4 py-2 text-xs font-bold ${labelStatus[pesanan.tahap] || "bg-slate-100 text-slate-800"}`}>
          {namaTahap}
        </span>
      </header>

      <div className="space-y-3">
        <h3 className="text-sm font-bold text-[#36472e]">Produk yang dipesan</h3>
        {(pesanan.items || []).map((item, indeks) => (
          <div key={`${pesanan.id}-${indeks}`} className="flex flex-wrap items-start justify-between gap-2 border-b border-dashed border-[#e4e9df] pb-3 last:border-b-0">
            <div className="min-w-0 flex-1">
              <p className="font-semibold text-[#34442c]">{item.nama_produk}</p>
              <p className="mt-1 text-sm text-[#737d6b]">
                {item.berat == null ? "Berat tidak tersedia" : `${Number(item.berat).toLocaleString("id-ID")} kg`}
                {" · "}{item.jumlah} kemasan
              </p>
            </div>
            <p className="text-sm font-semibold text-[#446c31]">{rp(item.harga_saat_itu)} / kemasan</p>
          </div>
        ))}
      </div>

      <div className="space-y-2 rounded-2xl bg-[#f6f8f3] p-4">
        <div className="flex items-center justify-between gap-4 text-sm text-[#5d6954]">
          <span>Ongkos kirim</span>
          <span className="font-semibold">{rp(pesanan.ongkir)}</span>
        </div>
        <div className="flex items-center justify-between gap-4 border-t border-[#dfe7d8] pt-3">
          <span className="font-bold text-[#34442c]">Total</span>
          <span className="text-xl font-extrabold text-[#1e4800]">{rp(pesanan.total)}</span>
        </div>
      </div>

      <p className="rounded-xl bg-[#f8faf5] px-4 py-3 text-sm leading-6 text-[#59664f]">
        {bantuanTahap[pesanan.tahap] || "Status pesanan mengikuti informasi terbaru dari server."}
      </p>
      {tokenLokal && (
        <Link to={`/pesan/${pesanan.id}`} className="inline-flex min-h-11 items-center rounded-full border border-[#446c31] px-5 py-2 text-sm font-bold text-[#315320] transition hover:bg-[#f1f6eb] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#446c31]">
          Buka pesanan
        </Link>
      )}
    </article>
  );
}

export default function CekPesanan() {
  const { linkWa } = useKontak();
  const [noTelepon, setNoTelepon] = useState("");
  const [captcha, setCaptcha] = useState({ aktif: false, siap: false, galat: "" });
  const [dataCaptcha, setDataCaptcha] = useState({ id: null, jawaban: "" });
  const [resetCaptcha, setResetCaptcha] = useState(0);
  const [status, setStatus] = useState("awal");
  const [hasil, setHasil] = useState([]);
  const [pesan, setPesan] = useState("");
  const [retryAfter, setRetryAfter] = useState(null);

  useEffect(() => {
    const sebelumnya = document.head.querySelector('meta[name="robots"]');
    const isiSebelumnya = sebelumnya?.getAttribute("content");
    const meta = sebelumnya || document.createElement("meta");
    meta.setAttribute("name", "robots");
    meta.setAttribute("content", "noindex,nofollow");
    if (!sebelumnya) document.head.appendChild(meta);
    return () => {
      if (sebelumnya) {
        if (isiSebelumnya === null) sebelumnya.removeAttribute("content");
        else sebelumnya.setAttribute("content", isiSebelumnya);
      } else {
        meta.remove();
      }
    };
  }, []);

  async function muatKonfigurasi(paksa = false) {
    setCaptcha((nilai) => ({ ...nilai, siap: false, galat: "" }));
    try {
      const nilai = await ambilKonfigurasi({ muatUlang: paksa });
      setCaptcha({ aktif: nilai.captcha_aktif, siap: true, galat: "" });
    } catch (e) {
      setCaptcha({ aktif: false, siap: false, galat: e.message || "Konfigurasi keamanan tidak dapat dimuat." });
    }
  }

  useEffect(() => {
    let aktif = true;
    (async () => {
      try {
        const nilai = await ambilKonfigurasi();
        if (aktif) setCaptcha({ aktif: nilai.captcha_aktif, siap: true, galat: "" });
      } catch (e) {
        if (aktif) setCaptcha({ aktif: false, siap: false, galat: e.message || "Konfigurasi keamanan tidak dapat dimuat." });
      }
    })();
    return () => { aktif = false; };
  }, []);

  async function kirim(e) {
    e.preventDefault();
    if (status === "memuat") return;
    if (!captcha.siap) {
      setStatus("galat");
      setPesan(captcha.galat || "Status CAPTCHA belum diketahui. Muat ulang pengaturan keamanan.");
      return;
    }
    if (captcha.aktif && (!dataCaptcha.id || !dataCaptcha.jawaban)) {
      setStatus("captcha");
      setPesan("Selesaikan soal CAPTCHA terlebih dahulu.");
      return;
    }

    const telepon = noTelepon;
    setNoTelepon(""); // kosongkan setelah dikirim; nomor tidak ditampilkan ulang bersama hasil
    setStatus("memuat");
    setPesan("");
    setRetryAfter(null);
    setHasil([]);
    try {
      const data = await api("/order/cek", {
        method: "POST",
        body: { no_telepon: telepon },
        headers: captcha.aktif ? headerCaptcha(dataCaptcha) : undefined,
      });
      const daftar = Array.isArray(data) ? data : [];
      if (daftar.length) {
        setHasil(daftar);
        setStatus("hasil");
      } else {
        setStatus("tidak-ditemukan");
      }
    } catch (galat) {
      if (galat.status === 404) {
        setStatus("tidak-ditemukan");
      } else if (galat.status === 429) {
        setStatus("batas");
        setRetryAfter(galat.retryAfter || null);
      } else if (galat.status === 400 && captcha.aktif) {
        setStatus("captcha");
        setPesan(pesanGalatCaptcha(galat.status, galat.message));
      } else if (galat.status === 0) {
        setStatus("jaringan");
        setPesan("Tidak dapat terhubung ke server. Periksa koneksi internet lalu coba lagi.");
      } else {
        setStatus("galat");
        setPesan(galat.message || "Terjadi kesalahan. Silakan coba lagi.");
      }
    } finally {
      setDataCaptcha({ id: null, jawaban: "" });
      if (captcha.aktif) setResetCaptcha((nilai) => nilai + 1);
    }
  }

  const memuat = status === "memuat";

  return (
    <div className="app">
      <Navbar />
      <main className="min-h-screen min-h-dvh bg-linear-to-b from-[#f2f5f0] to-[#f6f7eb] px-4 pt-28 pb-20 sm:px-8 sm:pt-32">
        <div className="mx-auto w-full max-w-4xl space-y-8">
          <header className="space-y-3 text-center">
            <p className="text-sm font-bold tracking-[0.18em] text-[#78936a] uppercase">Sumberejo Organik</p>
            <h1 className="text-3xl font-extrabold text-[#1e4800] sm:text-4xl">Cek Pesanan</h1>
            <p className="mx-auto max-w-2xl text-sm leading-6 text-[#68735f] sm:text-base">
              Masukkan nomor telepon / WhatsApp yang digunakan saat memesan untuk melihat riwayat pesanan Anda.
            </p>
          </header>

          <form onSubmit={kirim} className="space-y-5 rounded-3xl border border-[#dce5d4] bg-white p-5 shadow-sm sm:p-8" aria-busy={memuat}>
            <div>
              <label htmlFor="cek-no-telepon" className={label}>Nomor telepon / WhatsApp <span aria-hidden="true" className="text-red-600">*</span></label>
              <input
                id="cek-no-telepon"
                className={input}
                type="tel"
                inputMode="tel"
                autoComplete="tel"
                value={noTelepon}
                onChange={(e) => setNoTelepon(e.target.value)}
                placeholder="081234567890"
                maxLength={25}
                required
                disabled={memuat || !captcha.siap}
              />
            </div>

            {!captcha.siap && (
              <div className="space-y-2" role="alert">
                <PesanGalat>{captcha.galat || "Memuat pengaturan keamanan…"}</PesanGalat>
                <button type="button" onClick={() => void muatKonfigurasi(true)} className="min-h-11 rounded-full border border-[#1e4800] px-4 py-2 text-sm font-bold text-[#1e4800]">Muat ulang</button>
              </div>
            )}
            {captcha.aktif && captcha.siap && (
              <CaptchaSendiri onChange={setDataCaptcha} resetKey={resetCaptcha} disabled={memuat} />
            )}

            {status === "galat" && <PesanGalat>{pesan}</PesanGalat>}
            {status === "captcha" && <PesanGalat>{pesan}</PesanGalat>}
            {status === "jaringan" && <PesanGalat>{pesan}</PesanGalat>}
            {status === "batas" && (
              <PesanGalat>
                Terlalu banyak percobaan. Silakan coba lagi nanti.
                {retryAfter && <span className="mt-1 block">Coba lagi dalam {retryAfter} detik.</span>}
              </PesanGalat>
            )}
            {status === "tidak-ditemukan" && (
              <div role="status" className="space-y-4 rounded-2xl border border-amber-200 bg-amber-50 p-5 text-sm leading-6 text-amber-950">
                <p className="font-bold">Pesanan tidak ditemukan</p>
                <p>Periksa kembali nomor telepon / WhatsApp yang Anda gunakan saat memesan. Demi perlindungan privasi, kami tidak dapat memastikan apakah nomor ini belum pernah memesan atau data pembeli sudah dianonimkan setelah lebih dari 12 bulan.</p>
                <p>Anda dapat menghubungi kami melalui WhatsApp dan menyebutkan nomor pesanan.</p>
                <div className="flex flex-wrap gap-3">
                  {linkWa && <a href={linkWa} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center rounded-full bg-[#1e4800] px-5 py-2 font-bold text-white hover:bg-[#2a5f05]">Hubungi WhatsApp</a>}
                  <Link to="/pesan" className="inline-flex min-h-11 items-center rounded-full border border-[#1e4800] px-5 py-2 font-bold text-[#1e4800] hover:bg-white">Pesan lagi</Link>
                </div>
              </div>
            )}

            <button
              type="submit"
              disabled={memuat || !captcha.siap || (captcha.aktif && (!dataCaptcha.id || !dataCaptcha.jawaban))}
              className="inline-flex min-h-12 w-full items-center justify-center rounded-full bg-[#1e4800] px-6 py-3 font-bold text-white transition hover:bg-[#2a5f05] active:opacity-80 disabled:cursor-wait disabled:opacity-60 sm:w-auto"
            >
              {memuat ? "Memeriksa pesanan…" : "Cek Pesanan"}
            </button>
          </form>

          {status === "hasil" && (
            <section className="space-y-5" aria-live="polite">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-xl font-extrabold text-[#1e4800]">Riwayat Pesanan</h2>
                <p className="text-sm text-[#68735f]">{hasil.length} pesanan ditemukan</p>
              </div>
              {hasil.map((pesanan) => <KartuPesanan key={pesanan.id} pesanan={pesanan} />)}
            </section>
          )}
        </div>
      </main>
      <Footer />
    </div>
  );
}
