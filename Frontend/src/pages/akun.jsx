import { useCallback, useEffect, useMemo, useState } from "react";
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
    kelas: "border-amber-200 bg-amber-50 text-amber-900",
    keterangan: "Alamat dan pesanan sedang menunggu pemeriksaan admin.",
  },
  menunggu_pembayaran: {
    kelas: "border-orange-200 bg-orange-50 text-orange-900",
    keterangan: "Alamat disetujui. Buka detail untuk melihat langkah pembayaran.",
  },
  dikonfirmasi: {
    kelas: "border-emerald-200 bg-emerald-50 text-emerald-900",
    keterangan: "Alamat dan pembayaran sudah diverifikasi admin.",
  },
  ditolak: {
    kelas: "border-red-200 bg-red-50 text-red-900",
    keterangan: "Pesanan ditolak. Hubungi admin jika Anda memerlukan bantuan.",
  },
  dibatalkan: {
    kelas: "border-stone-200 bg-stone-100 text-stone-800",
    keterangan: "Pesanan ini sudah dibatalkan.",
  },
  kedaluwarsa: {
    kelas: "border-stone-200 bg-stone-100 text-stone-800",
    keterangan: "Batas waktu pesanan sudah lewat.",
  },
};

const FILTER = [
  { id: "semua", label: "Semua" },
  { id: "perlu_tindakan", label: "Perlu tindakan" },
  { id: "dikonfirmasi", label: "Terkonfirmasi" },
  { id: "riwayat", label: "Riwayat" },
];

const KOLOM_ALAMAT = ["provinsi", "kota", "kecamatan", "kode_pos", "nama_jalan", "detail_lainnya"];
const ALAMAT_KOSONG = Object.freeze({
  provinsi: "",
  kota: "",
  kecamatan: "",
  kode_pos: "",
  nama_jalan: "",
  detail_lainnya: "",
});
const INPUT_PROFIL = "min-h-11 w-full rounded-xl border border-[#dce5d4] bg-white px-3 py-2 text-sm text-[#34442c] outline-none focus:border-[#446c31] focus:ring-2 focus:ring-[#446c31]/15";

function formDariProfil(pelanggan) {
  return {
    no_telepon: pelanggan?.no_telepon || "",
    password_lama: "",
    ...Object.fromEntries(KOLOM_ALAMAT.map((kolom) => [kolom, pelanggan?.[kolom] || ""])),
  };
}

const formatTanggal = (nilai) => {
  const tanggalOrder = new Date(nilai);
  if (Number.isNaN(tanggalOrder.getTime())) return "Tanggal tidak tersedia";
  return new Intl.DateTimeFormat("id-ID", {
    dateStyle: "long",
    timeStyle: "short",
    timeZone: "Asia/Jakarta",
  }).format(tanggalOrder) + " WIB";
};

function kelompokPesanan(tahap) {
  if (tahap === "menunggu_alamat" || tahap === "menunggu_pembayaran") return "perlu_tindakan";
  if (tahap === "dikonfirmasi") return "dikonfirmasi";
  return "riwayat";
}

function inisial(nama = "") {
  return nama
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((kata) => kata[0]?.toUpperCase())
    .join("") || "P";
}

function ringkasAlamat(item) {
  if (item.metode !== "kirim") return "Pengambilan di toko";
  return [item.nama_jalan, item.kecamatan, item.kota, item.provinsi].filter(Boolean).join(", ") || "Alamat pengiriman tersimpan";
}

function ProgresPesanan({ tahap }) {
  const langkah = ["Pesanan diterima", "Alamat diperiksa", "Pembayaran diverifikasi"];
  const indeks = tahap === "menunggu_alamat" ? 0 : tahap === "menunggu_pembayaran" ? 1 : tahap === "dikonfirmasi" ? 2 : -1;
  if (indeks < 0) return null;

  return (
    <ol className="grid grid-cols-3 gap-2" aria-label="Progres pesanan">
      {langkah.map((label, i) => {
        const selesai = i <= indeks;
        return (
          <li key={label} className="min-w-0">
            <div className={`mb-2 h-1.5 rounded-full ${selesai ? "bg-[#4e7a37]" : "bg-[#e7ecdf]"}`} />
            <p className={`text-[11px] leading-4 sm:text-xs ${selesai ? "font-bold text-[#345923]" : "text-[#85907c]"}`}>{label}</p>
          </li>
        );
      })}
    </ol>
  );
}

function KartuRingkasan({ label, angka, keterangan, aksen }) {
  return (
    <article className="rounded-2xl border border-[#e0e8d9] bg-white p-4 shadow-sm sm:p-5">
      <p className="text-sm font-semibold text-[#68735f]">{label}</p>
      <p className={`mt-2 text-3xl font-extrabold tabular-nums ${aksen || "text-[#1e4800]"}`}>{angka}</p>
      <p className="mt-1 text-xs text-[#7b8574]">{keterangan}</p>
    </article>
  );
}

function KartuPesanan({ item }) {
  const status = STATUS[item.tahap] || {
    kelas: "border-slate-200 bg-slate-50 text-slate-800",
    keterangan: "Buka detail untuk melihat informasi pesanan.",
  };
  const jenisBarang = Array.isArray(item.items) ? item.items.length : 0;
  const jumlahBarang = Array.isArray(item.items) ? item.items.reduce((jumlah, baris) => jumlah + Number(baris.jumlah || 0), 0) : 0;

  return (
    <article className="overflow-hidden rounded-3xl border border-[#dce5d4] bg-white shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#edf1e9] p-5 sm:p-6">
        <div>
          <p className="text-xs font-bold tracking-[0.14em] text-[#819077] uppercase">Nomor pesanan</p>
          <h3 className="mt-1 text-2xl font-extrabold text-[#1e4800]">#{item.id}</h3>
          <p className="mt-1 text-sm text-[#68735f]">{formatTanggal(item.tanggal)}</p>
        </div>
        <span className={`inline-flex min-h-9 items-center rounded-full border px-3.5 py-1.5 text-xs font-bold ${status.kelas}`}>
          {labelTahapPesanan(item.tahap)}
        </span>
      </div>

      <div className="grid gap-5 p-5 sm:grid-cols-[1fr_auto] sm:p-6">
        <div className="space-y-4">
          <div className="grid gap-3 text-sm sm:grid-cols-2">
            <div className="rounded-2xl bg-[#f7f9f4] p-3.5">
              <p className="text-xs font-semibold text-[#7b8574]">Cara menerima</p>
              <p className="mt-1 font-bold text-[#34442c]">{item.metode === "kirim" ? "Dikirim ke alamat" : "Ambil di toko"}</p>
              <p className="mt-1 leading-5 text-[#68735f]">{ringkasAlamat(item)}</p>
            </div>
            <div className="rounded-2xl bg-[#f7f9f4] p-3.5">
              <p className="text-xs font-semibold text-[#7b8574]">Isi pesanan</p>
              <p className="mt-1 font-bold text-[#34442c]">{jenisBarang} jenis barang · {jumlahBarang} pcs</p>
              <p className="mt-1 text-[#68735f]">Subtotal {rp(item.total)}</p>
              <p className="text-[#68735f]">Ongkir {item.metode === "kirim" ? rp(item.ongkir) : "Gratis"}</p>
            </div>
          </div>
          <p className="text-sm leading-5 text-[#68735f]">{status.keterangan}</p>
          <ProgresPesanan tahap={item.tahap} />
        </div>

        <div className="flex flex-row items-center justify-between gap-4 border-t border-[#edf1e9] pt-4 sm:min-w-48 sm:flex-col sm:items-end sm:justify-center sm:border-t-0 sm:border-l sm:pt-0 sm:pl-5">
          <div className="sm:text-right">
            <p className="text-xs font-semibold text-[#7b8574]">Total pesanan</p>
            <p className="mt-1 text-xl font-extrabold text-[#1e4800]">{rp(Number(item.total) + Number(item.ongkir || 0))}</p>
          </div>
          <Link
            to={`/pesan/${item.id}`}
            className="inline-flex min-h-11 shrink-0 items-center justify-center rounded-full bg-[#1e4800] px-5 py-2 text-sm font-bold text-white transition hover:bg-[#2a5f05] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#1e4800]"
          >
            Detail pesanan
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
    const pemuatanAwal = window.setTimeout(() => { void muat(); }, 0);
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
      perlu_tindakan: daftar.filter((item) => kelompokPesanan(item.tahap) === "perlu_tindakan").length,
      dikonfirmasi: daftar.filter((item) => item.tahap === "dikonfirmasi").length,
      riwayat: daftar.filter((item) => kelompokPesanan(item.tahap) === "riwayat").length,
    };
  }, [pesanan]);

  const daftarTampil = useMemo(() => {
    const kata = pencarian.trim().replace(/^#/, "").toLowerCase();
    return (pesanan || []).filter((item) => {
      const cocokFilter = filter === "semua" || kelompokPesanan(item.tahap) === filter;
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
    const alamatWajib = ["provinsi", "kota", "kecamatan", "kode_pos", "nama_jalan"];
    if (alamatTerisi && alamatWajib.some((kolom) => !formProfil[kolom].trim())) {
      setGalatProfil("Lengkapi provinsi, kabupaten/kota, kecamatan, kode pos, dan nama jalan, atau kosongkan seluruh alamat.");
      return;
    }
    if (alamatTerisi && !/^\d{5}$/.test(formProfil.kode_pos)) {
      setGalatProfil("Kode pos harus terdiri dari 5 digit angka.");
      return;
    }
    if (formProfil.no_telepon !== pelanggan?.no_telepon && !formProfil.password_lama) {
      setGalatProfil("Masukkan kata sandi saat ini untuk mengganti nomor WhatsApp.");
      return;
    }

    setMenyimpanProfil(true);
    setGalatProfil("");
    setBerhasilProfil("");
    try {
      const payload = {
        no_telepon: formProfil.no_telepon,
        ...(formProfil.no_telepon !== pelanggan?.no_telepon ? { password_lama: formProfil.password_lama } : {}),
        ...Object.fromEntries(KOLOM_ALAMAT.map((kolom) => [kolom, formProfil[kolom].trim() || null])),
      };
      const data = await perbaruiProfil(payload);
      setFormProfil(formDariProfil(data));
      setEditProfil(false);
      setBerhasilProfil("Profil dan alamat utama berhasil disimpan.");
    } catch (error) {
      setGalatProfil(error.message || "Profil belum dapat disimpan. Silakan coba lagi.");
    } finally {
      setMenyimpanProfil(false);
    }
  }

  const daftarKotaProfil = KOTA_PER_PROVINSI[formProfil.provinsi] || [];
  let daftarKecamatanProfil = [];
  if (formProfil.provinsi && formProfil.kota) {
    try {
      daftarKecamatanProfil = daftarKecamatan(formProfil.provinsi, formProfil.kota);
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
  ].filter(Boolean).join(", ");

  return (
    <div className="app">
      <Navbar />
      <main className="min-h-screen min-h-dvh bg-linear-to-b from-[#f2f5f0] to-[#f6f7eb] px-4 pt-28 pb-20 sm:pt-32">
        <div className="mx-auto w-full max-w-6xl space-y-7">
          <header className="relative overflow-hidden rounded-[2rem] bg-[#1e4800] p-6 text-white shadow-sm sm:p-9">
            <div className="absolute -top-20 -right-14 size-64 rounded-full bg-white/5" aria-hidden="true" />
            <div className="absolute right-32 -bottom-28 size-56 rounded-full bg-[#9fc67b]/10" aria-hidden="true" />
            <div className="relative flex flex-wrap items-center justify-between gap-6">
              <div className="flex min-w-0 items-center gap-4 sm:gap-5">
                <div className="grid size-16 shrink-0 place-items-center rounded-2xl border border-white/20 bg-white/10 text-xl font-extrabold sm:size-20 sm:text-2xl" aria-hidden="true">
                  {inisial(pelanggan?.nama)}
                </div>
                <div className="min-w-0">
                  <p className="text-xs font-bold tracking-[0.18em] text-[#c8dda9] uppercase">Ruang pelanggan</p>
                  <h1 className="mt-1 truncate text-2xl font-extrabold sm:text-3xl">Halo, {pelanggan?.nama || "Pelanggan"}</h1>
                  <p className="mt-1 text-sm text-white/75">Kelola pesanan dan pantau statusnya di sini.</p>
                </div>
              </div>
              <div className="flex w-full flex-wrap gap-3 sm:w-auto">
                <Link to="/produk" className="inline-flex min-h-11 flex-1 items-center justify-center rounded-full bg-white px-5 py-2 text-sm font-bold text-[#1e4800] transition hover:bg-[#eef5e7] sm:flex-none">Belanja produk</Link>
                <button type="button" onClick={logout} className="min-h-11 rounded-full border border-white/45 px-5 py-2 text-sm font-bold text-white transition hover:bg-white/10">Keluar</button>
              </div>
            </div>
          </header>

          <section aria-label="Ringkasan pesanan" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <KartuRingkasan label="Semua pesanan" angka={statistik.semua} keterangan="Seluruh pesanan akun ini" />
            <KartuRingkasan label="Perlu tindakan" angka={statistik.perlu_tindakan} keterangan="Menunggu pemeriksaan atau pembayaran" aksen="text-[#b35d09]" />
            <KartuRingkasan label="Terkonfirmasi" angka={statistik.dikonfirmasi} keterangan="Pembayaran sudah diverifikasi" aksen="text-[#267044]" />
            <KartuRingkasan label="Riwayat" angka={statistik.riwayat} keterangan="Pesanan ditolak, dibatalkan, atau kedaluwarsa" aksen="text-[#68735f]" />
          </section>

          <section className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_19rem]">
            <div className="min-w-0 space-y-5">
              <div className="flex flex-wrap items-end justify-between gap-4">
                <div>
                  <p className="text-xs font-bold tracking-[0.16em] text-[#78936a] uppercase">Aktivitas akun</p>
                  <h2 className="mt-1 text-2xl font-extrabold text-[#1e4800]">Pesanan saya</h2>
                  <p className="mt-1 text-sm text-[#68735f]">Status diperbarui otomatis setiap 30 detik saat halaman terbuka.</p>
                </div>
                <button type="button" onClick={() => void muat()} disabled={menyegarkan} className="min-h-10 rounded-full border border-[#446c31] bg-white px-4 py-2 text-sm font-bold text-[#315320] transition hover:bg-[#f1f6eb] disabled:cursor-wait disabled:opacity-60">
                  {menyegarkan ? "Memperbarui…" : "Perbarui"}
                </button>
              </div>

              <div className="flex flex-wrap gap-2" role="group" aria-label="Filter pesanan">
                {FILTER.map((opsi) => (
                  <button key={opsi.id} type="button" onClick={() => setFilter(opsi.id)} aria-pressed={filter === opsi.id} className={`min-h-10 rounded-full px-4 py-2 text-sm font-bold transition ${filter === opsi.id ? "bg-[#1e4800] text-white" : "border border-[#dce5d4] bg-white text-[#52634a] hover:bg-[#f4f7f1]"}`}>
                    {opsi.label}<span className={`ml-2 tabular-nums ${filter === opsi.id ? "text-white/75" : "text-[#84907c]"}`}>{statistik[opsi.id]}</span>
                  </button>
                ))}
              </div>

              <label className="block">
                <span className="sr-only">Cari nomor pesanan</span>
                <span className="relative block">
                  <svg className="pointer-events-none absolute top-1/2 left-4 size-5 -translate-y-1/2 text-[#819077]" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                    <circle cx="10.8" cy="10.8" r="6.8" stroke="currentColor" strokeWidth="1.8" />
                    <path d="m16 16 4.2 4.2" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                  </svg>
                  <input type="search" value={pencarian} onChange={(event) => setPencarian(event.target.value)} placeholder="Cari nomor pesanan, contoh: 123" className="min-h-12 w-full rounded-2xl border border-[#dce5d4] bg-white pr-4 pl-12 text-sm text-[#33442b] outline-none transition placeholder:text-[#9aa393] focus:border-[#446c31] focus:ring-2 focus:ring-[#446c31]/15" />
                </span>
              </label>

              {galat && (
                <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
                  <span>{galat}</span>
                  <button type="button" onClick={() => void muat()} className="rounded-full border border-red-300 px-4 py-2 font-bold hover:bg-white">Coba lagi</button>
                </div>
              )}

              {memuat ? (
                <div role="status" className="space-y-3 rounded-3xl border border-[#dce5d4] bg-white p-6 text-sm text-[#68735f]">Memuat pesanan Anda…</div>
              ) : !galat && daftarTampil.length === 0 ? (
                <div className="space-y-3 rounded-3xl border border-[#dce5d4] bg-white p-7 text-center shadow-sm sm:p-10">
                  <div className="mx-auto grid size-14 place-items-center rounded-2xl bg-[#edf4e7] text-[#4e7a37]" aria-hidden="true">
                    {pencarian ? (
                      <svg className="size-7" viewBox="0 0 24 24" fill="none">
                        <circle cx="10.8" cy="10.8" r="6.8" stroke="currentColor" strokeWidth="1.8" />
                        <path d="m16 16 4.2 4.2" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                      </svg>
                    ) : (
                      <svg className="size-7" viewBox="0 0 24 24" fill="none">
                        <path d="m3 7 9-4 9 4v10l-9 4-9-4V7Z" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" />
                        <path d="m3.5 7.2 8.5 4 8.5-4M12 11.5V21M7.5 5l9 4" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" />
                      </svg>
                    )}
                  </div>
                  <p className="text-lg font-bold text-[#34442c]">{pencarian ? "Pesanan tidak ditemukan" : filter === "semua" ? "Belum ada pesanan" : "Belum ada pesanan di kategori ini"}</p>
                  <p className="mx-auto max-w-md text-sm leading-6 text-[#68735f]">{pencarian ? "Coba periksa kembali nomor pesanan atau pilih filter lain." : "Pesanan yang Anda buat akan muncul di sini. Anda bisa mulai memilih produk kapan saja."}</p>
                  {filter === "semua" && !pencarian && <Link to="/produk" className="inline-flex min-h-11 items-center rounded-full bg-[#1e4800] px-6 py-2 font-bold text-white hover:bg-[#2a5f05]">Jelajahi produk</Link>}
                  {(filter !== "semua" || pencarian) && <button type="button" onClick={() => { setFilter("semua"); setPencarian(""); }} className="inline-flex min-h-11 items-center rounded-full border border-[#446c31] px-6 py-2 font-bold text-[#315320] hover:bg-[#f1f6eb]">Tampilkan semua pesanan</button>}
                </div>
              ) : (
                <div className="space-y-4">
                  {daftarTampil.map((item) => <KartuPesanan key={item.id} item={item} />)}
                </div>
              )}
            </div>

            <aside className="space-y-4">
              <section className="rounded-3xl border border-[#dce5d4] bg-white p-5 shadow-sm sm:p-6">
                <p className="text-xs font-bold tracking-[0.16em] text-[#78936a] uppercase">Profil akun</p>
                <h2 className="mt-1 text-xl font-extrabold text-[#1e4800]">Informasi Anda</h2>
                <div className="mt-5 space-y-4">
                  <div>
                    <p className="text-xs font-semibold text-[#819077]">Nama lengkap</p>
                    <p className="mt-1 break-words text-sm font-bold text-[#34442c]">{pelanggan?.nama || "—"}</p>
                  </div>

                  {!editProfil ? (
                    <>
                      <div>
                        <p className="text-xs font-semibold text-[#819077]">Nomor WhatsApp</p>
                        <p className="mt-1 break-words text-sm font-bold text-[#34442c]">{pelanggan?.no_telepon || "—"}</p>
                      </div>
                      <div>
                        <p className="text-xs font-semibold text-[#819077]">Alamat utama untuk pemesanan</p>
                        <p className="mt-1 break-words text-sm leading-5 text-[#34442c]">{alamatProfil || "Belum ada alamat tersimpan"}</p>
                      </div>
                      <p className="rounded-2xl bg-[#f7f9f4] p-3.5 text-xs leading-5 text-[#68735f]">Alamat ini akan dipakai otomatis saat membuat pesanan. Anda tetap bisa memilih alamat lain tanpa mengubah alamat utama.</p>
                      <button type="button" onClick={mulaiEditProfil} className="min-h-11 w-full rounded-full border border-[#446c31] px-4 py-2 text-sm font-bold text-[#315320] transition hover:bg-[#f1f6eb]">Ubah nomor dan alamat</button>
                    </>
                  ) : (
                    <form onSubmit={simpanProfil} className="space-y-4" aria-busy={menyimpanProfil}>
                      <label className="block text-xs font-semibold text-[#68735f]" htmlFor="profil-no-telepon">Nomor WhatsApp
                        <input id="profil-no-telepon" className={`${INPUT_PROFIL} mt-1.5`} type="tel" inputMode="tel" autoComplete="tel" required minLength={10} maxLength={25} value={formProfil.no_telepon} onChange={(event) => setFormProfil((f) => ({ ...f, no_telepon: event.target.value }))} disabled={menyimpanProfil} />
                      </label>

                      {formProfil.no_telepon !== pelanggan?.no_telepon && (
                        <label className="block text-xs font-semibold text-[#68735f]" htmlFor="profil-password-lama">Kata sandi saat ini untuk mengganti nomor
                          <input id="profil-password-lama" className={`${INPUT_PROFIL} mt-1.5`} type="password" autoComplete="current-password" required maxLength={72} value={formProfil.password_lama} onChange={(event) => setFormProfil((f) => ({ ...f, password_lama: event.target.value }))} disabled={menyimpanProfil} />
                        </label>
                      )}

                      <div className="border-t border-[#edf1e9] pt-4">
                        <p className="text-sm font-bold text-[#34442c]">Alamat utama</p>
                        <p className="mt-1 text-xs leading-5 text-[#7b8574]">Kosongkan semua kolom alamat bila ingin menghapus alamat tersimpan.</p>
                        <button type="button" onClick={() => setFormProfil((f) => ({ ...f, ...ALAMAT_KOSONG }))} disabled={menyimpanProfil} className="mt-2 text-xs font-bold text-[#446c31] underline underline-offset-2 disabled:opacity-60">Hapus alamat tersimpan</button>
                      </div>

                      <label className="block text-xs font-semibold text-[#68735f]" htmlFor="profil-provinsi">Provinsi
                        <select id="profil-provinsi" className={`${INPUT_PROFIL} mt-1.5`} value={formProfil.provinsi} onChange={(event) => setFormProfil((f) => ({ ...f, provinsi: event.target.value, kota: "", kecamatan: "" }))} disabled={menyimpanProfil}>
                          <option value="">Pilih provinsi</option>
                          {PROVINSI.map((provinsi) => <option key={provinsi} value={provinsi}>{provinsi}</option>)}
                        </select>
                      </label>

                      <label className="block text-xs font-semibold text-[#68735f]" htmlFor="profil-kota">Kota / Kabupaten
                        <select id="profil-kota" className={`${INPUT_PROFIL} mt-1.5`} value={formProfil.kota} onChange={(event) => setFormProfil((f) => ({ ...f, kota: event.target.value, kecamatan: "" }))} disabled={menyimpanProfil || !formProfil.provinsi}>
                          <option value="">Pilih kota / kabupaten</option>
                          {formProfil.kota && !daftarKotaProfil.includes(formProfil.kota) && <option value={formProfil.kota}>{formProfil.kota}</option>}
                          {daftarKotaProfil.map((kota) => <option key={kota} value={kota}>{kota}</option>)}
                        </select>
                      </label>

                      <label className="block text-xs font-semibold text-[#68735f]" htmlFor="profil-kecamatan">Kecamatan
                        <select id="profil-kecamatan" className={`${INPUT_PROFIL} mt-1.5`} value={formProfil.kecamatan} onChange={(event) => setFormProfil((f) => ({ ...f, kecamatan: event.target.value }))} disabled={menyimpanProfil || !formProfil.kota || daftarKecamatanProfil.length === 0}>
                          <option value="">Pilih kecamatan</option>
                          {formProfil.kecamatan && !daftarKecamatanProfil.includes(formProfil.kecamatan) && <option value={formProfil.kecamatan}>{formProfil.kecamatan}</option>}
                          {daftarKecamatanProfil.map((kecamatan) => <option key={kecamatan} value={kecamatan}>{kecamatan}</option>)}
                        </select>
                      </label>

                      <label className="block text-xs font-semibold text-[#68735f]" htmlFor="profil-kode-pos">Kode pos
                        <input id="profil-kode-pos" className={`${INPUT_PROFIL} mt-1.5`} inputMode="numeric" pattern="\d{5}" title="Kode pos terdiri dari 5 digit angka" maxLength={5} value={formProfil.kode_pos} onChange={(event) => setFormProfil((f) => ({ ...f, kode_pos: event.target.value.replace(/\D/g, "").slice(0, 5) }))} disabled={menyimpanProfil} />
                      </label>

                      <label className="block text-xs font-semibold text-[#68735f]" htmlFor="profil-nama-jalan">Nama jalan
                        <input id="profil-nama-jalan" className={`${INPUT_PROFIL} mt-1.5`} maxLength={255} value={formProfil.nama_jalan} onChange={(event) => setFormProfil((f) => ({ ...f, nama_jalan: event.target.value }))} disabled={menyimpanProfil} />
                      </label>

                      <label className="block text-xs font-semibold text-[#68735f]" htmlFor="profil-detail-alamat">Detail alamat / patokan (opsional)
                        <textarea id="profil-detail-alamat" className={`${INPUT_PROFIL} mt-1.5 min-h-20 resize-y`} maxLength={255} value={formProfil.detail_lainnya} onChange={(event) => setFormProfil((f) => ({ ...f, detail_lainnya: event.target.value }))} disabled={menyimpanProfil} />
                      </label>

                      {galatProfil && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs leading-5 text-red-800">{galatProfil}</p>}
                      <div className="grid grid-cols-2 gap-2">
                        <button type="submit" disabled={menyimpanProfil} className="min-h-11 rounded-full bg-[#1e4800] px-3 py-2 text-sm font-bold text-white transition hover:bg-[#2a5f05] disabled:cursor-wait disabled:opacity-60">{menyimpanProfil ? "Menyimpan…" : "Simpan"}</button>
                        <button type="button" disabled={menyimpanProfil} onClick={() => { setEditProfil(false); setGalatProfil(""); setFormProfil(formDariProfil(pelanggan)); }} className="min-h-11 rounded-full border border-[#dce5d4] px-3 py-2 text-sm font-bold text-[#52634a] hover:bg-[#f7f9f4] disabled:opacity-60">Batal</button>
                      </div>
                    </form>
                  )}
                  {berhasilProfil && <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs leading-5 text-emerald-800">{berhasilProfil}</p>}
                </div>
              </section>

              <section className="rounded-3xl border border-[#dce5d4] bg-[#edf4e7] p-5 sm:p-6">
                <p className="text-xs font-bold tracking-[0.16em] text-[#78936a] uppercase">Perlu bantuan?</p>
                <h2 className="mt-1 text-lg font-extrabold text-[#1e4800]">Pesanan atau pembayaran?</h2>
                <p className="mt-2 text-sm leading-6 text-[#52634a]">Buka detail pesanan untuk melihat status terbaru dan langkah yang perlu dilakukan.</p>
                <Link to="/kontak" className="mt-4 inline-flex min-h-10 items-center rounded-full border border-[#446c31] bg-white px-4 py-2 text-sm font-bold text-[#315320] hover:bg-[#f8fbf5]">Hubungi kami</Link>
              </section>
            </aside>
          </section>
        </div>
      </main>
      <Footer />
    </div>
  );
}

export default function Akun() {
  return <GerbangPelanggan><DaftarAkun /></GerbangPelanggan>;
}
