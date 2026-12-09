import { useState } from "react";
import {
  PRESET_PERIODE,
  SELISIH_BELUM_ADA,
  kartuSamaDenganTabel,
  keteranganPeriode,
  pesanFilterKustom,
  selisihPenjualanBersih,
  totalBaris,
} from "../laporanUtil.js";
import { cx, formatAngka, formatBerat, formatPersenAngka, formatRupiah, kelasNegatif } from "../utils.js";
import DataTable from "./dataTable.jsx";
import ModalDasar from "./ModalDasar.jsx";
import { Button, Input, KartuStat } from "./ui.jsx";

// Tab Penjualan di halaman Laporan. Semua angka berasal dari server (buku penjualan): kartu dari /laporan/ringkasan, tabel dari
// /laporan/penjualan. Filter periode tinggal di URL (diatur halaman induk); komponen ini hanya menampilkan dan meminta perubahan.

const kelasPil = (aktif) =>
  cx(
    "cursor-pointer rounded-full px-3 py-1.5 text-sm font-medium",
    aktif ? "bg-primary text-white" : "border border-quaternary/20 bg-white text-accentThrd hover:bg-tertiary/20",
  );

// Dua tanggal untuk periode kustom. Dipasang ulang (key) tiap URL berubah, jadi isian selalu mengikuti tombol Back/Forward.
function FormKustom({ dari, sampai, onTerapkan }) {
  const [dariIsi, setDariIsi] = useState(dari);
  const [sampaiIsi, setSampaiIsi] = useState(sampai);
  const [pesan, setPesan] = useState("");

  function kirim(e) {
    e.preventDefault();
    const masalah = pesanFilterKustom({ periode: "kustom", dari: dariIsi, sampai: sampaiIsi });
    setPesan(masalah);
    if (!masalah) onTerapkan({ periode: "kustom", dari: dariIsi, sampai: sampaiIsi });
  }

  return (
    <form onSubmit={kirim} className="flex flex-wrap items-end gap-3">
      <label className="flex flex-col gap-1 text-sm">
        <span className="font-medium text-accentThrd">Dari</span>
        <Input type="date" value={dariIsi} onChange={(e) => setDariIsi(e.target.value)} />
      </label>
      <label className="flex flex-col gap-1 text-sm">
        <span className="font-medium text-accentThrd">Sampai</span>
        <Input type="date" value={sampaiIsi} onChange={(e) => setSampaiIsi(e.target.value)} />
      </label>
      <Button type="submit">Terapkan</Button>
      <span className="basis-full text-xs text-quaternary/80">Kedua tanggal ikut dihitung (inklusif), waktu Indonesia Barat (WIB).</span>
      {pesan && (
        <p role="alert" className="basis-full text-sm text-red-600">
          {pesan}
        </p>
      )}
    </form>
  );
}

export function FilterPeriode({ filter, ubahFilter }) {
  return (
    <div className="flex flex-col gap-3">
      <div role="group" aria-label="Periode laporan" className="flex flex-wrap gap-2">
        {PRESET_PERIODE.map(([nama, label]) => (
          <button
            key={nama}
            type="button"
            aria-pressed={filter.periode === nama}
            onClick={() => ubahFilter({ periode: nama })}
            className={kelasPil(filter.periode === nama)}
          >
            {label}
          </button>
        ))}
      </div>
      {filter.periode === "kustom" && (
        <FormKustom
          key={`${filter.dari}|${filter.sampai}`}
          dari={filter.dari}
          sampai={filter.sampai}
          onTerapkan={ubahFilter}
        />
      )}
    </div>
  );
}

function KartuRingkasan({ ringkasan: r, memuat }) {
  const ada = !memuat && Boolean(r);
  const tampil = (fn) => (memuat ? "…" : r ? fn(r) : "—");
  const negatif = (angka) => ada && angka < 0;
  const selisih = (nilai) => (ada ? nilai : undefined);

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
      <KartuStat
        label="Penjualan bersih"
        value={tampil((x) => formatRupiah(x.bersih))}
        negatif={negatif(r?.bersih)}
        delta={selisih(selisihPenjualanBersih(r))}
        hint={
          ada ? (
            // nowrap: "-Rp 110.000" tidak boleh terputus di tanda minus
            <>
              Penjualan produk <span className="whitespace-nowrap">{formatRupiah(r.penjualan)}</span>, pembatalan{" "}
              <span className="whitespace-nowrap">{formatRupiah(r.pembatalan)}</span>
            </>
          ) : undefined
        }
      />
      <KartuStat
        label="Ongkir"
        value={tampil((x) => formatRupiah(x.ongkir))}
        negatif={negatif(r?.ongkir)}
        delta={selisih(SELISIH_BELUM_ADA)}
        hint="Dipisah dari penjualan produk"
      />
      <KartuStat
        label="Total diterima"
        value={tampil((x) => formatRupiah(x.total_diterima))}
        negatif={negatif(r?.total_diterima)}
        delta={selisih(SELISIH_BELUM_ADA)}
        hint="Penjualan bersih + ongkir"
      />
      <KartuStat
        label="Pesanan"
        value={tampil((x) => `${formatAngka(x.pesanan_terjual)} terjual`)}
        delta={selisih(SELISIH_BELUM_ADA)}
        hint={ada ? `${formatAngka(r.pesanan_dibatalkan)} dibatalkan` : undefined}
      />
      <KartuStat
        label="Pcs terjual bersih"
        value={tampil((x) => `${formatAngka(x.pcs_bersih)} pcs`)}
        negatif={negatif(r?.pcs_bersih)}
        delta={selisih(SELISIH_BELUM_ADA)}
        hint="Terjual dikurangi pembatalan"
      />
      <KartuStat
        label="Rata-rata per pesanan"
        value={tampil((x) => (x.rata_rata_per_pesanan === null ? "—" : formatRupiah(x.rata_rata_per_pesanan)))}
        delta={selisih(SELISIH_BELUM_ADA)}
        hint="Penjualan produk ÷ pesanan terjual"
      />
    </div>
  );
}

// Rincian satu varian: angka yang sudah ada di baris tabel (tanpa permintaan baru, tanpa data pembeli).
function RincianVarian({ baris, keteranganPeriode: periode, onTutup }) {
  const idJudul = `judul-rincian-varian-${baris.produk_varian_id}`;
  const item = (label, isi, kelas) => (
    <>
      <dt className="text-quaternary">{label}</dt>
      <dd className={cx("text-right tabular-nums", kelas)}>{isi}</dd>
    </>
  );

  return (
    <ModalDasar
      terbuka
      onTutup={onTutup}
      judulId={idJudul}
      lebar="max-w-lg"
      kelasBadan="p-5"
      header={(
        <div className="px-5 py-4">
          <h3 id={idJudul} className="text-base font-semibold text-accentThrd">
            {baris.nama_produk} — {formatBerat(baris.berat)}
          </h3>
          {periode && <p className="mt-1 text-xs text-quaternary">{periode}</p>}
        </div>
      )}
      footer={(
        <div className="flex justify-end px-5 py-3">
          <Button type="button" onClick={onTutup}>Tutup</Button>
        </div>
      )}
    >
      <dl className="grid grid-cols-[1fr_auto] gap-x-6 gap-y-2 text-sm">
        {item("Terjual (pcs)", formatAngka(baris.terjual_pcs))}
        {item("Pembatalan (pcs)", formatAngka(baris.pembatalan_pcs), kelasNegatif(baris.pembatalan_pcs))}
        {item("Terjual bersih (pcs)", formatAngka(baris.terjual_bersih_pcs), kelasNegatif(baris.terjual_bersih_pcs))}
        {item("Penjualan produk", formatRupiah(baris.penjualan))}
        {item("Pembatalan", formatRupiah(baris.pembatalan), kelasNegatif(baris.pembatalan))}
        {item("Penjualan bersih", formatRupiah(baris.penjualan_bersih), cx("font-semibold", kelasNegatif(baris.penjualan_bersih)))}
        {item("Kontribusi", formatPersenAngka(baris.kontribusi_persen))}
      </dl>
    </ModalDasar>
  );
}

const KOLOM_ANGKA = "text-right tabular-nums";

export default function TabPenjualan({ filter, data, ubahFilter }) {
  const { ringkasan: r, baris, galat, memuat, dapatDimuat, muatUlang } = data;
  const [rincian, setRincian] = useState(null);

  const pesanKustom = pesanFilterKustom(filter);
  const periodeTeks = !memuat && r ? keteranganPeriode(r) : "";
  const selisihTabel = !memuat && !galat && r && !kartuSamaDenganTabel(r, baris);

  const total = totalBaris(baris);
  const footer = r
    ? {
        nama_produk: "Total",
        terjual_pcs: formatAngka(total.terjualPcs),
        pembatalan_pcs: <span className={kelasNegatif(total.pembatalanPcs)}>{formatAngka(total.pembatalanPcs)}</span>,
        // Total rupiah dari server (sama dengan kartu), bukan jumlah baris yang dihitung ulang di peramban.
        penjualan_bersih: <span className={kelasNegatif(r.bersih)}>{formatRupiah(r.bersih)}</span>,
        kontribusi_persen: r.bersih > 0 ? formatPersenAngka(100) : "—",
      }
    : undefined;

  const kosong = (
    <div className="flex flex-col items-center gap-3">
      <p>Belum ada penjualan pada periode ini</p>
      {filter.periode !== "bulan-lalu" && (
        <Button type="button" variant="ghost" onClick={() => ubahFilter({ periode: "bulan-lalu" })}>
          Lihat bulan lalu
        </Button>
      )}
    </div>
  );

  return (
    <div className="flex flex-col gap-5">
      <div>
        <h2 className="mb-1 text-base font-semibold text-accentThrd">Laporan penjualan</h2>
        <p className="text-sm text-quaternary/80">
          Dihitung dari buku penjualan: pesanan yang pembayarannya sudah diverifikasi, dikurangi pembatalan pada tanggal
          pembatalannya.
        </p>
      </div>

      <FilterPeriode filter={filter} ubahFilter={ubahFilter} />

      {!dapatDimuat ? (
        <p className="rounded-lg border border-quaternary/15 bg-white px-4 py-6 text-center text-sm text-quaternary">
          {pesanKustom}
        </p>
      ) : (
        <>
          {periodeTeks && <p className="text-sm text-quaternary">{periodeTeks}</p>}

          <KartuRingkasan ringkasan={r} memuat={memuat} />

          {selisihTabel && (
            <p role="alert" className="flex flex-wrap items-center gap-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600">
              Angka kartu dan tabel berbeda karena ada penjualan baru saat halaman dimuat.
              <Button type="button" variant="ghost" onClick={muatUlang} className="px-3 py-1">
                Muat ulang
              </Button>
            </p>
          )}

          <DataTable
            ariaLabel="Penjualan per varian"
            loading={memuat}
            error={galat}
            rows={baris}
            rowKey="produk_varian_id"
            emptyText={kosong}
            onRowClick={setRincian}
            wadahClassName="max-h-[32rem]"
            footer={footer}
            columns={[
              { key: "nama_produk", label: "Produk", sortable: true },
              { key: "berat", label: "Varian", sortable: true, render: (x) => formatBerat(x.berat) },
              { key: "terjual_pcs", label: "Terjual (pcs)", sortable: true, className: KOLOM_ANGKA, render: (x) => formatAngka(x.terjual_pcs) },
              {
                key: "pembatalan_pcs",
                label: "Pembatalan (pcs)",
                sortable: true,
                className: KOLOM_ANGKA,
                render: (x) => <span className={kelasNegatif(x.pembatalan_pcs)}>{formatAngka(x.pembatalan_pcs)}</span>,
              },
              {
                key: "penjualan_bersih",
                label: "Penjualan bersih",
                sortable: true,
                className: KOLOM_ANGKA,
                render: (x) => <span className={kelasNegatif(x.penjualan_bersih)}>{formatRupiah(x.penjualan_bersih)}</span>,
              },
              {
                key: "kontribusi_persen",
                label: "Kontribusi (%)",
                sortable: true,
                className: KOLOM_ANGKA,
                render: (x) => formatPersenAngka(x.kontribusi_persen),
              },
            ]}
          />
          {!memuat && baris.length > 0 && (
            <p className="text-xs text-quaternary/80">Klik atau tekan Enter pada sebuah baris untuk melihat rinciannya.</p>
          )}
        </>
      )}

      {rincian && <RincianVarian baris={rincian} keteranganPeriode={periodeTeks} onTutup={() => setRincian(null)} />}
    </div>
  );
}
