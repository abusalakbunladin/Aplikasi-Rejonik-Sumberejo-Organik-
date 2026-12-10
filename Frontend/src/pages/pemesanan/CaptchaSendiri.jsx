import { useEffect, useRef, useState } from "react";
import { motion } from "motion/react";
import {
  ambilSoalCaptcha,
  normalisasiJawabanCaptcha,
} from "../../lib/captcha.js";

const tombol = "w-fit h-fit disabled:cursor-wait disabled:grayscale";

export default function CaptchaSendiri({
  onChange,
  resetKey = 0,
  disabled = false,
  endpoint = "/captcha",
}) {
  const [soal, setSoal] = useState(null);
  const [jawaban, setJawaban] = useState("");
  const [status, setStatus] = useState("memuat");
  const [galat, setGalat] = useState("");
  const [pesanStatus, setPesanStatus] = useState("Memuat soal CAPTCHA…");
  const [ulangManual, setUlangManual] = useState(0);
  const inputJawaban = useRef(null);
  const onChangeRef = useRef(onChange);

  useEffect(() => {
    onChangeRef.current = onChange;
  }, [onChange]);

  useEffect(() => {
    let aktif = true;
    void Promise.resolve()
      .then(() => {
        if (!aktif) return null;
        setSoal(null);
        setJawaban("");
        setGalat("");
        setPesanStatus("Memuat soal CAPTCHA…");
        setStatus("memuat");
        onChangeRef.current?.({ id: null, jawaban: "" });
        return ambilSoalCaptcha(endpoint);
      })
      .then((hasil) => {
        if (!aktif || !hasil) return;
        if (
          !hasil?.id ||
          !String(hasil?.gambar ?? "").startsWith("data:image/svg+xml;base64,")
        ) {
          throw new Error("Server mengirim soal CAPTCHA yang tidak lengkap.");
        }
        setSoal(hasil);
        setStatus("siap");
        setPesanStatus(
          resetKey > 0 || ulangManual > 0
            ? "Soal CAPTCHA baru telah dimuat."
            : "Soal CAPTCHA siap dijawab.",
        );
        if (resetKey > 0 || ulangManual > 0) inputJawaban.current?.focus();
      })
      .catch(() => {
        if (!aktif) return;
        setSoal(null);
        setGalat(
          "Soal CAPTCHA belum bisa dimuat. Periksa koneksi lalu tekan Coba lagi.",
        );
        setStatus("galat");
        onChangeRef.current?.({ id: null, jawaban: "" });
      });

    return () => {
      aktif = false;
    };
  }, [endpoint, resetKey, ulangManual]);

  function ubahJawaban(nilai) {
    const normal = normalisasiJawabanCaptcha(nilai);
    setJawaban(normal);
    onChangeRef.current?.({ id: soal?.id ?? null, jawaban: normal });
  }

  function gantiSoal() {
    setUlangManual((nilai) => nilai + 1);
  }

  return (
    <section
      className="space-y-3 rounded-md border-2 border-primary bg-white p-4 select-none"
      aria-label="Verifikasi anti-robot"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="font-bold text-primary">Verifikasi anti-robot</h3>
          <p className="mt-1 text-sm text-quaternary">
            Hitung soal berikut, lalu masukkan hasilnya.
          </p>
        </div>
        <motion.button
          type="button"
          className={tombol}
          onClick={gantiSoal}
          disabled={disabled || status === "memuat"}
          initial="rest"
          whileTap="tap"
        >
          <motion.div
            className="rounded-full border p-2 px-4"
            variants={{
              rest: {
                backgroundColor: "var(--color-side)",
                borderColor: "var(--color-side)",
                color: "#ffffff",
              },
              tap: {
                backgroundColor: "#ffffff",
                color: "var(--color-side)",
              },
            }}
            transition={{
              duration: 0,
            }}
          >
            <span className="font-bold">Ganti Soal</span>
          </motion.div>
        </motion.button>
      </div>

      {status === "memuat" && (
        <p
          role="status"
          aria-live="polite"
          className="rounded-md text-center w-full border-2 border-slate-500 bg-slate-50 px-4 py-3 text-sm text-slate-500"
        >
          Memuat soal CAPTCHA…
        </p>
      )}

      {status === "galat" && (
        <div className="space-y-2" role="alert">
          <p className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-800">
            {galat}
          </p>
          <button
            type="button"
            className={tombol}
            onClick={gantiSoal}
            disabled={disabled}
            initial="rest"
            whileTap="tap"
          >
            <motion.div
              className="rounded-full border p-2 px-4"
              variants={{
                rest: {
                  backgroundColor: "var(--color-side)",
                  borderColor: "var(--color-side)",
                  color: "#ffffff",
                },
                tap: {
                  backgroundColor: "#ffffff",
                  color: "var(--color-side)",
                },
              }}
              transition={{
                duration: 0,
              }}
            >
              <span className="font-bold">Coba Lagi</span>
            </motion.div>
          </button>
        </div>
      )}

      {status === "siap" && soal && (
        <>
          <div className="overflow-hidden rounded-md border-2 border-accentThrd bg-[#ffe6c1] p-2">
            <img
              src={soal.gambar}
              alt="Soal hitung CAPTCHA"
              className="mx-auto block h-auto max-h-28 max-w-full"
              draggable="false"
            />
          </div>
          <label
            htmlFor="jawaban-captcha"
            className="block text-sm font-semibold text-accentThrd"
          >
            Jawaban angka
          </label>
          <input
            ref={inputJawaban}
            id="jawaban-captcha"
            type="text"
            inputMode="numeric"
            autoComplete="off"
            pattern="[0-9]{1,4}"
            maxLength={4}
            value={jawaban}
            onChange={(e) => ubahJawaban(e.target.value)}
            disabled={disabled}
            placeholder="Masukkan hasil hitungan"
            className="min-h-12 w-full rounded-md border-2 border-accentThrd bg-white px-4 py-3 text-base text-accentThrd transition outline-none focus:border-side focus:ring-2 focus:ring-side/20 disabled:opacity-70 disabled:cursor-not-allowed"
          />
          <p
            role="status"
            aria-live="polite"
            className="text-xs leading-5 text-quaternary"
          >
            {pesanStatus} Jawaban tidak disimpan di perangkat.
          </p>
        </>
      )}
    </section>
  );
}
