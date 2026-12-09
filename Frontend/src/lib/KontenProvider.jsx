// Penyedia konten situs publik dan tampilan sementara saat memuat. Hook & helper-nya ada di konten.js.
//
// Teks dan foto situs berasal dari database (diedit admin), bukan dari kode halaman. Supaya situs tidak kosong saat server
// atau database bermasalah, ada dua lapis cadangan:
//   1. Server: bila database tidak terbaca, /konten menjawab isi bawaan (konten_bawaan.json), id-nya negatif.
//   2. Peramban: jawaban sukses terakhir disimpan di localStorage dan dipakai bila server tidak terjangkau sama sekali.
// Halaman "Situs belum bisa dimuat" kini hanya muncul bila kedua cadangan itu tidak ada (kunjungan pertama + server mati).
import { useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api } from "./api.js";
import { KontenCtx, rapikan, ringkasProduk } from "./konten.js";
import { mulaiPollingTerlihat } from "./polling.js";

const KUNCI_CADANGAN = "rejonik_konten_cadangan";
const PESAN_DATA_TERSIMPAN =
  "Koneksi ke server sedang bermasalah. Yang tampil adalah data terakhir yang tersimpan di perangkat ini, jadi harga dan stok mungkin belum terbaru.";
const PESAN_PRODUK_GAGAL = "Daftar produk sementara belum bisa dimuat. Silakan coba lagi sebentar lagi.";

function bacaCadangan() {
  try {
    const d = JSON.parse(localStorage.getItem(KUNCI_CADANGAN) || "null");
    return d && Array.isArray(d.konten) && d.konten.length ? d : null;
  } catch {
    return null;
  }
}

function simpanCadangan(konten, produk) {
  try {
    localStorage.setItem(KUNCI_CADANGAN, JSON.stringify({ konten, produk, waktu: Date.now() }));
  } catch {
    /* penyimpanan penuh atau diblokir (mode privat): abaikan */
  }
}

export function KontenProvider({ children }) {
  const [state, setState] = useState({ status: "memuat", konten: [], produk: [], galat: "", peringatan: "" });
  const [percobaan, setPercobaan] = useState(0);

  useEffect(() => {
    let batal = false;
    (async () => {
      try {
        // Produk boleh gagal tanpa merusak halaman (kartu produk saja yang kosong); konten tidak.
        let produkGagal = false;
        const [konten, produkBaru] = await Promise.all([
          api("/konten"),
          api("/produk").catch(() => {
            produkGagal = true;
            return [];
          }),
        ]);
        if (batal) return;
        const bawaan = konten.some((k) => k.id < 0); // isi bawaan dari server: database sedang bermasalah
        const lama = produkGagal || bawaan ? bacaCadangan() : null;
        const produk = produkGagal && lama?.produk?.length ? lama.produk : produkBaru;
        if (!produkGagal && !bawaan) simpanCadangan(konten, produk); // isi bawaan tidak boleh menimpa hasil edit admin terakhir
        const peringatan = produkGagal || bawaan ? (lama ? PESAN_DATA_TERSIMPAN : produkGagal ? PESAN_PRODUK_GAGAL : "") : "";
        setState({ status: "siap", konten: bawaan && lama ? lama.konten : konten, produk, galat: "", peringatan });
      } catch (e) {
        if (batal) return;
        const lama = bacaCadangan();
        if (lama) setState({ status: "siap", konten: lama.konten, produk: lama.produk ?? [], galat: "", peringatan: PESAN_DATA_TERSIMPAN });
        else setState({ status: "galat", konten: [], produk: [], galat: e.message, peringatan: "" });
      }
    })();
    return () => {
      batal = true;
    };
  }, [percobaan]);

  // Katalog memakai varian dengan harga terendah yang masih memiliki stok. Perbarui produk berkala agar
  // perubahan harga, penambahan varian, atau stok habis tercermin tanpa pengunjung harus memuat ulang halaman.
  useEffect(() => {
    let batal = false;
    const perbaruiProduk = async () => {
      try {
        const produk = await api("/produk");
        if (batal || !Array.isArray(produk)) return;
        setState((s) => {
          // Polling produk tidak boleh menimpa cadangan konten sebelum konten awal selesai dimuat.
          if (s.konten.length) simpanCadangan(s.konten, produk);
          return { ...s, produk };
        });
      } catch {
        // Pertahankan data terakhir; kegagalan polling sesaat tidak perlu mengosongkan kartu katalog.
      }
    };
    const hentikanPolling = mulaiPollingTerlihat(perbaruiProduk, 60_000, { jalankanSaatMulai: false });
    return () => {
      batal = true;
      hentikanPolling();
    };
  }, []);

  const muatUlang = useCallback(() => {
    setState((s) => ({ ...s, status: "memuat" }));
    setPercobaan((n) => n + 1);
  }, []);

  const nilai = useMemo(() => {
    const peta = new Map();
    for (const k of state.konten) {
      const kunci = `${k.halaman}/${k.bagian}`;
      if (!peta.has(kunci)) peta.set(kunci, []);
      peta.get(kunci).push(rapikan(k));
    }
    return { status: state.status, galat: state.galat, peringatan: state.peringatan, peta, produk: state.produk.map(ringkasProduk), muatUlang };
  }, [state, muatUlang]);

  // Judul tab dan ikon tab ikut isi "Umum > Identitas situs".
  const situs = nilai.peta.get("umum/situs")?.[0];
  useEffect(() => {
    if (!situs) return;
    if (situs.judul) document.title = situs.judul;
    if (situs.gambar2_url) {
      let ikon = document.querySelector('link[rel="icon"]');
      if (!ikon) {
        ikon = document.createElement("link");
        ikon.rel = "icon";
        document.head.appendChild(ikon);
      }
      ikon.href = situs.gambar2_url;
    }
  }, [situs]);

  return <KontenCtx.Provider value={nilai}>{children}</KontenCtx.Provider>;
}

// Tampilan sementara selagi konten dimuat / bila backend tidak bisa dihubungi dan tidak ada cadangan.
export function GerbangKonten({ children }) {
  const { status, galat, peringatan, muatUlang } = useContext(KontenCtx);
  if (status === "siap") {
    return (
      <>
        {children}
        {peringatan && (
          <div
            role="status"
            className="fixed inset-x-0 bottom-0 z-[100] flex flex-wrap items-center justify-center gap-x-4 gap-y-1 border-t border-amber-300 bg-amber-50 px-4 py-2 text-center text-sm font-medium text-amber-900"
          >
            <span>{peringatan}</span>
            <button type="button" onClick={muatUlang} className="cursor-pointer font-bold underline underline-offset-4">
              Coba lagi
            </button>
          </div>
        )}
      </>
    );
  }
  if (status === "galat") {
    return (
      <div className="flex min-h-screen min-h-dvh flex-col items-center justify-center gap-4 bg-[#FFF9E3] px-6 text-center">
        <h1 className="text-2xl font-extrabold text-[#1B5200]">Situs belum bisa dimuat</h1>
        <p className="max-w-md text-sm text-slate-600">{galat || "Tidak bisa terhubung ke server."}</p>
        <button type="button" onClick={muatUlang} className="cursor-pointer rounded-full bg-[#4AAB00] px-6 py-2 font-bold text-white hover:bg-[#1B5200]">
          Coba lagi
        </button>
      </div>
    );
  }
  return (
    <div className="flex min-h-screen min-h-dvh items-center justify-center bg-[#FFF9E3]" role="status" aria-label="Memuat">
      <div className="h-10 w-10 animate-spin rounded-full border-4 border-[#4AAB00]/30 border-t-[#4AAB00]" />
    </div>
  );
}
