import { useCallback, useEffect, useMemo, useState } from "react";
import { motion } from "motion/react";
import { Link, useNavigate } from "react-router-dom";
import Navbar from "./components/navbar.jsx";
import Footer from "./components/footer.jsx";
import { api } from "../lib/api.js";
import { GerbangPelanggan } from "../lib/pelanggan.jsx";
import { usePelanggan } from "../lib/usePelanggan.js";
import { daftarKecamatan } from "./pemesanan/daftarKecamatan.js";
import { PROVINSI, labelTahapPesanan, rp } from "./pemesanan/util.js";
import { KOTA_PER_PROVINSI } from "./pemesanan/wilayah.js";

const STATUS = {
  menunggu_alamat: {
    kelas: "border-yellow-500 bg-yellow-50 text-yellow-600",
    keterangan: "Alamat dan pesanan sedang menunggu pemeriksaan admin.",
  },
  menunggu_pembayaran: {
    kelas: "border-yellow-500 bg-yellow-50 text-yellow-600",
    keterangan:
      "Alamat disetujui. Buka detail untuk melihat langkah pembayaran.",
  },
  dikonfirmasi: {
    kelas: "border-side bg-white text-side",
    keterangan: "Alamat dan pembayaran sudah diverifikasi admin.",
  },
  ditolak: {
    kelas: "border-red-600 bg-red-50 text-red-600",
    keterangan: "Pesanan ditolak. Hubungi admin jika Anda memerlukan bantuan.",
  },
  dibatalkan: {
    kelas: "border-red-600 bg-red-50 text-red-600",
    keterangan: "Pesanan ini sudah dibatalkan.",
  },
  kedaluwarsa: {
    kelas: "border-slate-600 bg-slate-50 text-slate-600",
    keterangan: "Batas waktu pesanan sudah lewat.",
  },
};

const FILTER = [
  { id: "semua", label: "Semua" },
  { id: "perlu_tindakan", label: "Perlu tindakan" },
  { id: "dikonfirmasi", label: "Terkonfirmasi" },
  { id: "riwayat", label: "Riwayat" },
];

const KOLOM_ALAMAT = [
  "provinsi",
  "kota",
  "kecamatan",
  "kode_pos",
  "nama_jalan",
  "detail_lainnya",
];
const ALAMAT_KOSONG = Object.freeze({
  provinsi: "",
  kota: "",
  kecamatan: "",
  kode_pos: "",
  nama_jalan: "",
  detail_lainnya: "",
});
const INPUT_PROFIL =
  "w-full rounded-md rounded-tl-none border-2 border-primary bg-white px-4 p-2 text-sm text-primary placeholder:text-slate-400 outline-none focus:border-side focus:ring-2 focus:ring-side/20";

function formDariProfil(pelanggan) {
  return {
    no_telepon: pelanggan?.no_telepon || "",
    password_lama: "",
    ...Object.fromEntries(
      KOLOM_ALAMAT.map((kolom) => [kolom, pelanggan?.[kolom] || ""]),
    ),
  };
}

const formatTanggal = (nilai) => {
  const tanggalOrder = new Date(nilai);
  if (Number.isNaN(tanggalOrder.getTime())) return "Tanggal tidak tersedia";
  return (
    new Intl.DateTimeFormat("id-ID", {
      dateStyle: "long",
      timeStyle: "short",
      timeZone: "Asia/Jakarta",
    }).format(tanggalOrder) + " WIB"
  );
};

function kelompokPesanan(tahap) {
  if (tahap === "menunggu_alamat" || tahap === "menunggu_pembayaran")
    return "perlu_tindakan";
  if (tahap === "dikonfirmasi") return "dikonfirmasi";
  return "riwayat";
}

function inisial(nama = "") {
  return (
    nama
      .trim()
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((kata) => kata[0]?.toUpperCase())
      .join("") || "P"
  );
}

function ringkasAlamat(item) {
  if (item.metode !== "kirim") return "Pengambilan di toko";
  return (
    [item.nama_jalan, item.kecamatan, item.kota, item.provinsi]
      .filter(Boolean)
      .join(", ") || "Alamat pengiriman tersimpan"
  );
}

function ProgresPesanan({ tahap }) {
  const langkah = [
    "Pesanan diterima",
    "Alamat diperiksa",
    "Pembayaran diverifikasi",
  ];
  const indeks =
    tahap === "menunggu_alamat"
      ? 0
      : tahap === "menunggu_pembayaran"
        ? 1
        : tahap === "dikonfirmasi"
          ? 2
          : -1;
  if (indeks < 0) return null;

  return (
    <ol className="grid grid-cols-3 gap-2" aria-label="Progres pesanan">
      {langkah.map((label, i) => {
        const selesai = i <= indeks;
        return (
          <li key={label} className="min-w-0 space-y-1">
            <div
              className={`h-1.5 rounded-full ${selesai ? "bg-side" : "bg-slate-400"}`}
            />
            <p
              className={`text-[11px] leading-4 sm:text-xs ${selesai ? "font-bold text-side" : "text-slate-500"}`}
            >
              {label}
            </p>
          </li>
        );
      })}
    </ol>
  );
}

function KartuRingkasan({ label, angka, keterangan, aksen }) {
  return (
    <article className="relative h-fit">
      <div className="relative z-1 min-h-36 rounded-sm border-2 border-side bg-white p-4">
        <p className="text-sm font-semibold text-primary">{label}</p>
        <p
          className={`mt-2 text-3xl font-extrabold tabular-nums ${aksen || "text-primary"}`}
        >
          {angka}
        </p>
        <p className="mt-1 text-xs text-quaternary">{keterangan}</p>
      </div>

      <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
    </article>
  );
}

function KartuPesanan({ item }) {
  const status = STATUS[item.tahap] || {
    kelas: "border-slate-200 bg-slate-50 text-slate-800",
    keterangan: "Buka detail untuk melihat informasi pesanan.",
  };
  const jenisBarang = Array.isArray(item.items) ? item.items.length : 0;
  const jumlahBarang = Array.isArray(item.items)
    ? item.items.reduce(
        (jumlah, baris) => jumlah + Number(baris.jumlah || 0),
        0,
      )
    : 0;

  return (
    <article className="snap-start snap-always scroll-mt-4 overflow-hidden rounded-sm border-2 border-accentThrd bg-tertiary">
      <div className="flex flex-wrap items-start justify-between gap-4 bg-accentThrd p-4">
        <div>
          <p className="text-sm font-bold tracking-[0.14em] text-white uppercase">
            Nomor pesanan
          </p>
          <h3 className="mt-1 w-fit rounded-lg bg-side p-1 text-2xl font-extrabold text-white">
            #{item.id}
          </h3>
          <p className="mt-1 rounded-lg bg-white p-0.5 px-2 text-sm font-semibold text-primary">
            {formatTanggal(item.tanggal)}
          </p>
        </div>
        <span
          className={`inline-flex items-center rounded-full border-2 px-3 py-1 text-xs font-bold ${status.kelas}`}
        >
          {labelTahapPesanan(item.tahap)}
        </span>
      </div>

      <div className="grid gap-1 sm:grid-cols-[1fr_auto]">
        <div className="space-y-4 p-3.5">
          <div className="grid gap-3 text-sm sm:grid-cols-2">
            <div className="space-y-3 rounded-md border-2 border-primary bg-white p-2.5">
              <div>
                <p className="text-sm font-bold text-primary">Metode</p>
                <p className="mt-1 font-bold text-quaternary">
                  {item.metode === "kirim"
                    ? "Dikirim ke alamat"
                    : "Ambil di toko"}
                </p>
              </div>
              <p className="rounded-md bg-[#ffe6c1] p-0.5 px-2 font-medium text-accentThrd outline-2 outline-accentThrd">
                {ringkasAlamat(item)}
              </p>
            </div>

            <div className="flex flex-col justify-between gap-3 rounded-md border-2 border-primary bg-white p-2.5">
              <div>
                <p className="text-sm font-bold text-primary">Isi pesanan</p>
                <p className="mt-1 font-bold text-quaternary">
                  {jenisBarang} jenis barang · {jumlahBarang} pcs
                </p>
              </div>

              <div className="flex flex-col">
                <div className="w-fit rounded-t-md bg-accentThrd p-0.5 px-1 outline-2 outline-accentThrd">
                  <p className="font-medium text-white">Ongkir</p>
                </div>

                <div className="flex justify-end rounded-md rounded-tl-none bg-[#ffe6c1] p-0.5 px-2 outline-2 outline-accentThrd">
                  <p className="font-bold text-accentThrd">
                    {item.metode === "kirim" ? rp(item.ongkir) : "Gratis"}
                  </p>
                </div>
              </div>
            </div>
          </div>
          <p
            className={`rounded-full p-0.5 px-1.5 text-center text-xs leading-5 font-bold outline-2 md:w-fit md:px-3 md:text-sm ${
              item.tahap === "dikonfirmasi"
                ? "bg-white text-side"
                : item.tahap === "menunggu_alamat"
                  ? "bg-yellow-50 text-yellow-500"
                  : item.tahap === "menunggu_pembayaran"
                    ? "bg-yellow-50 text-yellow-500"
                    : item.tahap === "ditolak"
                      ? "bg-red-50 text-red-600"
                      : item.tahap === "dibatalkan"
                        ? "bg-red-50 text-red-600"
                        : item.tahap === "kedaluwarsa"
                          ? "bg-slate-50 text-slate-500"
                          : "bg-white text-primary"
            }`}
          >
            {status.keterangan}
          </p>

          {(item.tahap === "menunggu_alamat" ||
            item.tahap === "menunggu_pembayaran" ||
            item.tahap === "dikonfirmasi") && (
            <div className="rounded-md border-2 border-primary bg-white p-1.5 px-2">
              <ProgresPesanan tahap={item.tahap} />
            </div>
          )}
        </div>

        <div className="flex flex-col justify-between gap-4 border-t-2 border-accentThrd bg-white p-3.5 sm:min-w-48 sm:items-end sm:justify-end sm:border-t-0 sm:border-l-2">
          <div className="w-full space-y-1.5">
            <div className="flex flex-col sm:items-end">
              <p className="w-fit rounded-t-md border-2 border-b-0 border-accentThrd bg-accentThrd p-px px-1.5 text-xs font-semibold text-white">
                Total Pesanan
              </p>
              <p className="w-full rounded-md rounded-tl-none border-2 border-accentThrd bg-[#ffe6c1] p-1 px-2 text-right text-xl font-extrabold text-accentThrd sm:rounded-tl-md sm:rounded-tr-none sm:text-lg">
                {rp(item.total)}
              </p>
            </div>

            <div className="flex flex-col sm:items-end">
              <p className="w-fit rounded-t-md border-2 border-b-0 border-accentThrd bg-accentThrd p-px px-1.5 text-xs font-semibold text-white">
                Pesanan + Ongkir
              </p>
              <p className="w-full rounded-md rounded-tl-none border-2 border-accentThrd bg-[#ffe6c1] p-1 px-2 text-right text-xl font-extrabold text-accentThrd sm:rounded-tl-md sm:rounded-tr-none sm:text-lg">
                {rp(Number(item.total) + Number(item.ongkir || 0))}
              </p>
            </div>
          </div>
          <Link to={`/pesan/${item.id}`} className="h-fit w-full">
            <motion.button
              className="w-full cursor-pointer rounded-full border p-1.25 px-4"
              initial={{
                backgroundColor: "var(--color-side)",
                borderColor: "var(--color-side)",
                color: "#ffffff",
              }}
              whileTap={{
                backgroundColor: "#ffffff",
                color: "var(--color-side)",
              }}
              transition={{
                duration: 0,
              }}
            >
              <span className="font-bold">Detail pesanan</span>
            </motion.button>
          </Link>
        </div>
      </div>
    </article>
  );
}

function DaftarAkun() {
  const { pelanggan, keluar, perbaruiProfil } = usePelanggan();
  const navigate = useNavigate();
  const [pesanan, setPesanan] = useState(null);
  const [galat, setGalat] = useState("");
  const [memuat, setMemuat] = useState(true);
  const [menyegarkan, setMenyegarkan] = useState(false);
  const [filter, setFilter] = useState("semua");
  const [pencarian, setPencarian] = useState("");
  const [editProfil, setEditProfil] = useState(false);
  const [formProfil, setFormProfil] = useState(() => formDariProfil(pelanggan));
  const [menyimpanProfil, setMenyimpanProfil] = useState(false);
  const [galatProfil, setGalatProfil] = useState("");
  const [berhasilProfil, setBerhasilProfil] = useState("");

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

  const muat = useCallback(async () => {
    setMenyegarkan(true);
    try {
      const data = await api("/order/saya");
      setPesanan(Array.isArray(data) ? data : []);
      setGalat("");
    } catch (error) {
      setGalat(error.message || "Daftar pesanan belum dapat dimuat.");
    } finally {
      setMemuat(false);
      setMenyegarkan(false);
    }
  }, []);

  useEffect(() => {
    const pemuatanAwal = window.setTimeout(() => {
      void muat();
    }, 0);
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") void muat();
    }, 30000);
    return () => {
      window.clearTimeout(pemuatanAwal);
      window.clearInterval(timer);
    };
  }, [muat]);

  const statistik = useMemo(() => {
    const daftar = pesanan || [];
    return {
      semua: daftar.length,
      perlu_tindakan: daftar.filter(
        (item) => kelompokPesanan(item.tahap) === "perlu_tindakan",
      ).length,
      dikonfirmasi: daftar.filter((item) => item.tahap === "dikonfirmasi")
        .length,
      riwayat: daftar.filter(
        (item) => kelompokPesanan(item.tahap) === "riwayat",
      ).length,
    };
  }, [pesanan]);

  const daftarTampil = useMemo(() => {
    const kata = pencarian.trim().replace(/^#/, "").toLowerCase();
    return (pesanan || []).filter((item) => {
      const cocokFilter =
        filter === "semua" || kelompokPesanan(item.tahap) === filter;
      const cocokCari = !kata || String(item.id).toLowerCase().includes(kata);
      return cocokFilter && cocokCari;
    });
  }, [pesanan, filter, pencarian]);

  async function logout() {
    await keluar();
    navigate("/", { replace: true });
  }

  function mulaiEditProfil() {
    setFormProfil(formDariProfil(pelanggan));
    setGalatProfil("");
    setBerhasilProfil("");
    setEditProfil(true);
  }

  async function simpanProfil(event) {
    event.preventDefault();
    if (menyimpanProfil) return;

    const alamatTerisi = KOLOM_ALAMAT.some((kolom) => formProfil[kolom].trim());
    const alamatWajib = [
      "provinsi",
      "kota",
      "kecamatan",
      "kode_pos",
      "nama_jalan",
    ];
    if (
      alamatTerisi &&
      alamatWajib.some((kolom) => !formProfil[kolom].trim())
    ) {
      setGalatProfil(
        "Lengkapi provinsi, kabupaten/kota, kecamatan, kode pos, dan nama jalan, atau kosongkan seluruh alamat.",
      );
      return;
    }
    if (alamatTerisi && !/^\d{5}$/.test(formProfil.kode_pos)) {
      setGalatProfil("Kode pos harus terdiri dari 5 digit angka.");
      return;
    }
    if (
      formProfil.no_telepon !== pelanggan?.no_telepon &&
      !formProfil.password_lama
    ) {
      setGalatProfil(
        "Masukkan kata sandi saat ini untuk mengganti nomor WhatsApp.",
      );
      return;
    }

    setMenyimpanProfil(true);
    setGalatProfil("");
    setBerhasilProfil("");
    try {
      const payload = {
        no_telepon: formProfil.no_telepon,
        ...(formProfil.no_telepon !== pelanggan?.no_telepon
          ? { password_lama: formProfil.password_lama }
          : {}),
        ...Object.fromEntries(
          KOLOM_ALAMAT.map((kolom) => [
            kolom,
            formProfil[kolom].trim() || null,
          ]),
        ),
      };
      const data = await perbaruiProfil(payload);
      setFormProfil(formDariProfil(data));
      setEditProfil(false);
      setBerhasilProfil("Profil dan alamat utama berhasil disimpan.");
    } catch (error) {
      setGalatProfil(
        error.message || "Profil belum dapat disimpan. Silakan coba lagi.",
      );
    } finally {
      setMenyimpanProfil(false);
    }
  }

  const daftarKotaProfil = KOTA_PER_PROVINSI[formProfil.provinsi] || [];
  let daftarKecamatanProfil = [];
  if (formProfil.provinsi && formProfil.kota) {
    try {
      daftarKecamatanProfil = daftarKecamatan(
        formProfil.provinsi,
        formProfil.kota,
      );
    } catch {
      daftarKecamatanProfil = [];
    }
  }
  const alamatProfil = [
    pelanggan?.nama_jalan,
    pelanggan?.detail_lainnya,
    pelanggan?.kecamatan,
    pelanggan?.kota,
    pelanggan?.provinsi,
    pelanggan?.kode_pos,
  ]
    .filter(Boolean)
    .join(", ");

  return (
    <div className="app">
      <Navbar />
      <main className="min-h-dvh bg-linear-to-b from-side/35 from-10% to-primary/15 to-40% px-4 pt-28 pb-20 sm:pt-32">
        <div className="mx-auto w-full max-w-6xl space-y-7 select-none">
          <div className="relative h-fit w-full">
            <header className="relative z-1 overflow-hidden rounded-sm bg-linear-to-r from-side from-30% to-white p-6 text-white shadow-sm sm:p-9">
              <div
                className="absolute -top-20 -right-14 size-64 rounded-full bg-accentThrd/50"
                aria-hidden="true"
              />
              <div
                className="absolute right-32 -bottom-28 size-56 rounded-full bg-accentThrd/20"
                aria-hidden="true"
              />
              <div className="relative flex flex-wrap items-center justify-between gap-6">
                <div className="flex min-w-0 items-center gap-4 sm:gap-5">
                  <div
                    className="grid size-16 shrink-0 place-items-center rounded-2xl border border-white/80 bg-primary/70 text-xl font-extrabold sm:size-20 sm:text-2xl"
                    aria-hidden="true"
                  >
                    {inisial(pelanggan?.nama)}
                  </div>
                  <div className="min-w-0">
                    <p className="text-xs font-bold tracking-[0.18em] text-quaternary uppercase">
                      Ruang pelanggan
                    </p>

                    <h1 className="mt-1 truncate text-2xl font-extrabold sm:text-3xl">
                      Halo, {pelanggan?.nama || "Pelanggan"}
                    </h1>

                    <p className="mt-1 text-sm text-white">
                      Kelola pesanan dan pantau statusnya di sini.
                    </p>
                  </div>
                </div>

                <div className="flex w-full flex-wrap gap-3 sm:w-auto">
                  <Link to="/produk" className="h-fit w-fit">
                    <motion.button
                      className="h-fit w-fit cursor-pointer rounded-full border p-2 px-4"
                      initial={{
                        backgroundColor: "var(--color-primary)",
                        borderColor: "var(--color-primary)",
                        color: "#ffffff",
                      }}
                      whileTap={{
                        backgroundColor: "#ffffff",
                        color: "var(--color-primary)",
                      }}
                      transition={{
                        duration: 0,
                      }}
                    >
                      <span className="font-bold">Belanja produk</span>
                    </motion.button>
                  </Link>
                  <motion.button
                    type="button"
                    onClick={logout}
                    className="h-fit w-fit cursor-pointer"
                    initial="rest"
                    whileTap="tap"
                  >
                    <motion.div
                      className="rounded-full border p-2 px-4"
                      variants={{
                        rest: {
                          backgroundColor: "var(--color-red-600)",
                          borderColor: "var(--color-red-600)",
                          color: "#ffffff",
                        },
                        tap: {
                          backgroundColor: "var(--color-red-50)",
                          color: "var(--color-red-600)",
                        },
                      }}
                      transition={{
                        duration: 0,
                      }}
                    >
                      <span className="font-bold">Keluar</span>
                    </motion.div>
                  </motion.button>
                </div>
              </div>
            </header>

            <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
          </div>

          <section
            aria-label="Ringkasan pesanan"
            className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4"
          >
            <KartuRingkasan
              label="Semua pesanan"
              angka={statistik.semua}
              keterangan="Seluruh pesanan akun ini"
            />
            <KartuRingkasan
              label="Perlu tindakan"
              angka={statistik.perlu_tindakan}
              keterangan="Menunggu pemeriksaan atau pembayaran"
              aksen="text-[#b35d09]"
            />
            <KartuRingkasan
              label="Terkonfirmasi"
              angka={statistik.dikonfirmasi}
              keterangan="Pembayaran sudah diverifikasi"
              aksen="text-[#267044]"
            />
            <KartuRingkasan
              label="Riwayat"
              angka={statistik.riwayat}
              keterangan="Pesanan ditolak, dibatalkan, atau kedaluwarsa"
              aksen="text-[#68735f]"
            />
          </section>

          <section className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_19rem]">
            <div className="min-w-0 space-y-5">
              <div className="relative h-fit w-full">
                <div className="relative z-1 space-y-4 rounded-sm border-2 border-side bg-white p-4">
                  <div className="flex flex-wrap items-end justify-between gap-4">
                    <div>
                      <p className="text-xs font-bold tracking-[0.16em] text-quaternary uppercase">
                        Aktivitas akun
                      </p>
                      <h2 className="mt-1 text-3xl font-extrabold text-primary">
                        Pesanan saya
                      </h2>
                      <p className="mt-1 text-sm text-accentThrd">
                        Status diperbarui otomatis setiap 30 detik saat halaman
                        terbuka.
                      </p>
                    </div>
                    <motion.button
                      type="button"
                      onClick={() => void muat()}
                      disabled={menyegarkan}
                      className={`h-fit w-fit cursor-pointer ${menyegarkan ? "grayscale disabled:cursor-wait" : ""}`}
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
                        <span className="font-bold">
                          {menyegarkan ? "Memperbarui…" : "Perbarui"}
                        </span>
                      </motion.div>
                    </motion.button>
                  </div>

                  <div
                    className="flex flex-wrap gap-2"
                    role="group"
                    aria-label="Filter pesanan"
                  >
                    {FILTER.map((opsi) => (
                      <motion.button
                        key={opsi.id}
                        type="button"
                        onClick={() => setFilter(opsi.id)}
                        aria-pressed={filter === opsi.id}
                        className="h-fit w-fit rounded-full"
                        initial="rest"
                        whileHover="hover"
                        animate="rest"
                      >
                        <motion.div
                          className="relative overflow-hidden rounded-full border bg-white p-2 px-4 text-sm font-bold"
                          variants={{
                            rest: {
                              borderColor:
                                filter === opsi.id
                                  ? "var(--color-side)"
                                  : "var(--color-slate-600)",
                            },
                            hover: {
                              borderColor: "var(--color-side)",
                            },
                          }}
                          transition={{
                            duration: 0.1,
                          }}
                        >
                          <motion.div
                            className="relative z-1"
                            variants={{
                              rest: {
                                color:
                                  filter === opsi.id
                                    ? "#ffffff"
                                    : "var(--color-slate-600)",
                              },
                              hover: {
                                color:
                                  filter === opsi.id
                                    ? "#ffffff"
                                    : "var(--color-side)",
                              },
                            }}
                          >
                            <span>{opsi.label}</span>

                            <span className="ml-2 tabular-nums">
                              {statistik[opsi.id]}
                            </span>
                          </motion.div>

                          <div
                            className={`absolute top-0 left-1/2 h-8 w-8 -translate-x-1/2 rounded-full bg-side transition ${filter === opsi.id ? "scale-600" : "scale-0"}`}
                          />
                        </motion.div>
                      </motion.button>
                    ))}
                  </div>
                </div>

                <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </div>

              <label className="relative block h-fit w-full">
                <span className="sr-only">Cari nomor pesanan</span>
                <span className="relative z-1 block">
                  <svg
                    className="pointer-events-none absolute top-1/2 left-3.5 size-6 -translate-y-1/2 text-side"
                    viewBox="0 0 24 24"
                    fill="none"
                    aria-hidden="true"
                  >
                    <circle
                      cx="10.8"
                      cy="10.8"
                      r="6.8"
                      stroke="currentColor"
                      strokeWidth="2.5"
                    />
                    <path
                      d="m16 16 4.2 4.2"
                      stroke="currentColor"
                      strokeWidth="2.5"
                      strokeLinecap="round"
                    />
                  </svg>
                  <input
                    type="search"
                    value={pencarian}
                    onChange={(event) => setPencarian(event.target.value)}
                    placeholder="Cari nomor pesanan, contoh: 123"
                    className="min-h-12 w-full rounded-sm border-2 border-side bg-white pr-4 pl-12 text-sm text-side transition outline-none placeholder:text-slate-400 focus:border-accentThrd focus:ring-2 focus:ring-accentThrd/20"
                  />
                </span>

                <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </label>

              {galat && (
                <div
                  role="alert"
                  className="flex flex-wrap items-center justify-between gap-3 rounded-sm border-2 border-red-600 bg-red-50 p-4 text-sm text-red-600"
                >
                  <span>{galat}</span>
                  <motion.button
                    type="button"
                    onClick={() => void muat()}
                    className="mx-auto h-fit cursor-pointer"
                    initial="rest"
                    whileTap="tap"
                  >
                    <motion.div
                      className="rounded-full border p-2 px-4 text-center"
                      variants={{
                        rest: {
                          backgroundColor: "var(--color-red-600)",
                          borderColor: "var(--color-red-600)",
                          color: "#ffffff",
                        },
                        tap: {
                          backgroundColor: "var(--color-red-50)",
                          color: "var(--color-red-600)",
                        },
                      }}
                      transition={{
                        duration: 0,
                      }}
                    >
                      <span className="font-bold">Coba lagi</span>
                    </motion.div>
                  </motion.button>
                </div>
              )}

              {memuat ? (
                <div className="relative h-fit w-full">
                  <div
                    role="status"
                    className="relative z-1 flex min-h-180 flex-col justify-center space-y-3 rounded-sm border-2 border-side bg-[#d6fdb8] p-4 text-center"
                  >
                    <span className="text-2xl font-bold text-primary">
                      Memuat pesanan Anda…
                    </span>
                  </div>

                  <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
                </div>
              ) : !galat && daftarTampil.length === 0 ? (
                <div className="relative h-fit w-full">
                  <div className="relative z-1 flex min-h-180 flex-col justify-center space-y-3 rounded-sm border-2 border-side bg-[#d6fdb8] p-4 text-center">
                    <div
                      className="mx-auto grid size-14 place-items-center rounded-full bg-side text-white"
                      aria-hidden="true"
                    >
                      {pencarian ? (
                        <svg className="size-7" viewBox="0 0 24 24" fill="none">
                          <circle
                            cx="10.8"
                            cy="10.8"
                            r="6.8"
                            stroke="currentColor"
                            strokeWidth="1.8"
                          />
                          <path
                            d="m16 16 4.2 4.2"
                            stroke="currentColor"
                            strokeWidth="1.8"
                            strokeLinecap="round"
                          />
                        </svg>
                      ) : (
                        <svg className="size-7" viewBox="0 0 24 24" fill="none">
                          <path
                            d="m3 7 9-4 9 4v10l-9 4-9-4V7Z"
                            stroke="currentColor"
                            strokeWidth="1.7"
                            strokeLinejoin="round"
                          />
                          <path
                            d="m3.5 7.2 8.5 4 8.5-4M12 11.5V21M7.5 5l9 4"
                            stroke="currentColor"
                            strokeWidth="1.7"
                            strokeLinejoin="round"
                          />
                        </svg>
                      )}
                    </div>
                    <p className="text-lg font-bold text-primary">
                      {pencarian
                        ? "Pesanan tidak ditemukan"
                        : filter === "semua"
                          ? "Belum ada pesanan"
                          : "Belum ada pesanan di kategori ini"}
                    </p>
                    <p className="mx-auto max-w-md text-sm leading-6 text-quaternary">
                      {pencarian
                        ? "Coba periksa kembali nomor pesanan atau pilih filter lain."
                        : "Pesanan yang Anda buat akan muncul di sini. Anda bisa mulai memilih produk kapan saja."}
                    </p>
                    {filter === "semua" && !pencarian && (
                        <Link to="/produk" className="h-fit w-fit mx-auto">
                          <motion.button
                            className="w-full cursor-pointer rounded-full border p-2 px-4"
                            initial={{
                              backgroundColor: "var(--color-side)",
                              borderColor: "var(--color-side)",
                              color: "#ffffff",
                            }}
                            whileTap={{
                              backgroundColor: "#ffffff",
                              color: "var(--color-side)",
                            }}
                            transition={{
                              duration: 0,
                            }}
                          >
                            <span className="font-bold">Jelajahi produk</span>
                          </motion.button>
                        </Link>
                    )}
                    {(filter !== "semua" || pencarian) && (
                      <motion.button
                        type="button"
                        onClick={() => {
                          setFilter("semua");
                          setPencarian("");
                        }}
                        className="mx-auto h-fit w-fit cursor-pointer"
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
                          <span className="font-bold">
                            Tampilkan semua pesanan
                          </span>
                        </motion.div>
                      </motion.button>
                    )}
                  </div>

                  <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
                </div>
              ) : (
                <div className="relative h-fit w-full">
                  <div className="relative z-1 max-h-200 min-h-200 snap-y scrollbar-thin scrollbar-thumb-side space-y-4 overflow-y-auto rounded-sm border-2 border-side bg-[#d6fdb8] p-4">
                    {daftarTampil.map((item) => (
                      <KartuPesanan key={item.id} item={item} />
                    ))}
                  </div>

                  <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
                </div>
              )}
            </div>

            <aside className="space-y-4">
              <div className="relative h-fit w-full">
                <section className="relative z-1 rounded-sm border-2 border-side bg-white p-4">
                  <div className="flex flex-col overflow-hidden rounded-lg">
                    <p className="bg-side p-1 px-3 text-xs font-bold tracking-[0.16em] text-white uppercase">
                      Profil akun
                    </p>
                    <h2 className="bg-primary p-1 px-3 text-2xl font-extrabold text-white">
                      Informasi Anda
                    </h2>
                  </div>

                  <div className="mt-5 space-y-4">
                    <div>
                      <p className="w-fit rounded-t-md border-2 border-accentThrd bg-accentThrd p-0.5 px-2 text-xs font-bold text-white">
                        Nama lengkap
                      </p>
                      <p className="wrap-break-words rounded-md rounded-tl-none border-2 border-accentThrd bg-[#ffe6c1] p-1 px-3 text-sm font-bold text-accentThrd">
                        {pelanggan?.nama || "—"}
                      </p>
                    </div>

                    {!editProfil ? (
                      <>
                        <div>
                          <p className="w-fit rounded-t-md border-2 border-accentThrd bg-accentThrd p-0.5 px-2 text-xs font-bold text-white">
                            Nomor WhatsApp
                          </p>
                          <p className="wrap-break-words rounded-md rounded-tl-none border-2 border-accentThrd bg-[#ffe6c1] p-1 px-3 text-sm font-bold text-accentThrd">
                            {pelanggan?.no_telepon || "—"}
                          </p>
                        </div>
                        <div>
                          <p className="w-fit rounded-t-md border-2 border-accentThrd bg-accentThrd p-0.5 px-2 text-xs font-bold text-white">
                            Alamat utama untuk pemesanan
                          </p>
                          <p className="wrap-break-words rounded-md rounded-tl-none border-2 border-accentThrd bg-[#ffe6c1] p-1 px-3 text-sm font-bold text-accentThrd">
                            {alamatProfil || "Belum ada alamat tersimpan"}
                          </p>
                        </div>
                        <p className="rounded-md border-2 border-slate-600 bg-slate-50 p-3.5 text-xs leading-5 text-slate-600">
                          Alamat ini akan dipakai otomatis saat membuat pesanan.
                          Anda tetap bisa memilih alamat lain tanpa mengubah
                          alamat utama.
                        </p>
                        <motion.button
                          type="button"
                          onClick={mulaiEditProfil}
                          className="h-fit w-full cursor-pointer"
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
                            <span className="font-bold">
                              Ubah nomor dan alamat
                            </span>
                          </motion.div>
                        </motion.button>
                      </>
                    ) : (
                      <form
                        onSubmit={simpanProfil}
                        className="space-y-4"
                        aria-busy={menyimpanProfil}
                      >
                        <label
                          className="block text-xs font-semibold"
                          htmlFor="profil-no-telepon"
                        >
                          <span className="w-fit rounded-t-md border-2 border-primary bg-primary p-0.5 px-2 text-xs font-bold text-white">
                            Nomor WhatsApp
                          </span>
                          <input
                            id="profil-no-telepon"
                            className={`${INPUT_PROFIL}`}
                            type="tel"
                            inputMode="tel"
                            autoComplete="tel"
                            required
                            minLength={10}
                            maxLength={25}
                            value={formProfil.no_telepon}
                            onChange={(event) =>
                              setFormProfil((f) => ({
                                ...f,
                                no_telepon: event.target.value,
                              }))
                            }
                            disabled={menyimpanProfil}
                          />
                        </label>

                        {formProfil.no_telepon !== pelanggan?.no_telepon && (
                          <label
                            className="block text-xs font-semibold"
                            htmlFor="profil-password-lama"
                          >
                            <span className="w-fit rounded-t-md border-2 border-primary bg-primary p-0.5 px-2 text-xs font-bold text-white">
                              Kata sandi saat ini untuk mengganti nomor
                            </span>

                            <input
                              id="profil-password-lama"
                              className={`${INPUT_PROFIL}`}
                              type="password"
                              autoComplete="current-password"
                              required
                              maxLength={72}
                              value={formProfil.password_lama}
                              onChange={(event) =>
                                setFormProfil((f) => ({
                                  ...f,
                                  password_lama: event.target.value,
                                }))
                              }
                              disabled={menyimpanProfil}
                            />
                          </label>
                        )}

                        <div className="rounded-md border-2 border-slate-600 p-2">
                          <p className="text-sm font-bold text-primary">
                            Alamat utama
                          </p>
                          <p className="mt-1 mb-2 text-xs leading-5 text-quaternary">
                            Kosongkan semua kolom alamat bila ingin menghapus
                            alamat tersimpan.
                          </p>
                          <motion.button
                            type="button"
                            onClick={() =>
                              setFormProfil((f) => ({ ...f, ...ALAMAT_KOSONG }))
                            }
                            disabled={menyimpanProfil}
                            className="h-fit w-full cursor-pointer disabled:cursor-not-allowed disabled:grayscale"
                            initial="rest"
                            whileTap="tap"
                          >
                            <motion.div
                              className="rounded-full border p-px px-2"
                              variants={{
                                rest: {
                                  backgroundColor: "var(--color-red-600)",
                                  borderColor: "var(--color-red-600)",
                                  color: "#ffffff",
                                },
                                tap: {
                                  backgroundColor: "var(--color-red-50)",
                                  color: "var(--color-red-600)",
                                },
                              }}
                              transition={{
                                duration: 0,
                              }}
                            >
                              <span className="text-sm font-bold">
                                Hapus Alamat Tersimpan
                              </span>
                            </motion.div>
                          </motion.button>
                        </div>

                        <label
                          className="block text-xs font-semibold"
                          htmlFor="profil-provinsi"
                        >
                          <span className="w-fit rounded-t-md border-2 border-primary bg-primary p-0.5 px-2 text-xs font-bold text-white">
                            Provinsi
                          </span>
                          <select
                            id="profil-provinsi"
                            className={`${INPUT_PROFIL}`}
                            value={formProfil.provinsi}
                            onChange={(event) =>
                              setFormProfil((f) => ({
                                ...f,
                                provinsi: event.target.value,
                                kota: "",
                                kecamatan: "",
                              }))
                            }
                            disabled={menyimpanProfil}
                          >
                            <option value="">Pilih provinsi</option>
                            {PROVINSI.map((provinsi) => (
                              <option key={provinsi} value={provinsi}>
                                {provinsi}
                              </option>
                            ))}
                          </select>
                        </label>

                        <label
                          className="block text-xs font-semibold"
                          htmlFor="profil-kota"
                        >
                          <span className="w-fit rounded-t-md border-2 border-primary bg-primary p-0.5 px-2 text-xs font-bold text-white">
                            Kota / Kabupaten
                          </span>

                          <select
                            id="profil-kota"
                            className={`${INPUT_PROFIL}`}
                            value={formProfil.kota}
                            onChange={(event) =>
                              setFormProfil((f) => ({
                                ...f,
                                kota: event.target.value,
                                kecamatan: "",
                              }))
                            }
                            disabled={menyimpanProfil || !formProfil.provinsi}
                          >
                            <option value="">Pilih kota / kabupaten</option>
                            {formProfil.kota &&
                              !daftarKotaProfil.includes(formProfil.kota) && (
                                <option value={formProfil.kota}>
                                  {formProfil.kota}
                                </option>
                              )}
                            {daftarKotaProfil.map((kota) => (
                              <option key={kota} value={kota}>
                                {kota}
                              </option>
                            ))}
                          </select>
                        </label>

                        <label
                          className="block text-xs font-semibold"
                          htmlFor="profil-kecamatan"
                        >
                          <span className="w-fit rounded-t-md border-2 border-primary bg-primary p-0.5 px-2 text-xs font-bold text-white">
                            Kecamatan
                          </span>
                          <select
                            id="profil-kecamatan"
                            className={`${INPUT_PROFIL}`}
                            value={formProfil.kecamatan}
                            onChange={(event) =>
                              setFormProfil((f) => ({
                                ...f,
                                kecamatan: event.target.value,
                              }))
                            }
                            disabled={
                              menyimpanProfil ||
                              !formProfil.kota ||
                              daftarKecamatanProfil.length === 0
                            }
                          >
                            <option value="">Pilih kecamatan</option>
                            {formProfil.kecamatan &&
                              !daftarKecamatanProfil.includes(
                                formProfil.kecamatan,
                              ) && (
                                <option value={formProfil.kecamatan}>
                                  {formProfil.kecamatan}
                                </option>
                              )}
                            {daftarKecamatanProfil.map((kecamatan) => (
                              <option key={kecamatan} value={kecamatan}>
                                {kecamatan}
                              </option>
                            ))}
                          </select>
                        </label>

                        <label
                          className="block text-xs font-semibold"
                          htmlFor="profil-kode-pos"
                        >
                          <span className="w-fit rounded-t-md border-2 border-primary bg-primary p-0.5 px-2 text-xs font-bold text-white">
                            Kode Pos
                          </span>
                          <input
                            id="profil-kode-pos"
                            className={`${INPUT_PROFIL}`}
                            inputMode="numeric"
                            pattern="\d{5}"
                            title="Kode pos terdiri dari 5 digit angka"
                            maxLength={5}
                            value={formProfil.kode_pos}
                            onChange={(event) =>
                              setFormProfil((f) => ({
                                ...f,
                                kode_pos: event.target.value
                                  .replace(/\D/g, "")
                                  .slice(0, 5),
                              }))
                            }
                            disabled={menyimpanProfil}
                          />
                        </label>

                        <label
                          className="block text-xs font-semibold"
                          htmlFor="profil-nama-jalan"
                        >
                          <span className="w-fit rounded-t-md border-2 border-primary bg-primary p-0.5 px-2 text-xs font-bold text-white">
                            Nama Jalan
                          </span>
                          <input
                            id="profil-nama-jalan"
                            className={`${INPUT_PROFIL}`}
                            maxLength={255}
                            value={formProfil.nama_jalan}
                            onChange={(event) =>
                              setFormProfil((f) => ({
                                ...f,
                                nama_jalan: event.target.value,
                              }))
                            }
                            disabled={menyimpanProfil}
                          />
                        </label>

                        <label
                          className="block text-xs font-semibold"
                          htmlFor="profil-detail-alamat"
                        >
                          <span className="w-fit rounded-t-md border-2 border-primary bg-primary p-0.5 px-2 text-xs font-bold text-white">
                            Detail alamat / patokan (opsional)
                          </span>
                          <textarea
                            id="profil-detail-alamat"
                            className={`${INPUT_PROFIL} min-h-20 resize-y`}
                            maxLength={255}
                            value={formProfil.detail_lainnya}
                            onChange={(event) =>
                              setFormProfil((f) => ({
                                ...f,
                                detail_lainnya: event.target.value,
                              }))
                            }
                            disabled={menyimpanProfil}
                          />
                        </label>

                        {galatProfil && (
                          <p
                            role="alert"
                            className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs leading-5 text-red-800"
                          >
                            {galatProfil}
                          </p>
                        )}
                        <div className="grid grid-cols-2 gap-2">
                          <motion.button
                            type="submit"
                            disabled={menyimpanProfil}
                            className="h-fit w-full cursor-pointer disabled:cursor-wait disabled:grayscale"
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
                              <span className="text-sm font-bold">
                                {menyimpanProfil ? "Menyimpan…" : "Simpan"}
                              </span>
                            </motion.div>
                          </motion.button>

                          <motion.button
                            type="button"
                            disabled={menyimpanProfil}
                            onClick={() => {
                              setEditProfil(false);
                              setGalatProfil("");
                              setFormProfil(formDariProfil(pelanggan));
                            }}
                            className="h-fit w-full cursor-pointer disabled:cursor-not-allowed disabled:opacity-70"
                            initial="rest"
                            whileTap="tap"
                          >
                            <motion.div
                              className="rounded-full border p-2 px-4"
                              variants={{
                                rest: {
                                  backgroundColor: "var(--color-slate-600)",
                                  borderColor: "var(--color-slate-600)",
                                  color: "#ffffff",
                                },
                                tap: {
                                  backgroundColor: "var(--color-slate-50)",
                                  color: "var(--color-slate-600)",
                                },
                              }}
                              transition={{
                                duration: 0,
                              }}
                            >
                              <span className="text-sm font-bold">Batal</span>
                            </motion.div>
                          </motion.button>
                        </div>
                      </form>
                    )}
                    {berhasilProfil && (
                      <p
                        role="status"
                        className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs leading-5 text-emerald-800"
                      >
                        {berhasilProfil}
                      </p>
                    )}
                  </div>
                </section>

                <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </div>

              <div className="relative h-fit w-full">
                <section className="relative z-1 space-y-2 rounded-sm border-2 border-side bg-white p-4">
                  <div className="overflow-hidden rounded-md">
                    <p className="bg-side p-1 px-3 text-xs font-bold tracking-[0.16em] text-white uppercase">
                      Perlu bantuan?
                    </p>
                    <h2 className="bg-primary p-1 px-3 text-lg font-extrabold text-white">
                      Pesanan atau pembayaran?
                    </h2>
                  </div>
                  <p className="rounded-md border-2 border-slate-600 bg-slate-50 p-2 text-sm leading-6 text-slate-600">
                    Buka detail pesanan untuk melihat status terbaru dan langkah
                    yang perlu dilakukan.
                  </p>

                  <Link to="/kontak" className="h-fit w-full">
                    <motion.button
                      className="w-full rounded-full border p-2 px-4"
                      initial={{
                        backgroundColor: "var(--color-side)",
                        borderColor: "var(--color-side)",
                        color: "#ffffff",
                      }}
                      whileTap={{
                        backgroundColor: "#ffffff",
                        color: "var(--color-side)",
                      }}
                      transition={{
                        duration: 0,
                      }}
                    >
                      <span className="font-bold">Hubungi kami</span>
                    </motion.button>
                  </Link>
                </section>

                <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
              </div>
            </aside>
          </section>
        </div>
      </main>
      <Footer />
    </div>
  );
}

export default function Akun() {
  return (
    <GerbangPelanggan>
      <DaftarAkun />
    </GerbangPelanggan>
  );
}
