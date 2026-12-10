import { Children, isValidElement, useState, useRef, useEffect } from "react";
import { Link } from "react-router-dom";
import { AnimatePresence, motion } from "motion/react";
import Ikon from "./ikon.jsx";
import CaptchaSendiri from "./CaptchaSendiri.jsx";
import { KonfirmasiPesananBaru, Perhatian, PesanGalat } from "./ui.jsx";
import { PROVINSI, gabungAlamat, rp } from "./util.js";
import { KOTA_PER_PROVINSI } from "./wilayah.js";
import { daftarKecamatan } from "./daftarKecamatan.js";
import { useKontak } from "../../lib/konten.js";

const input =
  "w-full rounded-md border-2 border-primary bg-white px-2 text-sm text-accentThrd outline-none placeholder:text-slate-500 focus:ring-4 focus:ring-[#1e4800]/15 read-only:bg-[#fbfbf9] disabled:bg-[#fbfbf9] disabled:opacity-70 disabled:cursor-not-allowed disabled:grayscale p-2";

function adaInputWajib(children) {
  return Children.toArray(children).some((anak) => {
    if (!isValidElement(anak)) return false;
    return Boolean(anak.props.required) || adaInputWajib(anak.props.children);
  });
}

function Medan({ label, petunjuk, className = "", children, required = adaInputWajib(children) }) {
  return (
    <label className={`flex min-w-0 flex-col gap-2 ${className}`}>
      <span className="flex items-center gap-2 text-base font-semibold text-accentThrd">
        {label}
        {required && <><span aria-hidden="true" className="text-red-600">*</span><span className="sr-only">, wajib diisi</span></>}
        {petunjuk && (
          <span
            title={petunjuk}
            className="grid size-6 cursor-help place-items-center rounded-full border border-side bg-white text-xs font-bold text-side"
          >
            ?
          </span>
        )}
      </span>
      {children}
    </label>
  );
}

const labelStatus = {
  baru: ["Belum dikonfirmasi", "border-side bg-white text-side"],
  menunggu: [
    "Menunggu admin",
    "border-yellow-500 bg-yellow-50 text-yellow-600",
  ],
  dikonfirmasi: ["✓ ", "border-side bg-side text-white"],
  ditolak: ["Ditolak admin", "border-[#ff0000] bg-red-50 text-[#ff0000]"],
  kedaluwarsa: ["Kedaluwarsa", "border-[#ff0000] bg-[#ffaaaa] text-[#ff0000]"],
  dibatalkan: ["Dibatalkan", "border-[#ff0000] bg-[#ffaaaa] text-[#ff0000]"],
};

// Langkah 2: isi alamat (kirim) atau identitas (ambil). Pesanan baru dibuat di backend saat tombol WA ditekan.
export default function LangkahData({
  metode,
  nilai,
  onUbah,
  adaAlamatTersimpan = false,
  pakaiAlamatTersimpan = false,
  onPilihAlamatTersimpan,
  order,
  subtotal,
  busy,
  galat,
  onKembali,
  onKirim,
  onBaru,
  onCek,
  onBatal,
  captcha,
}) {
  const {
    alamat: ALAMAT_TOKO,
    alamatAmbil: ALAMAT_AMBIL,
    namaToko: NAMA_TOKO,
    patokan: PATOKAN,
    koordinatTeks: KOORDINAT,
    jamAmbil: JAM_AMBIL,
    linkMaps: LINK_MAPS,
  } = useKontak();

  const [IsTopVisible, setTopIsVisible] = useState(true);
  const topButtonRef = useRef(null);

  useEffect(() => {
    const observer = new IntersectionObserver(
      ([entry]) => {
        setTopIsVisible(entry.isIntersecting);
      },
      { threshold: 0, rootMargin: "-90px 0px 0px 0px" },
    );

    const topButton = topButtonRef.current;
    if (topButton) {
      observer.observe(topButton);
    }

    return () => {
      if (topButton) {
        observer.unobserve(topButton);
      }
    };
  }, []);

  const kirim = metode === "kirim";
  const terkunci = Boolean(order);
  const status = order?.status_konfirmasi ?? "baru";
  const ok = status === "dikonfirmasi";
  const ditutup =
    status === "ditolak" || status === "kedaluwarsa" || status === "dibatalkan"; // pesanan sudah tidak berlaku: tidak ada yang perlu ditanyakan
  const [tanyaBaru, setTanyaBaru] = useState(false);
  const [membatalkan, setMembatalkan] = useState(false);
  const batalkan = async () => {
    if (
      !window.confirm(
        `Batalkan pesanan #${order?.id}? Stok yang ditahan dikembalikan dan pesanan tidak bisa dipulihkan.`,
      )
    )
      return;
    setMembatalkan(true);
    try {
      await onBatal?.();
    } finally {
      setMembatalkan(false);
    }
  };
  // "Kembali ke produk" tidak pernah mati. Pesanan yang masih tercatat tidak bisa diedit lagi, jadi kembali berarti memulai
  // pesanan baru: langsung bila pesanan lama sudah ditutup, selain itu minta persetujuan dulu.
  const kembali = () => {
    if (!terkunci) onKembali();
    else if (ditutup) onBaru();
    else setTanyaBaru(true);
  };
  const labelKirim = !terkunci
    ? kirim
      ? "Konfirmasi Alamat Via WA"
      : "Konfirmasi Via WA"
    : ok
      ? "Pesanan dikonfirmasi"
      : ditutup
        ? "Pesanan ditutup"
        : "Pesanan sudah dikirim";
  const ongkir = order?.ongkir ?? 0;
  // Status yang belum dikenal tidak boleh membuat halaman pelanggan crash.
  const [teksStatus, kelasStatus] = labelStatus[status] ?? [
    status,
    labelStatus.baru[1],
  ];
  const tertahanCaptcha =
    Boolean(captcha?.aktif) && (!captcha.id || !captcha.jawaban);
  const pil =
    status === "dikonfirmasi"
      ? `${teksStatus}${kirim ? "Alamat sudah dikonfirmasi" : "Data sudah dikonfirmasi"}`
      : teksStatus;
  const opsiProvinsi =
    !nilai.provinsi || PROVINSI.includes(nilai.provinsi)
      ? PROVINSI
      : [nilai.provinsi, ...PROVINSI];
  const alamatRingkas = kirim
    ? gabungAlamat({
        nama_jalan: nilai.nama_jalan,
        kecamatan: nilai.kecamatan,
        kota: nilai.kota,
        provinsi: nilai.provinsi,
        kode_pos: nilai.kode_pos,
      })
    : ALAMAT_AMBIL;
  // Kota/kabupaten mengikuti provinsi. Isi yang tidak ada di daftar (catatan lama) tetap ditampilkan agar tidak hilang diam-diam.
  const daftarKota = KOTA_PER_PROVINSI[nilai.provinsi] ?? [];
  const opsiKota =
    !nilai.kota || daftarKota.includes(nilai.kota)
      ? daftarKota
      : [nilai.kota, ...daftarKota];
  const ubah = (k) => (e) => onUbah(k, e.target.value);
  const ubahProvinsi = (e) => {
    onUbah("provinsi", e.target.value);
    onUbah("kota", ""); // kota milik provinsi sebelumnya tidak berlaku lagi
    onUbah("kecamatan", "");
  };
  const ubahKota = (e) => {
    onUbah("kota", e.target.value);
    onUbah("kecamatan", ""); // kecamatan milik kabupaten/kota sebelumnya tidak berlaku lagi
  };

  let daftarKecamatanSaatIni = [];
  let statusKecamatanTampil = "awal";
  if (kirim && nilai.provinsi && nilai.kota) {
    try {
      daftarKecamatanSaatIni = daftarKecamatan(nilai.provinsi, nilai.kota);
      statusKecamatanTampil = daftarKecamatanSaatIni.length ? "siap" : "kosong";
    } catch {
      statusKecamatanTampil = "galat";
    }
  }

  return (
    <div className="space-y-4">
      <motion.button
        ref={topButtonRef}
        type="button"
        onClick={kembali}
        title={
          terkunci && !ditutup ? "Mulai pesanan baru dari awal" : undefined
        }
        className="h-fit w-fit cursor-pointer"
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
          <span className="flex items-center gap-3">
            <Ikon nama="arrow-left" className="size-5" />
            Kembali ke produk
          </span>
        </motion.div>
      </motion.button>

      <div className="grid min-w-0 items-start gap-6 lg:grid-cols-[minmax(0,1.15fr)_minmax(20rem,0.85fr)] lg:gap-8 xl:grid-cols-[minmax(0,1.1fr)_minmax(24rem,0.9fr)] xl:gap-10">
        <div className="relative h-fit w-full min-w-0">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              onKirim();
            }}
            className={`relative z-1 flex w-full min-w-0 flex-col gap-4 rounded-sm border-2 bg-tertiary p-3 shadow-[0_10px_15px_rgba(0,0,0,0.04)] select-none sm:p-4 ${terkunci ? "border-slate-700" : "border-accentThrd"}`}
          >
            <div className="space-y-2">
              <h2 className="w-fit max-w-full rounded-lg bg-primary p-2 px-3 text-xl leading-snug font-semibold text-white sm:px-4 sm:text-2xl lg:text-3xl">
                {" "}
                {kirim
                  ? "Konfirmasi Alamat Pengiriman"
                  : "Konfirmasi Pengambilan"}
              </h2>
              <p className="text-sm leading-relaxed font-semibold text-accentThrd sm:text-[15px]">
                {kirim
                  ? "Data ini akan digunakan untuk proses pengiriman. Pastikan semuanya benar sebelum melanjutkan."
                  : "Silakan isi identitas pengambil. Pesanan akan diambil di alamat kami."}
              </p>
            </div>

            {!terkunci && kirim && adaAlamatTersimpan && (
              <div
                role="group"
                aria-labelledby="pilih-alamat-pengiriman"
                className="min-w-0 space-y-3 rounded-xl border border-primary/25 bg-white p-3 sm:p-4"
              >
                <h3
                  id="pilih-alamat-pengiriman"
                  className="text-sm leading-5 font-bold text-primary"
                >
                  Pilih alamat pengiriman
                </h3>
                <div className="grid min-w-0 gap-2 sm:grid-cols-2">
                  <label className={`flex min-h-20 min-w-0 cursor-pointer items-start gap-3 rounded-lg border p-3 text-sm text-accentThrd transition-colors focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-primary ${pakaiAlamatTersimpan ? "border-primary bg-[#f3f9e8] ring-1 ring-primary/25" : "border-slate-200 bg-white hover:border-primary/50 hover:bg-[#fbfdf7]"}`}>
                    <input
                      type="radio"
                      name="alamat-pengiriman"
                      checked={pakaiAlamatTersimpan}
                      onChange={() => onPilihAlamatTersimpan(true)}
                      className="mt-1 size-4 shrink-0 accent-[#1e4800]"
                    />
                    <span className="min-w-0">
                      <span className="block leading-snug font-semibold">
                        Gunakan alamat utama akun
                      </span>
                      <span className="mt-1 block text-xs leading-relaxed text-[#68735f]">
                        Pakai alamat yang tersimpan di profil pembeli.
                      </span>
                    </span>
                  </label>
                  <label className={`flex min-h-20 min-w-0 cursor-pointer items-start gap-3 rounded-lg border p-3 text-sm text-accentThrd transition-colors focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-primary ${!pakaiAlamatTersimpan ? "border-primary bg-[#f3f9e8] ring-1 ring-primary/25" : "border-slate-200 bg-white hover:border-primary/50 hover:bg-[#fbfdf7]"}`}>
                    <input
                      type="radio"
                      name="alamat-pengiriman"
                      checked={!pakaiAlamatTersimpan}
                      onChange={() => onPilihAlamatTersimpan(false)}
                      className="mt-1 size-4 shrink-0 accent-[#1e4800]"
                    />
                    <span className="min-w-0">
                      <span className="block leading-snug font-semibold">
                        Kirim ke alamat lain
                      </span>
                      <span className="mt-1 block text-xs leading-relaxed text-[#68735f]">
                        Alamat ini hanya dipakai untuk pesanan sekarang.
                      </span>
                    </span>
                  </label>
                </div>
              </div>
            )}

            <div className="grid min-w-0 gap-x-5 gap-y-4 md:grid-cols-2">
              <Medan label="Nama Lengkap">
                <input
                  required
                  disabled={terkunci}
                  maxLength={60}
                  autoComplete="name"
                  placeholder="Nama penerima"
                  className={input}
                  value={nilai.nama}
                  onChange={ubah("nama")}
                  readOnly={terkunci}
                />
              </Medan>
              {kirim && (
                <Medan label="Nomor WhatsApp">
                  <input
                    required
                    disabled={terkunci}
                    inputMode="tel"
                    maxLength={25}
                    autoComplete="tel"
                    placeholder="08xxxxxxxxxx"
                    className={input}
                    value={nilai.telp}
                    onChange={ubah("telp")}
                    readOnly={terkunci}
                  />
                </Medan>
              )}
              {kirim && (
                <>
                  <Medan label="Provinsi">
                    <span className="relative block">
                      <select
                        required
                        className={`${input} appearance-none pr-12`}
                        value={nilai.provinsi}
                        onChange={ubahProvinsi}
                        disabled={terkunci || pakaiAlamatTersimpan}
                      >
                        <option value="" disabled>
                          Pilih provinsi
                        </option>
                        {opsiProvinsi.map((p) => (
                          <option key={p} value={p}>
                            {p}
                          </option>
                        ))}
                      </select>
                      <Ikon
                        nama="chevron-down"
                        className="pointer-events-none absolute top-1/2 right-4.5 size-4.5 -translate-y-1/2 text-[#1e4800]"
                      />
                    </span>
                  </Medan>
                  <Medan label="Kota / Kabupaten">
                    <span className="relative block">
                      <select
                        required
                        className={`${input} appearance-none pr-12 ${nilai.provinsi ? "" : "text-[#8a8a8a]"}`}
                        value={nilai.kota}
                        onChange={ubahKota}
                        disabled={terkunci || pakaiAlamatTersimpan || !nilai.provinsi}
                      >
                        <option value="" disabled>
                          {nilai.provinsi
                            ? "Pilih kota / kabupaten"
                            : "Pilih provinsi dulu"}
                        </option>
                        {opsiKota.map((k) => (
                          <option key={k} value={k}>
                            {k}
                          </option>
                        ))}
                      </select>
                      <Ikon
                        nama="chevron-down"
                        className="pointer-events-none absolute top-1/2 right-4.5 size-4.5 -translate-y-1/2 text-[#1e4800]"
                      />
                    </span>
                  </Medan>
                  <Medan label="Kecamatan">
                    <span className="relative block">
                    <select
                      required
                      disabled={terkunci || pakaiAlamatTersimpan || !nilai.kota || statusKecamatanTampil === "galat" || statusKecamatanTampil === "kosong"}
                      className={`${input} appearance-none pr-12 ${nilai.kota ? "" : "text-[#8a8a8a]"}`}
                      value={nilai.kecamatan}
                      onChange={ubah("kecamatan")}
                    >
                      <option value="" disabled>
                        {!nilai.kota ? "Pilih kabupaten/kota dulu" : statusKecamatanTampil === "galat" ? "Daftar kecamatan lokal belum tersedia" : statusKecamatanTampil === "kosong" ? "Tidak ada kecamatan tersedia" : "Pilih kecamatan"}
                      </option>
                      {nilai.kecamatan && !daftarKecamatanSaatIni.includes(nilai.kecamatan) && <option value={nilai.kecamatan}>{nilai.kecamatan}</option>}
                      {daftarKecamatanSaatIni.map((kecamatan) => <option key={kecamatan} value={kecamatan}>{kecamatan}</option>)}
                    </select>
                    <Ikon nama="chevron-down" className="pointer-events-none absolute top-1/2 right-4.5 size-4.5 -translate-y-1/2 text-[#1e4800]" />
                    </span>
                  </Medan>
                  <Medan label="Kode Pos">
                    <input
                      required
                      inputMode="numeric"
                      pattern="\d{5}"
                      disabled={terkunci || pakaiAlamatTersimpan}
                      maxLength={5}
                      title="Kode pos terdiri dari 5 digit angka"
                      placeholder="Kode pos"
                      className={input}
                      value={nilai.kode_pos}
                      onChange={ubah("kode_pos")}
                      readOnly={terkunci}
                    />
                  </Medan>
                  <Medan label="Nama Jalan" className="md:col-span-2">
                    <input
                      required
                      disabled={terkunci || pakaiAlamatTersimpan}
                      maxLength={250}
                      placeholder="Nama Jalan"
                      className={input}
                      value={nilai.nama_jalan}
                      onChange={ubah("nama_jalan")}
                      readOnly={terkunci}
                    />
                  </Medan>
                </>
              )}
            </div>

            {!kirim && (
              <>
                <div
                  className={`space-y-3 rounded-md border-2 border-primary bg-white p-4`}
                >
                  <p className="flex items-center gap-3 text-base font-semibold text-accentThrd">
                    <span className="grid size-7 place-items-center rounded-full bg-side text-white">
                      <Ikon nama="map-pin" className="size-4" />
                    </span>
                    Alamat Pengambilan Pesanan
                  </p>
                  <div className="space-y-1">
                    {NAMA_TOKO && (
                      <p className="text-xl font-bold text-[#1e4800]">
                        {NAMA_TOKO}
                      </p>
                    )}
                    <p className="text-sm font-semibold text-quaternary">
                      {ALAMAT_TOKO}
                    </p>
                    {PATOKAN && (
                      <p className="text-sm text-quaternary">
                        <span className="font-semibold">Patokan:</span>{" "}
                        {PATOKAN}
                      </p>
                    )}
                  </div>
                  <p className="text-xs text-accentThrd">
                    Titik koordinat:{" "}
                    <span className="font-medium text-quaternary">
                      {KOORDINAT}
                    </span>
                  </p>
                  <p className="text-xs text-accentThrd">
                    Jam operasional: {JAM_AMBIL}
                  </p>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <p className="text-xs font-medium text-primary">
                      Buka Google Maps untuk navigasi
                    </p>
                    <motion.a
                      href={LINK_MAPS}
                      target="_blank"
                      rel="noopener noreferrer"
                      aria-label="Buka Google Maps ke titik lokasi pengambilan"
                      className="h-fit w-fit"
                      initial="rest"
                      whileHover="hover"
                      whileTap="tap"
                      animate="rest"
                    >
                      <motion.div
                        className="relative overflow-hidden rounded-full border bg-side px-4 py-2 text-sm font-bold"
                        variants={{
                          rest: {
                            color: "#ffffff",
                            borderColor: "var(--color-side)",
                          },
                          hover: {
                            color: "var(--color-side)",
                          },
                          tap: {
                            opacity: 0.8,
                          },
                        }}
                      >
                        <span className="relative z-1 flex items-center gap-2">
                          <Ikon nama="map-pin" className="size-4.5" />
                          Buka Google Maps
                        </span>

                        <motion.div
                          className="absolute top-0 left-1/2 h-9 w-9 -translate-x-1/2 rounded-full bg-white"
                          variants={{
                            rest: {
                              scale: 0,
                            },
                            hover: {
                              scale: 5.6,
                            },
                          }}
                          transition={{
                            duration: 0.1,
                          }}
                        />
                      </motion.div>
                    </motion.a>
                  </div>
                </div>
                <div className="grid gap-6 md:grid-cols-2">
                  <Medan label="Nomor WhatsApp">
                    <input
                      required
                      inputMode="tel"
                      disabled={terkunci}
                      maxLength={25}
                      autoComplete="tel"
                      placeholder="08xxxxxxxxxx"
                      className={input}
                      value={nilai.telp}
                      onChange={ubah("telp")}
                      readOnly={terkunci}
                    />
                  </Medan>
                </div>
              </>
            )}

            <Medan
              label={kirim ? "Detail" : "Catatan Pengambilan"}
              petunjuk={
                kirim
                  ? "Patokan lokasi, warna rumah, arah hadap pintu, dan sejenisnya (opsional)."
                  : "Misalnya perkiraan jam datang (opsional)."
              }
            >
              <textarea
                rows={4}
                disabled={terkunci || (kirim && pakaiAlamatTersimpan)}
                maxLength={250}
                placeholder={
                  kirim
                    ? "Contoh: Dari jalan utama Jl. Letjen Suprapto.........."
                    : "Contoh: Akan datang jam 10 pagi hari Sabtu.........."
                }
                className={`${input} min-h-31.75 resize-y py-4`}
                value={nilai.detail}
                onChange={ubah("detail")}
                readOnly={terkunci}
              />
            </Medan>

            {kirim ? (
              <Perhatian>
                Dengan melanjutkan, pelanggan menyatakan bahwa alamat di atas
                sudah diperiksa dan benar
              </Perhatian>
            ) : (
              <Perhatian>
                Dengan melanjutkan, pelanggan menyatakan bersedia mengambil
                pesanan di alamat kami: {ALAMAT_AMBIL}.
              </Perhatian>
            )}
            <p className="text-center text-xs leading-5 text-quaternary">
              Data nama, nomor telepon, dan alamat digunakan untuk memproses
              pesanan. Baca{" "}
              <Link
                to="/kebijakan-privasi"
                target="_blank"
                rel="noopener noreferrer"
                className="font-semibold underline underline-offset-2"
              >
                Kebijakan Privasi
              </Link>{" "}
              sebelum melanjutkan.
            </p>
            {captcha?.aktif && !terkunci && (
              <CaptchaSendiri
                onChange={captcha.onChange}
                resetKey={captcha.resetKey}
                disabled={busy}
              />
            )}
            {!terkunci && <PesanGalat>{galat}</PesanGalat>}

            <div className="flex flex-col items-center justify-center gap-3">
              {tanyaBaru && terkunci && !ditutup && (
                <KonfirmasiPesananBaru
                  order={order}
                  onYa={onBaru}
                  onTidak={() => setTanyaBaru(false)}
                />
              )}

              <motion.button
                type="submit"
                disabled={terkunci || busy || tertahanCaptcha}
                className="h-fit w-full cursor-pointer disabled:cursor-not-allowed disabled:grayscale"
                initial="rest"
                whileTap="tap"
                animate="rest"
              >
                <motion.div
                  className="rounded-full border p-2.5 px-4"
                  variants={{
                    rest: {
                      color: "#25D366",
                      backgroundColor: "#ffffff",
                      borderColor: "#25D366",
                    },
                    tap: {
                      color: "#ffffff",
                      backgroundColor: "#25D366",
                    },
                  }}
                  transition={{
                    duration: 0,
                  }}
                >
                  <span className="flex items-center justify-center gap-2">
                    <svg
                      role="img"
                      viewBox="0 0 24 24"
                      xmlns="http://www.w3.org/2000/svg"
                      className="size-6"
                    >
                      <title>WhatsApp</title>
                      <path
                        fill="currentColor"
                        d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413Z"
                      />
                    </svg>

                    <span className="text-xl">
                      {busy ? "Mengirim…" : labelKirim}
                    </span>
                  </span>
                </motion.div>
              </motion.button>
            </div>
          </form>

          <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
        </div>

        <aside className="relative h-fit w-full min-w-0 select-none lg:sticky lg:top-28">
          <div className="relative z-1 space-y-5 rounded-sm border-2 border-accentThrd bg-tertiary p-4">
            <div className="space-y-3">
              <span className="inline-flex rounded-full border border-side bg-white px-4 py-2 text-sm font-bold text-side">
                {kirim ? "Pengiriman" : "Pengambilan"}
              </span>
              <h2 className="w-fit max-w-full rounded-lg bg-primary p-2 px-3 text-2xl leading-tight font-semibold text-white sm:px-4 sm:text-3xl xl:text-4xl">
                {kirim ? "Ringkasan Alamat" : "Ringkasan Pengambilan"}
              </h2>
            </div>

            <div className="space-y-3.5 rounded-md border-2 border-primary bg-white p-4">
              <div className="flex flex-wrap items-start justify-between gap-2 sm:items-center sm:gap-3">
                <p className="min-w-0 text-base font-bold text-accentThrd sm:text-lg">
                  {kirim ? "Alamat pengiriman" : "Alamat pengambilan"}
                </p>
                <span
                  className={`max-w-full rounded-full border-2 px-3 py-1.5 text-center text-xs font-bold leading-snug ${kelasStatus}`}
                >
                  {pil}
                </span>
              </div>

              <div className="w-full overflow-hidden rounded-sm outline-2 outline-accentThrd">
                <table className="w-full table-fixed overflow-hidden rounded-md bg-[#ffe6c1] font-medium text-accentThrd">
                  <tbody className="text-xs">
                    <tr className="w-full outline-1 outline-accentThrd">
                      <td className="w-24 border-r-2 p-1.5 sm:w-32">
                        <p>Nama: </p>
                      </td>
                      <td className="break-words p-1.5">
                        {nilai.nama || (
                          <span className="text-slate-500">Nama penerima</span>
                        )}
                      </td>
                    </tr>
                    <tr className="w-full outline-1 outline-accentThrd">
                      <td className="w-24 border-r-2 p-1.5 sm:w-32">
                        <p>Nomor: </p>
                      </td>
                      <td className="break-words p-1.5">
                        {nilai.telp || (
                          <span className="text-slate-500">08xxxxxxxxxx</span>
                        )}
                      </td>
                    </tr>
                    <tr className="w-full outline-1 outline-accentThrd">
                      <td className="w-24 border-r-2 p-1.5 sm:w-32">
                        <p>{kirim ? "Alamat" : "Alamat pengambilan"}: </p>
                      </td>
                      <td className="break-words p-1.5">
                        {alamatRingkas.trim() ? (
                          alamatRingkas
                        ) : (
                          <span className="text-slate-500">belum diisi</span>
                        )}
                      </td>
                    </tr>
                    {nilai.detail && (
                      <tr className="w-full outline-1 outline-accentThrd">
                        <td className="w-24 border-r-2 p-1.5 sm:w-32">
                          <p>{kirim ? "Detail" : "Catatan"}:</p>
                        </td>
                        <td className="break-words p-1.5">{nilai.detail}</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 rounded-md border-2 border-primary bg-white p-3 text-base sm:p-4 sm:text-lg">
                <p className="font-bold text-accentThrd">Subtotal</p>
                <p className="ml-auto min-w-0 max-w-full break-words text-right font-bold text-primary">
                  {rp(order ? order.total : subtotal)}
                </p>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 rounded-md border-2 border-primary bg-white p-3 text-base sm:p-4 sm:text-lg">
                <p className="font-bold text-accentThrd">Pengiriman</p>
                <p className="ml-auto min-w-0 max-w-full break-words text-right font-bold text-primary">
                  {!kirim ? "Gratis" : ok ? rp(ongkir) : "Belum di Konfirmasi"}
                </p>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 rounded-md border-2 border-primary bg-white p-3 text-base sm:p-4 sm:text-lg">
                <p className="font-bold text-accentThrd">Total</p>
                <p className="ml-auto min-w-0 max-w-full break-words text-right font-bold text-primary">
                  {ok
                    ? rp((order?.total ?? 0) + ongkir)
                    : "Belum di konfirmasi"}
                </p>
              </div>
            </div>

            {status === "baru" && (
              <div className="flex items-center gap-2 rounded-md border border-[#ff0000] bg-red-50 px-3.5 py-2.5 text-sm font-medium text-[#ff0000]">
                <Ikon nama="info" className="size-4 shrink-0" />
                {kirim
                  ? "Alamat belum dikonfirmasi"
                  : "Data belum dikonfirmasi"}
              </div>
            )}
            {status === "menunggu" && (
              <div
                className="space-y-3 rounded-md border-2 border-yellow-500 bg-yellow-50 px-4 py-3 text-[13px] font-medium text-yellow-600"
                role="status"
              >
                <p>
                  Pesananmu sudah dicatat. Admin sedang memeriksa{" "}
                  {kirim ? "alamat dan menghitung ongkir" : "pesananmu"}.
                  Halaman ini diperbarui otomatis.
                </p>
                <div className="flex flex-wrap items-center justify-center gap-x-2 gap-y-2">
                  {order?.wa_link && (
                    <motion.a
                      href={order.wa_link}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="h-fit w-fit"
                      initial="rest"
                      whileTap="tap"
                      animate="rest"
                    >
                      <motion.div
                        className="rounded-full border border-[#25D366] p-2 px-4"
                        variants={{
                          rest: {
                            backgroundColor: "#25D366",
                            color: "#ffffff",
                          },
                          tap: {
                            backgroundColor: "#ffffff",
                            color: "#25D366",
                          },
                        }}
                        transition={{
                          duration: 0,
                        }}
                      >
                        <span className="font-bold">Buka WhatsApp lagi</span>
                      </motion.div>
                    </motion.a>
                  )}
                  <motion.button
                    type="button"
                    onClick={onCek}
                    className="h-fit w-fit cursor-pointer"
                    initial="rest"
                    whileTap="tap"
                    animate="rest"
                  >
                    <motion.div
                      className="rounded-full border border-side p-2 px-4"
                      variants={{
                        rest: {
                          backgroundColor: "var(--color-side)",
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
                      <span className="font-bold">Cek status sekarang</span>
                    </motion.div>
                  </motion.button>
                  <motion.button
                    type="button"
                    onClick={kembali}
                    className="h-fit w-fit cursor-pointer"
                    initial="rest"
                    whileTap="tap"
                    animate="rest"
                  >
                    <motion.div
                      className="rounded-full border border-side p-2 px-4"
                      variants={{
                        rest: {
                          backgroundColor: "var(--color-side)",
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
                      <span className="font-bold">Buat pesanan baru</span>
                    </motion.div>
                  </motion.button>

                  <motion.button
                    type="button"
                    onClick={batalkan}
                    disabled={membatalkan}
                    className="mx-auto h-fit w-full cursor-pointer"
                    initial="rest"
                    whileTap="tap"
                    animate="rest"
                  >
                    <motion.div
                      className="rounded-full border border-[#ff0000] p-2 px-4"
                      variants={{
                        rest: {
                          backgroundColor: "#ff0000",
                          color: "#ffffff",
                        },
                        tap: {
                          backgroundColor: "#ffffff",
                          color: "#ff0000",
                        },
                      }}
                      transition={{
                        duration: 0,
                      }}
                    >
                      <span className="font-bold">
                        {membatalkan ? "Membatalkan…" : "Batalkan pesanan ini"}
                      </span>
                    </motion.div>
                  </motion.button>
                </div>
                {!order?.wa_link && (
                  <p>
                    Nomor WhatsApp admin belum diatur di server. Catat nomor
                    pesananmu (#{order?.id}) dan hubungi admin langsung.
                  </p>
                )}
              </div>
            )}
            {status === "ditolak" && (
              <div className="space-y-3" role="alert">
                <p className="rounded-md border-2 border-[#ff0000] bg-red-50 p-3 text-center text-sm font-medium text-[#ff0000]">
                  Pesanan ditolak admin dan stok sudah dikembalikan. Hubungi
                  admin atau buat pesanan baru.
                </p>
                <motion.button
                  type="button"
                  onClick={onBaru}
                  className="h-fit w-full cursor-pointer"
                  initial="rest"
                  whileTap="tap"
                  animate="rest"
                >
                  <motion.div
                    className="rounded-full border border-side p-2 px-4"
                    variants={{
                      rest: {
                        backgroundColor: "#ffffff",
                        color: "var(--color-side)",
                      },
                      tap: {
                        backgroundColor: "var(--color-side)",
                        color: "#ffffff",
                      },
                    }}
                    transition={{
                      duration: 0,
                    }}
                  >
                    <span className="font-bold">Buat pesanan baru</span>
                  </motion.div>
                </motion.button>
              </div>
            )}
            {status === "kedaluwarsa" && (
              <div className="space-y-3" role="alert">
                <p className="rounded-md border-2 border-[#ff0000] bg-red-50 p-3 text-center text-sm font-medium text-[#ff0000]">
                  Pesanan kedaluwarsa karena melewati batas waktu (alamat belum
                  dikonfirmasi atau pembayaran belum diterima), dan stok sudah
                  dikembalikan. Bila kamu sudah membayar, hubungi admin lewat
                  WhatsApp dengan menyebut nomor pesananmu (#{order?.id}). Atau
                  buat pesanan baru.
                </p>
                <motion.button
                  type="button"
                  onClick={onBaru}
                  className="h-fit w-full cursor-pointer"
                  initial="rest"
                  whileTap="tap"
                  animate="rest"
                >
                  <motion.div
                    className="rounded-full border border-side p-2 px-4"
                    variants={{
                      rest: {
                        backgroundColor: "#ffffff",
                        color: "var(--color-side)",
                      },
                      tap: {
                        backgroundColor: "var(--color-side)",
                        color: "#ffffff",
                      },
                    }}
                    transition={{
                      duration: 0,
                    }}
                  >
                    <span className="font-bold">Buat pesanan baru</span>
                  </motion.div>
                </motion.button>
              </div>
            )}
            {status === "dibatalkan" && (
              <div className="space-y-3" role="alert">
                <p className="rounded-md border-2 border-slate-600 bg-white p-3 text-center text-sm font-medium text-slate-800">
                  Pesanan dibatalkan dan stok sudah dikembalikan. Silakan buat
                  pesanan baru bila masih ingin berbelanja.
                </p>
                <motion.button
                  type="button"
                  onClick={onBaru}
                  className="h-fit w-full cursor-pointer"
                  initial="rest"
                  whileTap="tap"
                  animate="rest"
                >
                  <motion.div
                    className="rounded-full border border-side p-2 px-4"
                    variants={{
                      rest: {
                        backgroundColor: "#ffffff",
                        color: "var(--color-side)",
                      },
                      tap: {
                        backgroundColor: "var(--color-side)",
                        color: "#ffffff",
                      },
                    }}
                    transition={{
                      duration: 0,
                    }}
                  >
                    <span className="font-bold">Buat pesanan baru</span>
                  </motion.div>
                </motion.button>
              </div>
            )}
            {ok && (
              // Biasanya tidak terlihat: begitu admin mengonfirmasi, halaman langsung berpindah ke konfirmasi akhir.
              <p
                role="status"
                className="rounded-md border-2 border-side bg-white p-3 text-center text-sm font-medium text-side"
              >
                Pesanan sudah dikonfirmasi admin. Membuka konfirmasi akhir…
              </p>
            )}
            {terkunci && <PesanGalat>{galat}</PesanGalat>}
          </div>

          <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
        </aside>
      </div>

      <AnimatePresence>
        {!IsTopVisible && (
          <motion.div
            className="fixed right-10 bottom-30 z-200 hidden xl:block"
            initial={{
              scale: 0,
            }}
            animate={{
              scale: 1,
            }}
            exit={{
              scale: 0,
            }}
          >
            <motion.button
              type="button"
              onClick={kembali}
              title={
                terkunci && !ditutup
                  ? "Mulai pesanan baru dari awal"
                  : undefined
              }
              className="h-fit w-fit cursor-pointer rounded-full shadow-lg"
              initial="rest"
              whileHover="hover"
              whileTap="tap"
              animate="rest"
            >
              <motion.div
                className="relative flex h-16 items-center rounded-full border-2 p-2"
                variants={{
                  rest: {
                    color: "var(--color-accentThrd)",
                    backgroundColor: "var(--color-tertiary)",
                    borderColor: "var(--color-accentThrd)",
                    width: "64px",
                  },
                  hover: {
                    color: "var(--color-accentThrd)",
                    backgroundColor: "var(--color-tertiary)",
                    borderColor: "var(--color-accentThrd)",
                    width: "280px",
                  },
                  tap: {
                    color: "var(--color-side)",
                    backgroundColor: "#ffffff",
                  },
                }}
                transition={{
                  duration: 0.2,
                  ease: "easeInOut",
                }}
              >
                <div className="flex items-center gap-4 overflow-hidden px-2 whitespace-nowrap">
                  <Ikon nama="arrow-left" className=" size-8 shrink-0" />
                  <motion.span
                    className="text-xl font-semibold"
                    variants={{
                      rest: { opacity: 0, x: -10 },
                      hover: { opacity: 1, x: 0 },
                    }}
                    transition={{ duration: 0.2, delay: 0.1 }}
                  >
                    Kembali ke produk
                  </motion.span>
                </div>

                <div className="absolute h-full w-full bg-primary left-0 rounded-full -z-1 translate-y-2 -translate-x-2" />
              </motion.div>
            </motion.button>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
