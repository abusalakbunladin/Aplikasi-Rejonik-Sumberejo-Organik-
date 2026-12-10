import { useEffect, useState } from "react";
import { motion } from "motion/react";
import { Link } from "react-router-dom";
import { api } from "../../lib/api.js";
import { ambilKonfigurasi } from "../../lib/konfigurasi.js";
import { headerCaptcha, pesanGalatCaptcha } from "../../lib/captcha.js";
import { useKonten } from "../../lib/konten.js";
import CaptchaSendiri from "../pemesanan/CaptchaSendiri.jsx";

const input =
  "w-full rounded-sm border-2 border-accentThrd bg-white p-2 text-sm font-medium text-quaternary outline-none focus:border-side disabled:opacity-60";
const label = "mb-1 block text-xs font-bold text-quaternary";

const AWAL = { nama: "", kontak: "", subjek: "", pesan: "", situs_web: "" };

// Formulir halaman Kontak. Pesan disimpan di backend dan dibaca admin lewat menu "Pesan Masuk".
// Teks labelnya diatur di admin (Kontak > Formulir kirim pesan).
export default function FormulirKontak() {
  const { satu } = useKonten("kontak");
  const d = satu("formulir").data;
  const [isi, setIsi] = useState(AWAL);
  const [captcha, setCaptcha] = useState({
    aktif: false,
    siap: false,
    galat: "",
  });
  const [dataCaptcha, setDataCaptcha] = useState({ id: null, jawaban: "" });
  const [resetKey, setResetKey] = useState(0);
  const [status, setStatus] = useState({ jenis: "diam", teks: "" });

  useEffect(() => {
    let batal = false;
    ambilKonfigurasi()
      .then((k) => {
        if (!batal)
          setCaptcha({ aktif: k.captcha_aktif, siap: true, galat: "" });
      })
      .catch((e) => {
        if (!batal)
          setCaptcha({
            aktif: false,
            siap: false,
            galat: e.message || "Konfigurasi keamanan tidak dapat dimuat.",
          });
      });
    return () => {
      batal = true;
    };
  }, []);

  async function muatKonfigurasi() {
    setCaptcha((nilai) => ({ ...nilai, siap: false, galat: "" }));
    try {
      const k = await ambilKonfigurasi({ muatUlang: true });
      setCaptcha({ aktif: k.captcha_aktif, siap: true, galat: "" });
    } catch (e) {
      setCaptcha({
        aktif: false,
        siap: false,
        galat: e.message || "Konfigurasi keamanan tidak dapat dimuat.",
      });
    }
  }

  const ubah = (kolom) => (e) =>
    setIsi((s) => ({ ...s, [kolom]: e.target.value }));
  const mengirim = status.jenis === "kirim";
  const bisaKirim =
    !mengirim &&
    captcha.siap &&
    (!captcha.aktif || Boolean(dataCaptcha.id && dataCaptcha.jawaban));

  async function kirim(e) {
    e.preventDefault();
    if (!bisaKirim) return;
    setStatus({ jenis: "kirim", teks: "" });
    try {
      await api("/pesan-kontak", {
        method: "POST",
        body: { ...isi, situs_web: isi.situs_web || undefined },
        headers: captcha.aktif ? headerCaptcha(dataCaptcha) : undefined,
      });
      setIsi(AWAL);
      setStatus({
        jenis: "berhasil",
        teks: d.pesan_sukses || "Terima kasih, pesan Anda sudah kami terima.",
      });
    } catch (err) {
      setStatus({
        jenis: "galat",
        teks: captcha.aktif
          ? pesanGalatCaptcha(err.status, err.message)
          : err.message,
      });
    } finally {
      setDataCaptcha({ id: null, jawaban: "" });
      if (captcha.aktif) setResetKey((n) => n + 1);
    }
  }

  return (
    <form
      onSubmit={kirim}
      className="flex w-full flex-col gap-4"
      aria-busy={mengirim}
    >
      <div>
        <label htmlFor="kontak-nama" className={label}>
          {d.label_nama} <span aria-hidden="true" className="text-red-600">*</span>
        </label>
        <input
          id="kontak-nama"
          className={input}
          value={isi.nama}
          onChange={ubah("nama")}
          maxLength={100}
          required
          autoComplete="name"
          disabled={mengirim}
        />
      </div>
      <div>
        <label htmlFor="kontak-kontak" className={label}>
          {d.label_kontak} <span aria-hidden="true" className="text-red-600">*</span>
        </label>
        <input
          id="kontak-kontak"
          className={input}
          value={isi.kontak}
          onChange={ubah("kontak")}
          maxLength={100}
          required
          autoComplete="email"
          disabled={mengirim}
        />
      </div>
      <div>
        <label htmlFor="kontak-subjek" className={label}>
          {d.label_subjek}
        </label>
        <input
          id="kontak-subjek"
          className={input}
          value={isi.subjek}
          onChange={ubah("subjek")}
          maxLength={150}
          disabled={mengirim}
        />
      </div>
      <div>
        <label htmlFor="kontak-pesan" className={label}>
          {d.label_pesan} <span aria-hidden="true" className="text-red-600">*</span>
        </label>
        <textarea
          id="kontak-pesan"
          className={`${input} min-h-28 resize-y`}
          value={isi.pesan}
          onChange={ubah("pesan")}
          minLength={5}
          maxLength={250}
          required
          disabled={mengirim}
        />
        <span className="mt-1 block text-right text-xs text-quaternary/70">{isi.pesan.length}/250 karakter</span>
      </div>

      {/* Kolom jebakan bot: tersembunyi dari manusia dan pembaca layar */}
      <div
        aria-hidden="true"
        className="absolute left-[-9999px] h-0 w-0 overflow-hidden"
      >
        <label>
          Situs web
          <input
            tabIndex={-1}
            autoComplete="off"
            value={isi.situs_web}
            onChange={ubah("situs_web")}
          />
        </label>
      </div>

      <p className="text-xs leading-5 text-quaternary">
        Informasi pada formulir ini digunakan untuk menanggapi pesan Anda. Baca{" "}
        <Link
          to="/kebijakan-privasi"
          target="_blank"
          rel="noopener noreferrer"
          className="font-semibold underline"
        >
          Kebijakan Privasi
        </Link>
        .
      </p>
      {!captcha.siap && (
        <div className="space-y-2" role="alert">
          <p className="rounded-sm border-2 border-red-300 bg-red-50 p-3 text-sm font-medium text-red-800">
            {captcha.galat || "Memuat pengaturan keamanan…"}
          </p>
          <button
            type="button"
            onClick={() => void muatKonfigurasi()}
            className="min-h-11 rounded-full border-2 border-primary px-5 py-2 font-bold text-primary"
          >
            Muat ulang
          </button>
        </div>
      )}
      {captcha.aktif && captcha.siap && (
        <CaptchaSendiri
          onChange={setDataCaptcha}
          resetKey={resetKey}
          disabled={mengirim}
        />
      )}

      {status.jenis === "galat" && (
        <p
          role="alert"
          className="rounded-sm border-2 border-red-300 bg-red-50 p-3 text-sm font-medium text-red-800"
        >
          {status.teks}
        </p>
      )}
      {status.jenis === "berhasil" && (
        <p
          role="status"
          className="rounded-sm border-2 border-side bg-white p-3 text-sm font-medium text-primary"
        >
          {status.teks}
        </p>
      )}

      <motion.button
        type="submit"
        disabled={!bisaKirim}
        className="h-fit w-full cursor-pointer disabled:cursor-not-allowed disabled:opacity-50"
        initial="rest"
        whileHover="hover"
        whileTap="tap"
        animate="rest"
      >
        <motion.div
          className="relative w-full overflow-hidden rounded-full border bg-white p-2 px-5"
          variants={{
            rest: {
              borderColor: "var(--color-side)",
              color: "var(--color-side)",
            },
            hover: {
              color: bisaKirim ? "#ffffff" : "var(--color-side)",
            },
          }}
        >
          <span className="font-medium relative z-1">
            {mengirim ? "Mengirim…" : d.tombol_kirim}
          </span>

          <motion.div
            className="absolute top-0 left-1/2 h-10 w-10 -translate-x-1/2 rounded-full bg-side"
            variants={{
              rest: {
                scale: 0,
              },
              hover: {
                scale: bisaKirim ? 8.5 : 0,
              },
              tap: {
                scale: 0,
              },
            }}
            transition={{
              duration: 0.1,
            }}
          />
        </motion.div>
      </motion.button>
    </form>
  );
}
