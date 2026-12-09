import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import TabPenjualan from "../components/laporanPenjualan.jsx";
import TabStok, { BarisStatusStok } from "../components/laporanStok.jsx";
import TabBulanan from "../components/laporanBulanan.jsx";
import TabPembatalan from "../components/laporanPembatalan.jsx";
import { Button, Penanda } from "../components/ui.jsx";
import { TAB_LAPORAN, bacaFilterHalaman, susunQuery } from "../laporanUtil.js";
import { bacaStatusStok } from "../stokUtil.js";
import useLaporanPenjualan from "../useLaporanPenjualan.js";
import useLaporanStok from "../useLaporanStok.js";
import useLaporanBulanan from "../useLaporanBulanan.js";
import useLaporanPembatalan from "../useLaporanPembatalan.js";
import { cx, jamWib } from "../utils.js";
import * as api from "../api.js";

// Daftar tab sesuai pola WAI-ARIA: hanya tab aktif yang masuk urutan Tab; panah kiri/kanan, Home, End memindahkan FOKUS,
// dan Enter/Spasi mengaktifkan (aktivasi manual, supaya tiap tekan panah tidak menambah riwayat peramban).
function DaftarTab({ aktif, onPilih }) {
  const refs = useRef({});

  function tekan(e, indeks) {
    const n = TAB_LAPORAN.length;
    const tujuan = { ArrowRight: (indeks + 1) % n, ArrowLeft: (indeks - 1 + n) % n, Home: 0, End: n - 1 }[e.key];
    if (tujuan === undefined) return;
    e.preventDefault();
    refs.current[TAB_LAPORAN[tujuan][0]]?.focus({ preventScroll: true });
  }

  return (
    <div role="tablist" aria-label="Jenis laporan" className="flex gap-1 border-b border-quaternary/20">
      {TAB_LAPORAN.map(([nama, label], indeks) => {
        const terpilih = aktif === nama;
        return (
          <button
            key={nama}
            ref={(el) => {
              refs.current[nama] = el;
            }}
            id={`tab-laporan-${nama}`}
            role="tab"
            type="button"
            aria-selected={terpilih}
            aria-controls={`panel-laporan-${nama}`}
            tabIndex={terpilih ? 0 : -1}
            onClick={() => onPilih(nama)}
            onKeyDown={(e) => tekan(e, indeks)}
            className={cx(
              "-mb-px cursor-pointer border-b-2 px-4 py-2 text-sm font-semibold",
              terpilih
                ? "border-primary text-primary"
                : "border-transparent text-quaternary hover:border-quaternary/30 hover:text-accentThrd",
            )}
          >
            {label}
          </button>
        );
      })}
    </div>
  );
}

// Baris status di atas tab: kapan angka dihitung server (WIB), tombol muat ulang, dan label kejujuran.
function BarisStatus({ data }) {
  const { ringkasan: r, memuat, galat, muatUlang, dapatDimuat } = data;
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2 text-sm text-quaternary">
      <span aria-live="polite">
        {memuat ? "Memuat…" : r ? `Diperbarui ${jamWib(r.diperbarui_pada)}` : galat ? "Gagal memuat" : "Belum dimuat"}
      </span>
      <Button type="button" variant="ghost" onClick={muatUlang} disabled={memuat || !dapatDimuat} className="px-3 py-1">
        Muat ulang
      </Button>
      {!memuat && r?.perkiraan && (
        <Penanda
          className="bg-amber-100 text-amber-700"
          penjelasan="Pesanan lama diisi ulang saat pembaruan sistem; tanggal bayarnya memakai tanggal pesan."
        >
          Perkiraan
        </Penanda>
      )}
      {!memuat && r?.berjalan && (
        <Penanda className="bg-sky-100 text-sky-700" penjelasan="Periode ini belum selesai, jadi angkanya masih bisa berubah.">
          Berjalan
        </Penanda>
      )}
    </div>
  );
}

function tanggalRingkasWib(iso) {
  if (!iso) return "";
  const [tahun, bulan, hari] = String(iso).slice(0, 10).split("-").map(Number);
  const namaBulan = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];
  if (!tahun || !bulan || !hari) return String(iso).slice(0, 10);
  return `${hari} ${namaBulan[bulan - 1]} ${tahun}`;
}

function LencanaPemeriksaan() {
  const [data, setData] = useState(null);
  const [galat, setGalat] = useState("");
  const [memuat, setMemuat] = useState(true);
  const [buka, setBuka] = useState(false);

  const muat = useCallback(async () => {
    setMemuat(true);
    setGalat("");
    try {
      setData(await api.getLaporanPemeriksaan());
    } catch (e) {
      setGalat(e?.message || "Pemeriksaan belum dapat dimuat.");
    } finally {
      setMemuat(false);
    }
  }, []);

  useEffect(() => {
    void Promise.resolve().then(muat);
  }, [muat]);

  let label = "Memuat pemeriksaan…";
  let kelas = "border border-quaternary/20 bg-tertiary/10 text-quaternary";
  if (!memuat && galat) label = "Pemeriksaan tidak tersedia";
  else if (!memuat && data?.status === "belum_diperiksa") label = "Belum ada pemeriksaan harian";
  else if (!memuat && data) {
    const tanggal = tanggalRingkasWib(data.tanggal_wib);
    const jam = jamWib(data.diperiksa_pada);
    if (data.status === "temuan") {
      label = `${data.jumlah_temuan} temuan — lihat`;
      kelas = "border border-red-300 bg-red-50 text-red-800";
    } else {
      const tambahan = data.jumlah_dilewati ? ` · ${data.jumlah_dilewati} dilewati` : "";
      label = `Buku konsisten per ${tanggal}, ${jam}${tambahan}`;
      kelas = data.jumlah_dilewati
        ? "border border-amber-300 bg-amber-50 text-amber-800"
        : "border border-emerald-300 bg-emerald-50 text-emerald-800";
    }
  }

  return (
    <div className="relative flex flex-col items-start gap-2">
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => setBuka((v) => !v)}
          disabled={memuat || !data}
          aria-expanded={buka}
          className={cx("rounded-full border px-3 py-1.5 text-xs font-semibold disabled:opacity-70", kelas)}
          title={galat || (data?.pemeriksaan || []).map((x) => `${x.nama_cek}: ${x.status} — ${x.detail}`).join("\n")}
        >
          {label}
        </button>
        <button type="button" onClick={muat} disabled={memuat} className="text-xs font-medium text-primary hover:underline disabled:opacity-50">
          Perbarui
        </button>
      </div>
      {buka && data?.pemeriksaan?.length > 0 && (
        <div className="absolute right-0 top-full z-30 mt-2 max-h-96 w-[min(34rem,90vw)] overflow-auto overscroll-contain rounded-lg border border-quaternary/20 bg-white p-3 shadow-lg">
          <h3 className="mb-2 text-sm font-semibold text-primary">Rincian pemeriksaan harian</h3>
          <ul className="space-y-2">
            {data.pemeriksaan.map((cek) => (
              <li key={cek.nama_cek} className="border-b border-quaternary/10 pb-2 last:border-0">
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="font-semibold text-accentThrd">{cek.nama_cek.replaceAll("_", " ")}</span>
                  <span className={cx("rounded-full px-2 py-0.5 font-semibold", cek.status === "temuan" ? "bg-red-100 text-red-800" : cek.status === "dilewati" ? "bg-amber-100 text-amber-800" : "bg-emerald-100 text-emerald-800")}>
                    {cek.status}
                  </span>
                </div>
                <p className="mt-1 text-xs leading-relaxed text-quaternary">{cek.detail}</p>
              </li>
            ))}
          </ul>
        </div>
      )}
      {galat && !memuat && <span role="status" className="text-xs text-red-700">{galat}</span>}
    </div>
  );
}

export default function Laporan() {
  const [params, setParams] = useSearchParams();
  const filter = useMemo(() => bacaFilterHalaman(params), [params]);
  const status = useMemo(() => bacaStatusStok(params), [params]);
  const penjualanAktif = filter.tab === "penjualan";
  const data = useLaporanPenjualan(filter, penjualanAktif);
  const stok = useLaporanStok(filter.tab === "stok");
  const bulanan = useLaporanBulanan(filter, filter.tab === "bulanan");
  const pembatalan = useLaporanPembatalan(filter, filter.tab === "pembatalan");

  // Tahun/bulan bawaan ditetapkan dari hari_ini respons P7 (server WIB), bukan jam komputer admin.
  useEffect(() => {
    if (filter.tab !== "bulanan" || !bulanan.data
      || (params.get("tahun") === filter.tahun && params.get("bulan") === filter.bulan && filter.tahun && filter.bulan)) return;
    const tahun = filter.tahun || String(bulanan.data.tahun ?? "");
    const bulanWib = String(bulanan.data.hari_ini ?? "").slice(5, 7);
    if (!/^\d{4}$/.test(tahun) || !/^(0[1-9]|1[0-2])$/.test(bulanWib)) return;
    const bulan = filter.bulan || `${tahun}-${bulanWib}`;
    const berikut = susunQuery({ ...filter, tahun, bulan, status });
    if (berikut.toString() !== params.toString()) setParams(berikut, { replace: true });
  }, [filter, bulanan.data, status, params, setParams]);

  // Tab dan filter ada di URL (tiap perubahan = satu entri riwayat, jadi tombol Back mengembalikannya). Memilih yang sudah aktif
  // tidak menambah entri. `status` adalah filter tab Stok (habis | menipis | semua).
  function ubah(perubahan) {
    const berikut = susunQuery({ ...filter, status, ...perubahan });
    if (berikut.toString() === susunQuery({ ...filter, status }).toString()) return;
    setParams(berikut);
  }

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        {penjualanAktif ? <BarisStatus data={data} /> : filter.tab === "stok" ? <BarisStatusStok data={stok} /> : <span />}
        <LencanaPemeriksaan />
      </div>

      <DaftarTab aktif={filter.tab} onPilih={(tab) => ubah({ tab })} />

      <div role="tabpanel" id={`panel-laporan-${filter.tab}`} aria-labelledby={`tab-laporan-${filter.tab}`}>
        {penjualanAktif ? (
          <TabPenjualan filter={filter} data={data} ubahFilter={ubah} />
        ) : filter.tab === "stok" ? (
          <TabStok data={stok} status={status} ubahFilter={ubah} />
        ) : filter.tab === "bulanan" ? (
          <TabBulanan filter={filter} data={bulanan} ubahFilter={ubah} muatUlang={bulanan.muatUlang} />
        ) : (
          <TabPembatalan filter={filter} data={pembatalan} ubahFilter={ubah} />
        )}
      </div>
    </div>
  );
}
