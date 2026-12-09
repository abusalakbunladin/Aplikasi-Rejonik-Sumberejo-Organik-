import DataTable from "./dataTable.jsx";
import { FilterPeriode } from "./laporanPenjualan.jsx";
import { Button, KartuStat } from "./ui.jsx";
import { formatAngka, formatPersenAngka, formatRentang, formatRupiah } from "../utils.js";

const ANGKA = "text-right tabular-nums whitespace-nowrap";

function tanggal(tgl) {
  if (!tgl) return "—";
  const iso = String(tgl).slice(0, 10);
  return formatRentang(iso, iso);
}

function alasan(row) {
  if (!row.alasan_kode || row.alasan_kode === "tidak_dicatat") return "Tidak dicatat";
  return row.alasan?.keterangan || row.alasan_kode.replaceAll("_", " ");
}

export default function TabPembatalan({ filter, data, ubahFilter }) {
  const { data: laporan, galat, memuat, dapatDimuat, muatUlang } = data;
  const ringkasan = laporan?.ringkasan;
  const rows = laporan?.data ?? [];

  return (
    <div className="flex flex-col gap-5">
      <div>
        <h2 className="mb-1 text-base font-semibold text-accentThrd">Laporan pembatalan</h2>
        <p className="text-sm text-quaternary/80">Pembatalan ditampilkan pada tanggal pembatalannya. Data pembeli tidak disertakan.</p>
      </div>

      <FilterPeriode filter={filter} ubahFilter={ubahFilter} />
      <label className="flex flex-wrap items-center gap-2 text-sm text-accentThrd">
        <input type="checkbox" checked={filter.kembalikanKeAsal} onChange={(e) => ubahFilter({ kembalikanKeAsal: e.target.checked })} />
        <span>Kembalikan pembatalan ke bulan penjualan asal</span>
        <span className="text-xs text-quaternary/80">Buku dan rekap tutup bulan tidak berubah.</span>
      </label>

      {!dapatDimuat ? (
        <p className="rounded-lg border border-quaternary/15 bg-white px-4 py-6 text-center text-sm text-quaternary">
          Pilih tanggal "Dari" dan "Sampai" yang lengkap dan berurutan untuk memuat pembatalan.
        </p>
      ) : (
        <>
          {memuat && <p role="status" className="rounded-lg border border-quaternary/15 bg-white p-5 text-center text-sm text-quaternary">Memuat daftar pembatalan…</p>}
          {!memuat && galat && <p role="alert" className="rounded-lg bg-red-50 p-4 text-sm text-red-700">{galat}</p>}
          {!memuat && !galat && laporan && (
            <>
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                <KartuStat label="Jumlah pembatalan" value={formatAngka(ringkasan?.jumlah)} hint="Jumlah kejadian pembatalan dalam periode" />
                <KartuStat label="Total nilai pembatalan" value={formatRupiah(ringkasan?.total_nilai)} hint="Nilai produk dan ongkir" />
                <KartuStat label="Persentase terhadap penjualan" value={formatPersenAngka(ringkasan?.persentase_terhadap_penjualan)} hint="Dibanding penjualan bruto produk + ongkir" />
                <KartuStat label="Alasan terbanyak" value={ringkasan?.alasan_terbanyak ? (ringkasan.alasan_terbanyak.kode === "tidak_dicatat" ? "Tidak dicatat" : ringkasan.alasan_terbanyak.kode.replaceAll("_", " ")) : "—"} hint={ringkasan?.alasan_terbanyak ? `${formatAngka(ringkasan.alasan_terbanyak.jumlah)} pembatalan` : "Belum ada pembatalan"} />
              </div>

              <div className="flex items-center justify-between gap-3">
                <p className="text-sm text-quaternary">{laporan.dari && laporan.sampai ? `Periode ${formatRentang(laporan.dari, laporan.sampai)}` : "Periode terpilih"}</p>
                <Button type="button" variant="ghost" onClick={muatUlang} disabled={memuat}>Muat ulang</Button>
              </div>

              <DataTable
                ariaLabel="Daftar pembatalan"
                rows={rows}
                rowKey="nomor_order"
                loading={memuat}
                error={galat}
                emptyText="Tidak ada pembatalan pada periode ini."
                columns={[
                  { key: "nomor_order", label: "Nomor pesanan", sortable: true },
                  { key: "tanggal_penjualan_asal", label: "Tanggal penjualan asal", sortable: true, render: (r) => tanggal(r.tanggal_penjualan_asal) },
                  { key: "tanggal_batal", label: "Tanggal batal", sortable: true, render: (r) => tanggal(r.tanggal_batal) },
                  { key: "produk", label: "Nilai produk", className: ANGKA, render: (r) => formatRupiah(r.nilai?.produk) },
                  { key: "ongkir", label: "Ongkir", className: ANGKA, render: (r) => formatRupiah(r.nilai?.ongkir) },
                  { key: "total", label: "Total nilai", className: ANGKA, render: (r) => formatRupiah(r.nilai?.total_diterima) },
                  { key: "alasan", label: "Alasan", render: alasan },
                  { key: "stok_dikembalikan", label: "Stok dikembalikan", render: (r) => r.stok_dikembalikan === true ? "Ya" : r.stok_dikembalikan === false ? "Tidak" : "Tidak dicatat" },
                  { key: "dibatalkan_oleh", label: "Dibatalkan oleh", render: (r) => r.dibatalkan_oleh || "Tidak dicatat" },
                ]}
              />
            </>
          )}
          {!memuat && !galat && !laporan && <p className="rounded-lg bg-white p-5 text-center text-sm text-quaternary">Belum ada data pembatalan.</p>}
        </>
      )}
    </div>
  );
}
