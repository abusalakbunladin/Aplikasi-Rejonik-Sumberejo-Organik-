import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import Navbar from "./components/navbar.jsx";
import Footer from "./components/footer.jsx";
import { api } from "../lib/api.js";
import { headerCaptcha } from "../lib/captcha.js";
import { ambilKonfigurasi } from "../lib/konfigurasi.js";
import "./pemesanan/pemesanan.css";
import { JudulHalaman } from "./pemesanan/ui.jsx";
import LangkahProduk from "./pemesanan/LangkahProduk.jsx";
import LangkahData from "./pemesanan/LangkahData.jsx";
import LangkahKonfirmasi from "./pemesanan/LangkahKonfirmasi.jsx";
import LangkahSelesai from "./pemesanan/LangkahSelesai.jsx";
import { FORM_KOSONG, MAKS_JUMLAH, bacaTersimpan, bacaTokenPesanan, formDariOrder, hapusPesanan, idPesananValid, nomorPesanan, simpanPesanan, tandaiTab, tokenDariHash } from "./pemesanan/util.js";
import { gulirKeAtas } from "../lib/gulir.js";
import { mulaiPollingTerlihat } from "../lib/polling.js";
import HeaderNomorPesanan from "./pemesanan/HeaderNomorPesanan.jsx";
import { usePelanggan } from "../lib/usePelanggan.js";

// Pesanan ditampilkan dari akun yang sedang masuk. Pesanan lama masih dapat dibuka memakai token rahasia yang tersimpan.
async function lacak({ id, token }) {
  try {
    return await api(`/order/saya/${id}`);
  } catch (error) {
    if (error.status === 404 && token) return api(`/order/lacak/${id}`, { headers: { "X-Token-Lacak": token } });
    throw error;
  }
}

async function batalkanLacak({ id, token }) {
  try {
    return await api(`/order/saya/${id}/batal`, { method: "POST" });
  } catch (error) {
    if (error.status === 404 && token) return api(`/order/lacak/${id}/batal`, { method: "POST", headers: { "X-Token-Lacak": token } });
    throw error;
  }
}

const KOLOM_ALAMAT_PROFIL = ["provinsi", "kota", "kecamatan", "kode_pos", "nama_jalan", "detail"];
const ALAMAT_ALTERNATIF_KOSONG = Object.freeze({
  provinsi: "",
  kota: "",
  kecamatan: "",
  kode_pos: "",
  nama_jalan: "",
  detail: "",
});

function punyaAlamatTersimpan(pelanggan) {
  return Boolean(pelanggan?.provinsi && pelanggan?.kota && pelanggan?.kecamatan && pelanggan?.kode_pos && pelanggan?.nama_jalan);
}

function alamatDariProfil(pelanggan) {
  return {
    provinsi: pelanggan?.provinsi || "",
    kota: pelanggan?.kota || "",
    kecamatan: pelanggan?.kecamatan || "",
    kode_pos: pelanggan?.kode_pos || "",
    nama_jalan: pelanggan?.nama_jalan || "",
    detail: pelanggan?.detail_lainnya || "",
  };
}

function formAwalPelanggan(pelanggan) {
  return {
    ...FORM_KOSONG,
    nama: pelanggan?.nama || "",
    telp: pelanggan?.no_telepon || "",
    ...alamatDariProfil(pelanggan),
  };
}

// Halaman /pesan. Desain mengikuti Figma "Aplikasi-Rejonik" (4 langkah).
// Prinsip: backend adalah satu-satunya sumber kebenaran untuk harga, stok, total, ongkir, dan status.
// Frontend hanya mengirim produk_varian_id + jumlah, lalu menampilkan apa yang dikembalikan backend.
export default function Pesan() {
  const { pelanggan } = usePelanggan();
  const { id: idParam } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const idRuteValid = idParam === undefined ? null : idPesananValid(idParam);
  const idRute = idRuteValid ? Number(idParam) : null;
  const [produk, setProduk] = useState([]);
  const [memuat, setMemuat] = useState(true);
  const [galatProduk, setGalatProduk] = useState("");
  const [metode, setMetode] = useState("kirim");
  const [cart, setCart] = useState([]); // [{ id: produk_varian_id, qty }] urut sesuai waktu ditambahkan
  const [form, setForm] = useState(() => formAwalPelanggan(pelanggan));
  const [pakaiAlamatTersimpan, setPakaiAlamatTersimpan] = useState(() => punyaAlamatTersimpan(pelanggan));
  const [alamatManual, setAlamatManual] = useState(ALAMAT_ALTERNATIF_KOSONG);
  const [order, setOrder] = useState(null);
  const [langkah, setLangkah] = useState(1);
  const [memulihkan, setMemulihkan] = useState(true);
  const [tidakBisaDibuka, setTidakBisaDibuka] = useState(false);
  const [galatBuka, setGalatBuka] = useState("");
  const [busy, setBusy] = useState(false);
  const [galat, setGalat] = useState("");
  const [tokenLacak, setTokenLacak] = useState(null);
  const [setuju, setSetuju] = useState(false);
  const [konfig, setKonfig] = useState(null); // null berarti belum ada status CAPTCHA yang terkonfirmasi dari server
  const [galatKonfig, setGalatKonfig] = useState("");
  const sedangLacakRef = useRef(false);
  const sedangBatalkanRef = useRef(false);
  const terpasangLacakRef = useRef(false);
  const urutanLacakRef = useRef(0);
  const [dataCaptcha, setDataCaptcha] = useState({ id: null, jawaban: "" });
  const [resetCaptcha, setResetCaptcha] = useState(0);

  const captchaAktif = konfig?.captcha_aktif === true;
  // Begitu admin mengonfirmasi pesanan, langsung tampil konfirmasi akhir (langkah 3), tanpa tombol "Lanjut" tambahan.
  const alamatDikonfirmasi = order?.status_konfirmasi === "dikonfirmasi";
  const pembayaranDikonfirmasi = order?.status_pembayaran === "dikonfirmasi";
  const langkahAktif = langkah === 2 && alamatDikonfirmasi ? (pembayaranDikonfirmasi ? 4 : 3) : langkah;
  const tampil = langkahAktif >= 3 && !alamatDikonfirmasi ? (order ? 2 : 1) : langkahAktif;

  const muatProduk = useCallback(async () => {
    try {
      const data = await api("/produk");
      setProduk(data);
      setGalatProduk("");
      // Stok bisa berubah sejak halaman dibuka: samakan keranjang dengan stok terbaru.
      // (Yang menentukan tetap backend saat pesanan dikirim.)
      const stok = Object.fromEntries(data.flatMap((p) => p.varian.map((v) => [v.id, v.stok])));
      setCart((c) => c.map((x) => ({ ...x, qty: Math.min(x.qty, stok[x.id] ?? 0) })).filter((x) => x.qty > 0));
    } catch (e) {
      setGalatProduk(e.message);
    } finally {
      setMemuat(false);
    }
  }, []);

  const muatKonfigurasi = useCallback(async (paksa = false) => {
    setGalatKonfig("");
    setKonfig(null);
    try {
      const data = await ambilKonfigurasi({ muatUlang: paksa });
      setKonfig(data);
    } catch (e) {
      setKonfig(null);
      setGalatKonfig(e.message || "Konfigurasi keamanan tidak dapat dimuat. Muat ulang untuk mencoba lagi.");
    }
  }, []);

  // Formulir baru memuat katalog dan konfigurasi. Rute pelacakan memeriksa kepemilikan akun di server.
  useEffect(() => {
    if (idParam !== undefined) return undefined;
    let aktif = true;
    void Promise.resolve().then(() => {
      if (!aktif) return;
      void muatProduk();
      void muatKonfigurasi();
    });
    return () => {
      aktif = false;
    };
  }, [idParam, muatProduk, muatKonfigurasi]);

  // URL menjadi sumber kebenaran. /pesan memulihkan pesanan tertunda; /pesan/:id memeriksa kepemilikan akun pelanggan.
  useEffect(() => {
    let aktif = true;
    void Promise.resolve().then(() => {
      if (!aktif) return;
      setMemulihkan(true);
      setTidakBisaDibuka(false);
      setGalatBuka("");
      setOrder(null);
      setTokenLacak(null);

      if (idParam === undefined) {
        const pesanDihapus = Boolean(location.state?.pesananDihapus);
        if (pesanDihapus) setGalat("Pesanan ini sudah dihapus admin. Silakan buat pesanan baru.");
        else if (!location.state?.mulaiBaru) setGalat("");
        setLangkah(1);

        if (!location.state?.mulaiBaru) {
          const tersimpan = bacaTersimpan();
          if (tersimpan) {
            navigate(`/pesan/${tersimpan.id}`, { replace: true });
            return;
          }
        }

        setMemulihkan(false);
        return;
      }

      if (!idRuteValid) {
        if (window.location.hash.startsWith("#t=")) {
          // Jangan tinggalkan kredensial fragment pada alamat yang ID-nya tidak valid.
          window.history.replaceState(window.history.state, "", `${window.location.pathname}${window.location.search}`);
        }
        setTidakBisaDibuka(true);
        setMemulihkan(false);
        return;
      }

      const tokenHash = tokenDariHash(window.location.hash);
      if (window.location.hash.startsWith("#t=")) {
        // Fragment tidak dikirim ke server; hapus dari bilah alamat segera setelah dibaca.
        window.history.replaceState(window.history.state, "", `${window.location.pathname}${window.location.search}`);
      }
      if (tokenHash) simpanPesanan({ id: idRute, token: tokenHash });
      const token = tokenHash || bacaTokenPesanan(idRute);

      void (async () => {
        try {
          const data = await lacak({ id: idRute, token });
          if (!aktif) return;
          setOrder(data);
          setMetode(data.metode);
          setForm(formDariOrder(data));
          setLangkah(data.status_pembayaran === "dikonfirmasi" ? 4 : data.status_konfirmasi === "dikonfirmasi" ? 3 : 2);
          setTokenLacak(token);
          if (token) {
            tandaiTab(data.id, token);
            simpanPesanan({ id: data.id, token, akhir: data.status_pembayaran === "dikonfirmasi" });
          }
          await muatProduk();
        } catch (e) {
          if (!aktif) return;
          if (e.status === 404) setTidakBisaDibuka(true);
          else setGalatBuka("Pesanan belum dapat dimuat. Periksa koneksi internet lalu coba lagi.");
        } finally {
          if (aktif) setMemulihkan(false);
        }
      })();
    });

    return () => {
      aktif = false;
    };
  }, [idParam, idRute, idRuteValid, location.key, location.state, navigate, muatProduk]);

  // Tandai pesanan selesai di localStorage agar tidak otomatis ikut terbuka di tab baru.
  // sessionStorage tetap menyimpan token per tab, jadi alamat /pesan/:id masih dapat dimuat ulang.
  const idOrderAktif = order?.id;
  const statusPembayaranAktif = order?.status_pembayaran;
  useEffect(() => {
    if (!idOrderAktif || !tokenLacak) return;
    simpanPesanan({ id: idOrderAktif, token: tokenLacak, akhir: statusPembayaranAktif === "dikonfirmasi" });
  }, [idOrderAktif, statusPembayaranAktif, tokenLacak]);

  // Halaman yang memuat data pribadi pesanan tidak boleh masuk indeks mesin pencari.
  useEffect(() => {
    if (idParam === undefined) return undefined;
    let meta = document.querySelector('meta[name="robots"]');
    const dibuatBaru = !meta;
    const isiSebelumnya = meta?.getAttribute("content") ?? null;
    if (!meta) {
      meta = document.createElement("meta");
      meta.setAttribute("name", "robots");
      document.head.appendChild(meta);
    }
    meta.setAttribute("content", "noindex,nofollow");
    return () => {
      if (dibuatBaru) meta?.remove();
      else if (isiSebelumnya === null) meta?.removeAttribute("content");
      else meta?.setAttribute("content", isiSebelumnya);
    };
  }, [idParam]);

  const segarkan = useCallback(async () => {
    if (!order || document.visibilityState === "hidden" || sedangLacakRef.current || sedangBatalkanRef.current) return;
    sedangLacakRef.current = true;
    const urutan = ++urutanLacakRef.current;
    try {
      const terbaru = await lacak({ id: order.id, token: tokenLacak });
      if (urutan !== urutanLacakRef.current || !terpasangLacakRef.current) return;
      setOrder(terbaru);
      if (terbaru.status_pembayaran === "dikonfirmasi") setLangkah(4);
      else if (terbaru.status_konfirmasi === "dikonfirmasi") setLangkah(3);
      setGalat("");
    } catch (e) {
      if (urutan !== urutanLacakRef.current || !terpasangLacakRef.current) return;
      if (e.status === 404) {
        // Pesanan dihapus admin selagi pembeli menunggu: mulai dari awal, bukan galat yang berulang tiap 8 detik.
        hapusPesanan(order.id);
        setOrder(null);
        setTokenLacak(null);
        setSetuju(false);
        setLangkah(1);
        muatProduk();
        navigate("/pesan", { replace: true, state: { mulaiBaru: true, pesananDihapus: true } });
        return;
      }
      setGalat(e.message);
    } finally {
      sedangLacakRef.current = false;
    }
  }, [order, tokenLacak, muatProduk, navigate]);

  // Periksa dua tahap verifikasi: alamat pada langkah 2, pembayaran pada langkah 3.
  useEffect(() => {
    if (!order || (tampil === 2 && order.status_konfirmasi !== "menunggu") ||
        (tampil === 3 && order.status_pembayaran !== "menunggu")) return undefined;
    if (tampil !== 2 && tampil !== 3) return undefined;
    terpasangLacakRef.current = true;
    const hentikanPolling = mulaiPollingTerlihat(segarkan, 8000, { jalankanSaatMulai: false });
    return () => {
      terpasangLacakRef.current = false;
      urutanLacakRef.current += 1;
      hentikanPolling();
    };
  }, [tampil, order, segarkan]);

  useEffect(() => {
    gulirKeAtas();
  }, [tampil]);

  const varianMap = useMemo(
    () => Object.fromEntries(produk.flatMap((p) => p.varian.map((v) => [v.id, { ...v, nama: p.nama }]))),
    [produk],
  );
  const baris = useMemo(() => {
    const dasar = order
      ? order.items.map((i) => ({ id: i.produk_varian_id, qty: i.jumlah, harga: i.harga_saat_itu }))
      : cart.map((c) => ({ id: c.id, qty: c.qty, harga: varianMap[c.id]?.harga ?? 0 }));
    return dasar.map((b) => ({ ...b, nama: varianMap[b.id]?.nama ?? "Produk", berat: varianMap[b.id]?.berat ?? 0 }));
  }, [order, cart, varianMap]);
  const subtotal = baris.reduce((s, b) => s + b.qty * b.harga, 0);

  const tambah = (id, perubahan) => {
    const stok = Number(varianMap[id]?.stok ?? 0);
    const batas = Math.max(0, Math.min(stok, MAKS_JUMLAH));
    const delta = Math.trunc(Number(perubahan) || 0);
    setCart((sebelumnya) => {
      const item = sebelumnya.find((baris) => baris.id === id);
      if (!item) {
        const qty = Math.min(batas, Math.max(0, delta));
        return qty > 0 ? [...sebelumnya, { id, qty }] : sebelumnya;
      }
      const qty = Math.max(0, Math.min(batas, item.qty + delta));
      if (qty === 0) return sebelumnya.filter((baris) => baris.id !== id);
      return sebelumnya.map((baris) => baris.id === id ? { ...baris, qty } : baris);
    });
  };
  const hapus = (id) => setCart((c) => c.filter((x) => x.id !== id));
  const ubahForm = (k, v) => {
    setForm((f) => ({ ...f, [k]: v }));
    if (!pakaiAlamatTersimpan && KOLOM_ALAMAT_PROFIL.includes(k)) {
      setAlamatManual((f) => ({ ...f, [k]: v }));
    }
  };

  const pilihAlamatTersimpan = (gunakan) => {
    if (!punyaAlamatTersimpan(pelanggan)) return;
    setPakaiAlamatTersimpan(gunakan);
    setForm((f) => ({
      ...f,
      ...(gunakan
        ? alamatDariProfil(pelanggan)
        : alamatManual),
    }));
  };

  const siapkanFormPesananBaru = () => {
    const tersedia = punyaAlamatTersimpan(pelanggan);
    setPakaiAlamatTersimpan(tersedia);
    setAlamatManual(ALAMAT_ALTERNATIF_KOSONG);
    setForm(formAwalPelanggan(pelanggan));
  };

  const kirimPesanan = async () => {
    if (busy || order) return; // cegah pesanan ganda (stok akan terpesan dua kali)
    if (captchaAktif && (!dataCaptcha.id || !dataCaptcha.jawaban)) {
      setGalat("Selesaikan soal CAPTCHA terlebih dahulu.");
      return;
    }
    setBusy(true);
    setGalat("");
    const detail = form.detail.trim();
    const body = {
      nama_pembeli: form.nama,
      no_telepon: form.telp,
      metode,
      items: cart.map((c) => ({ produk_varian_id: c.id, jumlah: c.qty })),
    };
    if (metode === "kirim") {
      Object.assign(body, {
        provinsi: form.provinsi,
        kota: form.kota,
        kecamatan: form.kecamatan,
        kode_pos: form.kode_pos,
        nama_jalan: form.nama_jalan,
        detail_lainnya: detail || null,
      });
    } else if (detail) {
      body.detail_lainnya = detail;
    }
    try {
      const o = await api("/order", {
        method: "POST",
        body,
        headers: captchaAktif ? headerCaptcha(dataCaptcha) : undefined,
      });
      simpanPesanan({ id: o.id, token: o.token_lacak });
      setTokenLacak(o.token_lacak);
      setOrder(o);
      setSetuju(false);
      navigate(`/pesan/${o.id}`, { replace: true });
      if (o.wa_link) window.open(o.wa_link, "_blank", "noopener,noreferrer");
    } catch (x) {
      setGalat(x.message);
      if (x.status === 400) muatProduk(); // biasanya stok berubah: ambil data terbaru
    } finally {
      setBusy(false);
      if (captchaAktif) {
        // Setiap percobaan membakar nonce, berhasil maupun gagal; kosongkan jawaban dan minta soal baru.
        setDataCaptcha({ id: null, jawaban: "" });
        setResetCaptcha((n) => n + 1);
      }
    }
  };

  // WhatsApp hanya menjadi kanal komunikasi. Status pembayaran dan halaman Selesai menunggu verifikasi admin.
  const konfirmasiAkhir = () => {
    simpanPesanan({ id: order.id, token: tokenLacak });
    if (order.wa_link) {
      const jendela = window.open(order.wa_link, "_blank");
      if (jendela) jendela.opener = null;
      else window.location.assign(order.wa_link);
    }
  };
  // Pembeli membatalkan pesanannya sendiri selagi masih menunggu admin; stok yang ditahan dikembalikan oleh server.
  const batalkan = async () => {
    urutanLacakRef.current += 1;
    sedangBatalkanRef.current = true;
    let perluSegarkan = false;
    try {
      setOrder(await batalkanLacak({ id: order.id, token: tokenLacak }));
      setGalat("");
    } catch (e) {
      setGalat(e.message);
      perluSegarkan = true; // status bisa saja sudah berubah (mis. admin baru mengonfirmasi)
    } finally {
      sedangBatalkanRef.current = false;
    }
    if (perluSegarkan) void segarkan();
  };
  // Mulai pesanan baru. Catatan di browser dihapus hanya bila masih milik pesanan di tab ini (lihat hapusPesanan),
  // supaya tab usang tidak menghapus pesanan yang baru dibuat di tab lain.
  const ulang = () => {
    if (order?.id) hapusPesanan(order.id);
    setOrder(null);
    setCart([]);
    siapkanFormPesananBaru();
    setTokenLacak(null);
    setSetuju(false);
    setGalat("");
    setGalatBuka("");
    setTidakBisaDibuka(false);
    setLangkah(1);
    navigate("/pesan", { replace: true, state: { mulaiBaru: true } });
  };

  const buatBaruDariAlamat = () => {
    if (idRuteValid) hapusPesanan(idRute);
    setOrder(null);
    setTokenLacak(null);
    setGalat("");
    setGalatBuka("");
    setTidakBisaDibuka(false);
    setCart([]);
    siapkanFormPesananBaru();
    setSetuju(false);
    setLangkah(1);
    navigate("/pesan", { replace: true, state: { mulaiBaru: true } });
  };

  const nilai = order ? formDariOrder(order) : form;

  return (
    <div className="app">
      <Navbar />
      <section className="pesan-root min-h-screen min-h-dvh bg-linear-to-b from-[#f2f5f0] to-[#f6f7eb] pt-28 pb-20 sm:pt-32">
        <div className="mx-auto w-full max-w-[1652px] space-y-8 px-4 sm:px-8 lg:space-y-10 xl:px-[5%]">
          {tidakBisaDibuka ? (
            <div className="mx-auto max-w-2xl space-y-5 rounded-[28px] border border-[#d8e0d0] bg-white p-6 text-center shadow-sm sm:p-10">
              <h1 className="text-2xl font-semibold text-[#1e4800] sm:text-3xl">Pesanan tidak bisa dibuka</h1>
              <p className="text-base leading-7 text-[#59644f]">
                {idRuteValid ? `Pesanan ${nomorPesanan(idRute)}` : "Pesanan ini"} hanya bisa dibuka dari perangkat yang membuatnya atau dengan tautan lacak lengkap. Hubungi kami lewat WhatsApp dan sebutkan nomor pesanan.
              </p>
              <button type="button" onClick={buatBaruDariAlamat} className="min-h-12 rounded-full bg-[#1e4800] px-7 py-3 font-bold text-white transition hover:bg-[#2a5f05] active:bg-[#163700] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#1e4800]">
                Buat pesanan baru
              </button>
            </div>
          ) : galatBuka ? (
            <div className="mx-auto max-w-2xl space-y-4 rounded-[28px] border border-amber-200 bg-white p-6 text-center sm:p-10">
              <h1 className="text-2xl font-semibold text-[#1e4800]">Pesanan belum dapat dimuat</h1>
              <p role="alert" className="text-base leading-7 text-[#59644f]">{galatBuka}</p>
              <button type="button" onClick={() => window.location.reload()} className="min-h-12 rounded-full bg-[#1e4800] px-7 py-3 font-bold text-white">Coba lagi</button>
            </div>
          ) : idParam === undefined && galatKonfig ? (
            <div className="mx-auto max-w-2xl space-y-4 rounded-[28px] border border-red-200 bg-white p-6 text-center shadow-sm sm:p-10">
              <h1 className="text-2xl font-semibold text-[#1e4800] sm:text-3xl">Pengaturan keamanan belum dapat dimuat</h1>
              <p role="alert" className="text-base leading-7 text-[#59644f]">{galatKonfig}</p>
              <button type="button" onClick={() => void muatKonfigurasi(true)} className="min-h-12 rounded-full bg-[#1e4800] px-7 py-3 font-bold text-white">Muat ulang</button>
            </div>
          ) : memulihkan || (idParam === undefined && konfig === null) ? (
            <p role="status" className="py-24 text-center font-medium text-[#6b5b50]">
              {memulihkan ? "Memuat pesananmu…" : "Menyiapkan halaman pemesanan…"}
            </p>
          ) : (
            <>
              <JudulHalaman langkah={tampil} metode={metode} />
              {order && tampil >= 2 && <HeaderNomorPesanan id={order.id} token={tokenLacak} />}
              {tampil === 1 && (
                <LangkahProduk
                  produk={produk}
                  memuat={memuat}
                  galat={galat || galatProduk}
                  onMuatUlang={muatProduk}
                  varianMap={varianMap}
                  cart={cart}
                  onTambah={tambah}
                  onHapus={hapus}
                  metode={metode}
                  onMetode={setMetode}
                  onLanjut={() => setLangkah(2)}
                />
              )}
              {tampil === 2 && (
                <LangkahData
                  metode={metode}
                  nilai={nilai}
                  onUbah={ubahForm}
                  adaAlamatTersimpan={punyaAlamatTersimpan(pelanggan)}
                  pakaiAlamatTersimpan={pakaiAlamatTersimpan}
                  onPilihAlamatTersimpan={pilihAlamatTersimpan}
                  order={order}
                  subtotal={subtotal}
                  busy={busy}
                  galat={galat}
                  onKembali={() => setLangkah(1)}
                  onKirim={kirimPesanan}
                  onBaru={ulang}
                  onCek={segarkan}
                  onBatal={batalkan}
                  captcha={{ aktif: captchaAktif, ...dataCaptcha, onChange: setDataCaptcha, resetKey: resetCaptcha }}
                />
              )}
              {tampil === 3 && (
                <LangkahKonfirmasi
                  order={order}
                  baris={baris}
                  setuju={setuju}
                  onSetuju={setSetuju}
                  onKonfirmasi={konfirmasiAkhir}
                  onBaru={ulang}
                />
              )}
              {tampil === 4 && order && <LangkahSelesai order={order} onBaru={ulang} />}
            </>
          )}
        </div>
      </section>
      <Footer />
    </div>
  );
}
