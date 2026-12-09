import { useState } from "react";
import DataTable from "./dataTable.jsx";
import GrafikBatang from "./grafikBatang.jsx";
import { Button, KartuStat, Penanda, Select } from "./ui.jsx";
import { formatAngka, formatBerat, formatPersenAngka, formatRupiah, kelasNegatif } from "../utils.js";
import { useAuth } from "../useAuth.js";
import * as api from "../api.js";
import ModalDasar from "./ModalDasar.jsx";

const ANGKA = "text-right tabular-nums whitespace-nowrap";
const NAMA_BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"];

function labelBulan(iso, penuh = false) {
  const [tahun, bulan] = String(iso ?? "").split("-").map(Number);
  if (!tahun || !bulan || bulan < 1 || bulan > 12) return "—";
  return `${penuh ? NAMA_BULAN[bulan - 1] : NAMA_BULAN[bulan - 1].slice(0, 3)} ${tahun}`;
}

function Selisih({ nilai }) {
  if (nilai === null || nilai === undefined) return <span>—</span>;
  if (nilai > 0) return <span><span aria-hidden="true">▲ </span>{formatPersenAngka(nilai, { tanda: true })}<span className="sr-only"> naik</span></span>;
  if (nilai < 0) return <span><span aria-hidden="true">▼ </span>{formatPersenAngka(nilai, { tanda: true })}<span className="sr-only"> turun</span></span>;
  return <span>0,0%</span>;
}

function tanggalDitutup(iso) {
  if (!iso) return "";
  const [tahun, bulan, hari] = String(iso).slice(0, 10).split("-").map(Number);
  if (!tahun || !bulan || !hari) return "";
  return `${hari} ${["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"][bulan - 1]} ${tahun}`;
}

function StatusBulan({ row }) {
  const status = {
    berjalan: ["Berjalan", "bg-sky-100 text-sky-700"],
    selesai: ["Selesai", "bg-secondary/15 text-secondary"],
    belum_terjadi: ["Belum terjadi", "bg-quaternary/10 text-quaternary"],
    belum_ada_data: ["Belum ada data", "bg-quaternary/10 text-quaternary"],
    ditutup: [`Ditutup${row.ditutup_pada ? ` ${tanggalDitutup(row.ditutup_pada)}` : ""}`, "bg-emerald-100 text-emerald-800"],
  }[row.status] ?? [row.status ?? "—", "bg-quaternary/10 text-quaternary"];
  const jumlah = Number(row.jumlah_pesanan_perkiraan ?? 0);
  return (
    <div className="flex min-w-32 flex-wrap items-center gap-1.5">
      <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${status[1]}`}>{status[0]}</span>
      {row.perkiraan && (
        <Penanda className="bg-amber-100 text-amber-700" penjelasan={`${jumlah} pesanan lama diisi ulang; tanggal bayarnya memakai tanggal pesan`}>
          Perkiraan
        </Penanda>
      )}
      {row.rekap_peringatan && (
        <Penanda className="bg-red-100 text-red-800" penjelasan="Hasil hitung ulang buku tidak sama dengan checksum atau angka yang dibekukan saat tutup bulan.">
          Rekap berbeda
        </Penanda>
      )}
    </div>
  );
}

function totalAngka(rows, key) {
  return rows.reduce((sum, row) => sum + (row[key] === null || row[key] === undefined ? 0 : Number(row[key])), 0);
}

function RincianBulan({ bulan, data, memuat, galat, tanpaData, muatUlang }) {
  const rows = data?.harian ?? [];
  const perVarian = data?.per_varian ?? [];
  const terlaris = data?.terlaris ?? [];
  const pembatalan = data?.pembatalan ?? [];
  const metode = data?.kirim_vs_ambil ?? [];
  const pembanding = data?.pembanding;
  const namaMetode = (v) => v === "ambil" ? "Ambil sendiri" : "Kirim";

  return (
    <section className="flex flex-col gap-4 rounded-xl border border-quaternary/20 bg-tertiary/10 p-4" aria-labelledby="judul-rincian-bulan">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 id="judul-rincian-bulan" className="text-base font-bold text-accentThrd">Rincian {labelBulan(bulan, true)}</h3>
          <p className="text-xs text-quaternary/80">Data rincian berasal dari buku penjualan dan mengikuti mode analisis yang dipilih.</p>
        </div>
        <Button type="button" variant="ghost" onClick={muatUlang} disabled={memuat}>Muat ulang rincian</Button>
      </div>

      {memuat && <p role="status" className="rounded-lg bg-white p-5 text-center text-sm text-quaternary">Memuat rincian bulan…</p>}
      {!memuat && galat && <p role="alert" className="rounded-lg bg-red-50 p-4 text-sm text-red-700">{galat}</p>}
      {!memuat && !galat && tanpaData && <p className="rounded-lg border border-quaternary/15 bg-white p-5 text-center text-sm text-quaternary">{tanpaData === "belum_terjadi" ? "Bulan ini belum terjadi; belum ada angka untuk dirinci." : "Belum ada data buku penjualan untuk bulan ini."}</p>}
      {!memuat && !galat && !tanpaData && data && (
        <>
          <div className="grid gap-4 lg:grid-cols-2">
            <div className="rounded-lg border border-quaternary/15 bg-white p-3">
              <h4 className="mb-2 font-semibold text-accentThrd">Per varian</h4>
              <DataTable
                ariaLabel="Rincian per varian"
                rows={perVarian}
                rowKey="produk_varian_id"
                columns={[
                  { key: "nama_produk", label: "Produk" },
                  { key: "berat", label: "Varian", render: (r) => formatBerat(r.berat) },
                  { key: "terjual_bersih_pcs", label: "Pcs bersih", className: ANGKA, render: (r) => <span className={kelasNegatif(r.terjual_bersih_pcs)}>{formatAngka(r.terjual_bersih_pcs)}</span> },
                  { key: "penjualan_bersih", label: "Bersih", className: ANGKA, render: (r) => <span className={kelasNegatif(r.penjualan_bersih)}>{formatRupiah(r.penjualan_bersih)}</span> },
                ]}
                emptyText="Belum ada penjualan per varian."
              />
            </div>
            <div className="rounded-lg border border-quaternary/15 bg-white p-3">
              <h4 className="mb-2 font-semibold text-accentThrd">Lima produk terlaris</h4>
              <DataTable
                ariaLabel="Lima produk terlaris"
                rows={terlaris}
                rowKey="nama_produk"
                columns={[
                  { key: "nama_produk", label: "Produk" },
                  { key: "terjual_bersih_pcs", label: "Pcs bersih", className: ANGKA, render: (r) => formatAngka(r.terjual_bersih_pcs) },
                  { key: "penjualan_bersih", label: "Bersih", className: ANGKA, render: (r) => <span className={kelasNegatif(r.penjualan_bersih)}>{formatRupiah(r.penjualan_bersih)}</span> },
                ]}
                emptyText="Belum ada produk terjual."
              />
            </div>
          </div>

          <div className="rounded-lg border border-quaternary/15 bg-white p-3">
            <h4 className="mb-2 font-semibold text-accentThrd">Kirim dan ambil sendiri</h4>
            <DataTable
              ariaLabel="Perbandingan kirim dan ambil sendiri"
              rows={metode}
              rowKey="metode"
              columns={[
                { key: "metode", label: "Metode", render: (r) => namaMetode(r.metode) },
                { key: "pesanan_terjual", label: "Pesanan terjual", className: ANGKA, render: (r) => formatAngka(r.pesanan_terjual) },
                { key: "pesanan_dibatalkan", label: "Pesanan dibatalkan", className: ANGKA, render: (r) => formatAngka(r.pesanan_dibatalkan) },
                { key: "penjualan", label: "Penjualan", className: ANGKA, render: (r) => formatRupiah(r.penjualan) },
                { key: "pembatalan", label: "Pembatalan", className: ANGKA, render: (r) => <span className={kelasNegatif(r.pembatalan)}>{formatRupiah(r.pembatalan)}</span> },
                { key: "bersih", label: "Bersih", className: ANGKA, render: (r) => <span className={kelasNegatif(r.bersih)}>{formatRupiah(r.bersih)}</span> },
                { key: "ongkir", label: "Ongkir", className: ANGKA, render: (r) => formatRupiah(r.ongkir) },
              ]}
              emptyText="Belum ada data metode pesanan."
            />
          </div>

          <div>
            <h4 className="mb-2 font-semibold text-accentThrd">Penjualan harian</h4>
            <GrafikBatang data={rows} valueField="bersih" labelField="tanggal" label={`Penjualan bersih harian ${labelBulan(bulan)}`} tinggi={250} />
          </div>

          <div className="rounded-lg border border-quaternary/15 bg-white p-3">
            <h4 className="mb-2 font-semibold text-accentThrd">Pembatalan pada bulan ini</h4>
            <DataTable
              ariaLabel="Pembatalan pada bulan terpilih"
              rows={pembatalan}
              rowKey="nomor_order"
              columns={[
                { key: "nomor_order", label: "Nomor pesanan" },
                { key: "tanggal_penjualan_asal", label: "Penjualan asal", render: (r) => r.tanggal_penjualan_asal || "—" },
                { key: "tanggal_batal", label: "Tanggal batal", render: (r) => r.tanggal_batal || "—" },
                { key: "nilai", label: "Nilai", className: ANGKA, render: (r) => formatRupiah(r.nilai?.total_diterima) },
                { key: "alasan", label: "Alasan", render: (r) => r.alasan_kode === "tidak_dicatat" ? "Tidak dicatat" : (r.alasan?.keterangan || r.alasan_kode || "Tidak dicatat") },
              ]}
              emptyText="Tidak ada pembatalan pada bulan ini."
            />
          </div>

          <div className="rounded-lg border border-quaternary/15 bg-white p-4">
            <h4 className="font-semibold text-accentThrd">Dibanding bulan sebelumnya</h4>
            <p className="mt-1 text-sm text-quaternary">{labelBulan(pembanding?.bulan, true)}</p>
            <div className="mt-2 flex flex-wrap items-baseline gap-3">
              <strong className="text-xl text-accentThrd">{formatRupiah(pembanding?.bersih)}</strong>
              <span className="text-sm"><Selisih nilai={pembanding?.perubahan_persen} /></span>
            </div>
            <p className="mt-1 text-xs text-quaternary/80">Nilai bersih pembanding: penjualan dikurangi pembatalan pada bulan pembanding.</p>
          </div>
        </>
      )}
    </section>
  );
}

export default function TabBulanan({ filter, data, ubahFilter, muatUlang }) {
  const { adalahPemilik } = useAuth();
  const { data: laporan, memuat, galat, rincian, memuatRincian, galatRincian } = data;
  const [dialogTutup, setDialogTutup] = useState(false);
  const [drafTutup, setDrafTutup] = useState(null);
  const [memuatDraf, setMemuatDraf] = useState(false);
  const [memprosesTutup, setMemprosesTutup] = useState(false);
  const [konfirmasiPerkiraan, setKonfirmasiPerkiraan] = useState(false);
  const [galatTutup, setGalatTutup] = useState("");
  const [pesanTutup, setPesanTutup] = useState("");
  const rows = laporan?.data ?? [];
  const ringkasan = laporan?.ringkasan_tahun;
  const tahunServer = Number(String(laporan?.hari_ini ?? "").slice(0, 4)) || Number(laporan?.tahun ?? filter.tahun) || 0;
  const pilihanTahun = tahunServer >= 2020
    ? Array.from({ length: Math.max(0, tahunServer + 1 - 2019) }, (_, i) => String(2020 + i))
    : [];
  const tahunTerpilih = filter.tahun || String(laporan?.tahun ?? "");
  const bulanServer = String(laporan?.hari_ini ?? "").slice(5, 7);
  const bulanTerpilih = filter.bulan || (tahunTerpilih && /^(0[1-9]|1[0-2])$/.test(bulanServer) ? `${tahunTerpilih}-${bulanServer}` : "");
  const adaBulanTercatat = rows.some((row) => row.bersih !== null && row.bersih !== undefined);
  const total = {
    penjualan: totalAngka(rows, "penjualan"),
    pembatalan: totalAngka(rows, "pembatalan"),
    bersih: totalAngka(rows, "bersih"),
    ongkir: totalAngka(rows, "ongkir"),
    total_diterima: totalAngka(rows, "total_diterima"),
    pesanan: totalAngka(rows, "pesanan_terjual") - totalAngka(rows, "pesanan_dibatalkan"),
    pcs: totalAngka(rows, "pcs_bersih"),
  };
  const footer = rows.length ? {
    bulan: "Total",
    penjualan: adaBulanTercatat ? formatRupiah(total.penjualan) : "—",
    pembatalan: adaBulanTercatat ? <span className={kelasNegatif(total.pembatalan)}>{formatRupiah(total.pembatalan)}</span> : "—",
    bersih: adaBulanTercatat ? <span className={kelasNegatif(total.bersih)}>{formatRupiah(total.bersih)}</span> : "—",
    ongkir: adaBulanTercatat ? formatRupiah(total.ongkir) : "—",
    total_diterima: adaBulanTercatat ? <span className={kelasNegatif(total.total_diterima)}>{formatRupiah(total.total_diterima)}</span> : "—",
    pesanan_bersih: adaBulanTercatat ? formatAngka(total.pesanan) : "—",
    pcs_bersih: adaBulanTercatat ? <span className={kelasNegatif(total.pcs)}>{formatAngka(total.pcs)}</span> : "—",
  } : undefined;

  const pilihBulan = (row) => {
    if (!row?.bulan) return;
    ubahFilter({ bulan: row.bulan });
  };

  const barisTerpilih = rows.find((row) => row.bulan === bulanTerpilih);
  const dapatTutup = Boolean(adalahPemilik && barisTerpilih?.status === "selesai");

  async function bukaDrafTutup() {
    if (!dapatTutup || !bulanTerpilih) return;
    setDialogTutup(true);
    setDrafTutup(null);
    setGalatTutup("");
    setPesanTutup("");
    setKonfirmasiPerkiraan(false);
    setMemuatDraf(true);
    try {
      const hasil = await api.getDrafTutupBulan(bulanTerpilih);
      setDrafTutup(hasil);
      if (hasil.sudah_ditutup) {
        setGalatTutup("Bulan ini sudah ditutup. Rekap tidak dapat dibuka kembali.");
      }
    } catch (e) {
      setGalatTutup(e?.message || "Draf tutup bulan tidak dapat dimuat.");
    } finally {
      setMemuatDraf(false);
    }
  }

  async function konfirmasiTutupBulan() {
    if (!drafTutup?.checksum || drafTutup.sudah_ditutup || memprosesTutup) return;
    if ((drafTutup.perkiraan || drafTutup.penutupan_pertama_perlu_konfirmasi) && !konfirmasiPerkiraan) return;
    setMemprosesTutup(true);
    setGalatTutup("");
    try {
      const hasil = await api.tutupBulan(bulanTerpilih, {
        checksum: drafTutup.checksum,
        konfirmasi_perkiraan: Boolean(konfirmasiPerkiraan),
      });
      setDialogTutup(false);
      setDrafTutup(null);
      setPesanTutup(hasil.sudah_ditutup_sebelumnya
        ? `Bulan ${bulanTerpilih} sebelumnya sudah ditutup; rekap tetap tidak berubah.`
        : `Bulan ${bulanTerpilih} berhasil ditutup oleh ${hasil.ditutup_oleh}.`);
      muatUlang();
    } catch (e) {
      setGalatTutup(e?.message || "Bulan tidak berhasil ditutup.");
    } finally {
      setMemprosesTutup(false);
    }
  }

  return (
    <div className="flex flex-col gap-5">
      <div>
        <h2 className="mb-1 text-base font-semibold text-accentThrd">Laporan per bulan</h2>
        <p className="max-w-5xl text-sm text-quaternary/90">
          Pembatalan dicatat pada bulan pembatalan, bukan bulan penjualan awal, sehingga angka bulan yang sudah lewat tidak berubah; karena itu satu bulan bisa bernilai negatif.
        </p>
      </div>

      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-sm">
          <span className="font-medium text-accentThrd">Tahun laporan</span>
          <Select aria-label="Tahun laporan" value={tahunTerpilih} disabled={!tahunTerpilih || memuat || !pilihanTahun.length} onChange={(e) => {
            const tahun = e.target.value;
            ubahFilter({ tahun, bulan: `${tahun}-${bulanTerpilih.slice(5, 7)}` });
          }}>
            {pilihanTahun.map((tahun) => <option key={tahun} value={tahun}>{tahun}</option>)}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm">
          <span className="font-medium text-accentThrd">Bulan rincian</span>
          <Select aria-label="Bulan rincian" value={bulanTerpilih} disabled={!bulanTerpilih || memuat} onChange={(e) => ubahFilter({ bulan: e.target.value })}>
            {Array.from({ length: 12 }, (_, i) => {
              const bulan = `${tahunTerpilih}-${String(i + 1).padStart(2, "0")}`;
              return <option key={bulan} value={bulan}>{NAMA_BULAN[i]}</option>;
            })}
          </Select>
        </label>
        <label className="flex items-center gap-2 pb-2 text-sm text-accentThrd">
          <input type="checkbox" checked={filter.kembalikanKeAsal} onChange={(e) => ubahFilter({ kembalikanKeAsal: e.target.checked })} />
          <span>Kembalikan pembatalan ke bulan penjualan asal</span>
        </label>
        <span className="pb-2 text-xs text-quaternary/80">Buku dan rekap tutup bulan tidak berubah.</span>
        <Button type="button" variant="ghost" onClick={muatUlang} disabled={memuat}>Muat ulang</Button>
      </div>

      {memuat && <p role="status" className="rounded-lg border border-quaternary/15 bg-white p-5 text-center text-sm text-quaternary">Memuat laporan 12 bulan…</p>}
      {!memuat && galat && <p role="alert" className="rounded-lg bg-red-50 p-4 text-sm text-red-700">{galat}</p>}
      {!memuat && !galat && laporan && (
        <>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <KartuStat label="Total bersih setahun" value={ringkasan?.bersih === null || ringkasan?.bersih === undefined ? "—" : formatRupiah(ringkasan.bersih)} negatif={Number(ringkasan?.bersih) < 0} hint={`${ringkasan?.bulan_terhitung ?? 0} bulan yang sudah berjalan/tercatat`} />
            <KartuStat label="Bulan terbaik" value={ringkasan?.bulan_terbaik ? labelBulan(ringkasan.bulan_terbaik.bulan, true) : "—"} hint={ringkasan?.bulan_terbaik ? formatRupiah(ringkasan.bulan_terbaik.bersih) : "Belum ada data"} />
            <KartuStat label="Rata-rata per bulan yang sudah berjalan" value={ringkasan?.rata_rata_per_bulan === null || ringkasan?.rata_rata_per_bulan === undefined ? "—" : formatRupiah(ringkasan.rata_rata_per_bulan)} hint="Rata-rata dari bulan yang sudah memiliki data" />
            <KartuStat label="Perubahan terhadap tahun lalu" value={formatPersenAngka(ringkasan?.perubahan_tahun_lalu_persen)} hint={ringkasan?.tahun_lalu_bersih === null || ringkasan?.tahun_lalu_bersih === undefined ? "— tanpa pembanding" : `Tahun lalu: ${formatRupiah(ringkasan.tahun_lalu_bersih)}`} />
          </div>

          <div>
            <h3 className="mb-2 font-semibold text-accentThrd">Penjualan bersih per bulan</h3>
            <GrafikBatang data={rows} label="Pilih batang untuk membuka rincian bulan" onPilih={pilihBulan} />
          </div>

          <DataTable
            ariaLabel="Rekap penjualan 12 bulan"
            rows={rows}
            rowKey="bulan"
            onRowClick={pilihBulan}
            footer={footer}
            columns={[
              { key: "bulan", label: "Bulan", sortable: true, render: (r) => labelBulan(r.bulan, true) },
              { key: "penjualan", label: "Penjualan", className: ANGKA, sortable: true, render: (r) => r.penjualan === null ? "—" : formatRupiah(r.penjualan) },
              { key: "pembatalan", label: "Pembatalan", className: ANGKA, sortable: true, render: (r) => r.pembatalan === null ? "—" : <span className={kelasNegatif(r.pembatalan)}>{formatRupiah(r.pembatalan)}</span> },
              { key: "bersih", label: "Bersih", className: ANGKA, sortable: true, render: (r) => r.bersih === null ? "—" : <span className={kelasNegatif(r.bersih)}>{formatRupiah(r.bersih)}</span> },
              { key: "ongkir", label: "Ongkir", className: ANGKA, render: (r) => r.ongkir === null ? "—" : formatRupiah(r.ongkir) },
              { key: "total_diterima", label: "Total diterima", className: ANGKA, render: (r) => r.total_diterima === null ? "—" : <span className={kelasNegatif(r.total_diterima)}>{formatRupiah(r.total_diterima)}</span> },
              { key: "pesanan_bersih", label: "Pesanan (bersih)", className: ANGKA, render: (r) => r.pesanan_terjual === null ? "—" : formatAngka((r.pesanan_terjual ?? 0) - (r.pesanan_dibatalkan ?? 0)) },
              { key: "pcs_bersih", label: "Pcs bersih", className: ANGKA, render: (r) => r.pcs_bersih === null ? "—" : <span className={kelasNegatif(r.pcs_bersih)}>{formatAngka(r.pcs_bersih)}</span> },
              { key: "perubahan_bulan_lalu_persen", label: "▲▼ dibanding bulan lalu", className: ANGKA, render: (r) => <Selisih nilai={r.perubahan_bulan_lalu_persen} /> },
              { key: "perubahan_tahun_lalu_persen", label: "▲▼ dibanding bulan sama tahun lalu", className: ANGKA, render: (r) => <Selisih nilai={r.perubahan_tahun_lalu_persen} /> },
              { key: "status", label: "Status", render: (r) => <StatusBulan row={r} /> },
            ]}
          />
          <p className="text-xs text-quaternary/80">Pilih baris bulan atau batang grafik dengan klik, Enter, atau Spasi untuk membuka rincian. Kolom Penjualan, Pembatalan, dan Bersih dipisahkan.</p>
          {pesanTutup && <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{pesanTutup}</p>}
          {dapatTutup && (
            <div className="flex flex-wrap items-center gap-3">
              <Button type="button" onClick={bukaDrafTutup} disabled={memuat || memuatDraf}>
                Tinjau draf tutup bulan {labelBulan(bulanTerpilih, true)}
              </Button>
              <span className="text-xs text-quaternary">Hanya pemilik. Bulan yang sudah ditutup tidak dapat dibuka kembali.</span>
            </div>
          )}
        </>
      )}
      {!memuat && !galat && !laporan && <p className="rounded-lg bg-white p-5 text-center text-sm text-quaternary">Belum ada data laporan.</p>}

      {bulanTerpilih && <RincianBulan bulan={bulanTerpilih} data={rincian} memuat={memuatRincian} galat={galatRincian} tanpaData={rows.find((row) => row.bulan === bulanTerpilih)?.bersih === null ? rows.find((row) => row.bulan === bulanTerpilih)?.status : null} muatUlang={muatUlang} />}
      {dialogTutup && (
        <ModalDasar
          terbuka={dialogTutup}
          onTutup={() => setDialogTutup(false)}
          sibuk={memprosesTutup}
          judulId="judul-draf-tutup-bulan"
          lebar="max-w-xl"
          kelasBadan="p-5"
          header={(
            <div className="px-5 py-4">
              <h3 id="judul-draf-tutup-bulan" className="text-lg font-semibold text-primary">Tinjau penutupan {labelBulan(bulanTerpilih, true)}</h3>
              <p className="mt-1 text-sm text-quaternary">Angka dihitung ulang dari buku penjualan. Menutup bulan hanya menyimpan bukti beku dan tidak mengubah buku.</p>
            </div>
          )}
          footer={(
            <div className="px-5 py-4">
              {galatTutup && <p role="alert" className="mb-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">{galatTutup}</p>}
              <div className="flex flex-wrap justify-end gap-2">
                <Button type="button" variant="ghost" disabled={memprosesTutup} onClick={() => setDialogTutup(false)}>Batal</Button>
                <Button type="button" disabled={!drafTutup?.checksum || drafTutup.sudah_ditutup || memuatDraf || memprosesTutup || ((drafTutup.perkiraan || drafTutup.penutupan_pertama_perlu_konfirmasi) && !konfirmasiPerkiraan)} onClick={konfirmasiTutupBulan}>
                  {memprosesTutup ? "Menutup…" : "Tutup bulan secara permanen"}
                </Button>
              </div>
            </div>
          )}
        >
            {memuatDraf && <p role="status" className="mt-4 text-sm text-quaternary">Menghitung draf dan checksum…</p>}
            {drafTutup && !memuatDraf && (
              <>
                <dl className="mt-4 grid grid-cols-2 gap-3 rounded-lg bg-tertiary/10 p-3 text-sm sm:grid-cols-3">
                  <div><dt className="text-quaternary">Penjualan</dt><dd className="font-semibold tabular-nums">{formatRupiah(drafTutup.penjualan)}</dd></div>
                  <div><dt className="text-quaternary">Pembatalan</dt><dd className="font-semibold tabular-nums">{formatRupiah(drafTutup.pembatalan)}</dd></div>
                  <div><dt className="text-quaternary">Bersih</dt><dd className="font-semibold tabular-nums">{formatRupiah(drafTutup.bersih)}</dd></div>
                  <div><dt className="text-quaternary">Ongkir</dt><dd className="font-semibold tabular-nums">{formatRupiah(drafTutup.ongkir)}</dd></div>
                  <div><dt className="text-quaternary">Total diterima</dt><dd className="font-semibold tabular-nums">{formatRupiah(drafTutup.total_diterima)}</dd></div>
                  <div><dt className="text-quaternary">Pesanan bersih</dt><dd className="font-semibold tabular-nums">{formatAngka(drafTutup.pesanan_terjual - drafTutup.pesanan_dibatalkan)}</dd></div>
                  <div><dt className="text-quaternary">Pcs bersih</dt><dd className="font-semibold tabular-nums">{formatAngka(drafTutup.pcs_bersih)}</dd></div>
                  <div><dt className="text-quaternary">Baris buku</dt><dd className="font-semibold tabular-nums">{formatAngka(drafTutup.jumlah_baris_buku)}</dd></div>
                  <div><dt className="text-quaternary">ID buku terakhir</dt><dd className="font-semibold tabular-nums">{drafTutup.id_buku_terakhir ?? "—"}</dd></div>
                </dl>
                <p className="mt-3 break-all text-xs text-quaternary">SHA-256: {drafTutup.checksum}</p>
                {(drafTutup.perkiraan || drafTutup.penutupan_pertama_perlu_konfirmasi) && (
                  <div className="mt-4 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
                    <strong>{drafTutup.penutupan_pertama_perlu_konfirmasi ? "Prasyarat penutupan pertama." : "Perhatian: data perkiraan isi ulang."}</strong>
                    {drafTutup.perkiraan && <p className="mt-1">{drafTutup.peringatan_perkiraan} Periksa kewajarannya sebelum menutup bulan.</p>}
                    {drafTutup.penutupan_pertama_perlu_konfirmasi && (
                      <div className="mt-2">
                        <p>{drafTutup.peringatan_penutupan_pertama}</p>
                        <ul className="mt-2 list-disc pl-5">
                          {(drafTutup.bulan_isi_ulang_historis ?? []).map((item) => (
                            <li key={item.bulan}>{labelBulan(item.bulan, true)}: {formatAngka(item.jumlah_pesanan)} pesanan</li>
                          ))}
                        </ul>
                      </div>
                    )}
                    <label className="mt-3 flex items-start gap-2">
                      <input type="checkbox" checked={konfirmasiPerkiraan} onChange={(e) => setKonfirmasiPerkiraan(e.target.checked)} />
                      <span>{drafTutup.penutupan_pertama_perlu_konfirmasi
                        ? "Saya sudah memeriksa seluruh data isi ulang historis, memastikan pengayaan P1 selesai, dan menyatakan semua angka perkiraan wajar."
                        : "Saya sudah memeriksa data isi ulang untuk bulan ini dan menyatakan angka perkiraan wajar untuk dibekukan."}</span>
                    </label>
                  </div>
                )}
              </>
            )}
        </ModalDasar>
      )}
    </div>
  );
}
