import { useEffect, useRef, useState } from "react";
import { ambilSoalCaptcha, normalisasiJawabanCaptcha } from "../../lib/captcha.js";

const tombol = "inline-flex min-h-11 items-center justify-center rounded-xl border border-[#1e4800] px-4 py-2 text-sm font-bold text-[#1e4800] transition hover:bg-[#f1f6eb] disabled:cursor-wait disabled:opacity-50";

export default function CaptchaSendiri({ onChange, resetKey = 0, disabled = false, endpoint = "/captcha" }) {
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
    void Promise.resolve().then(() => {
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
        if (!hasil?.id || !String(hasil?.gambar ?? "").startsWith("data:image/svg+xml;base64,")) {
          throw new Error("Server mengirim soal CAPTCHA yang tidak lengkap.");
        }
        setSoal(hasil);
        setStatus("siap");
        setPesanStatus(resetKey > 0 || ulangManual > 0 ? "Soal CAPTCHA baru telah dimuat." : "Soal CAPTCHA siap dijawab.");
        if (resetKey > 0 || ulangManual > 0) inputJawaban.current?.focus();
      })
      .catch(() => {
        if (!aktif) return;
        setSoal(null);
        setGalat("Soal CAPTCHA belum bisa dimuat. Periksa koneksi lalu tekan Coba lagi.");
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
    <section className="space-y-3 rounded-2xl border border-[#d8e0d0] bg-[#f7f9f4] p-4 sm:p-5" aria-label="Verifikasi anti-robot">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="font-bold text-[#1e4800]">Verifikasi anti-robot</h3>
          <p className="mt-1 text-sm text-[#59644f]">Hitung soal berikut, lalu masukkan hasilnya.</p>
        </div>
        <button type="button" className={tombol} onClick={gantiSoal} disabled={disabled || status === "memuat"}>
          Ganti soal
        </button>
      </div>

      {status === "memuat" && (
        <p role="status" aria-live="polite" className="rounded-xl border border-[#d8e0d0] bg-white px-4 py-3 text-sm text-[#59644f]">
          Memuat soal CAPTCHA…
        </p>
      )}

      {status === "galat" && (
        <div className="space-y-2" role="alert">
          <p className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-800">{galat}</p>
          <button type="button" className={tombol} onClick={gantiSoal} disabled={disabled}>Coba lagi</button>
        </div>
      )}

      {status === "siap" && soal && (
        <>
          <div className="overflow-hidden rounded-xl border border-[#d8e0d0] bg-white p-2">
            <img src={soal.gambar} alt="Soal hitung CAPTCHA" className="mx-auto block h-auto max-h-28 max-w-full" draggable="false" />
          </div>
          <label htmlFor="jawaban-captcha" className="block text-sm font-semibold text-[#3b2f2a]">Jawaban angka</label>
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
            className="min-h-12 w-full rounded-xl border border-[#b9c9ae] bg-white px-4 py-3 text-base text-[#3b2f2a] outline-none transition focus:border-[#1e4800] focus:ring-2 focus:ring-[#1e4800]/15 disabled:opacity-60"
          />
          <p role="status" aria-live="polite" className="text-xs leading-5 text-[#68735f]">
            {pesanStatus} Jawaban tidak disimpan di perangkat.
          </p>
        </>
      )}
    </section>
  );
}
