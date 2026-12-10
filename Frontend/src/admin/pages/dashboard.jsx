import { useEffect, useState } from "react";
import * as api from "../api.js";
import DataTable, { StatusBadge } from "../components/dataTable.jsx";
import { KartuStat } from "../components/ui.jsx";
import { formatRupiah, formatTanggal, tahapOrder } from "../utils.js";

export default function Dashboard() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [ringkasan, setRingkasan] = useState(null);
  const [pesananTerbaru, setPesananTerbaru] = useState([]);

  useEffect(() => {
    let batal = false;
    async function muat() {
      setLoading(true);
      setError("");
      try {
        // allSettled: satu API yang gagal tidak boleh menjatuhkan seluruh dashboard (dulu layar jadi putih).
        const hasil = await Promise.allSettled([
          api.getProduk(),
          api.getOrdersPage({ limit: 5 }),
          api.getOrderRingkasan(),
          api.getLaporanPenjualan(),
        ]);
        if (batal) return;
        const [produk, orders, ringkasanOrder, penjualan] = hasil.map((h) => (h.status === "fulfilled" ? h.value : null));
        const gagal = [
          ["produk", hasil[0]],
          ["pesanan terbaru", hasil[1]],
          ["ringkasan pesanan", hasil[2]],
          ["penjualan", hasil[3]],
        ].filter(([, h]) => h.status === "rejected");
        if (gagal.length) {
          setError(`Sebagian data gagal dimuat (${gagal.map(([n]) => n).join(", ")}): ${gagal[0][1].reason?.message || "terjadi kesalahan"}`);
        }

        setRingkasan({
          totalProduk: produk ? produk.length : null,
          jumlahVarian: produk ? produk.reduce((total, p) => total + (p.varian?.length || 0), 0) : null,
          menunggu: ringkasanOrder ? ringkasanOrder.per_tahap?.menunggu_alamat ?? 0 : null,
          stokTerjual: penjualan ? penjualan.reduce((t, x) => t + x.total_terjual, 0) : null,
          totalPendapatan: penjualan ? penjualan.reduce((t, x) => t + x.total_pendapatan, 0) : null,
        });
        setPesananTerbaru(orders?.items || []);
      } catch (err) {
        if (!batal) setError(err.message || "Gagal memuat ringkasan.");
      } finally {
        if (!batal) setLoading(false);
      }
    }
    muat();
    return () => {
      batal = true;
    };
  }, []);

  // "…" saat memuat, "—" bila API sumbernya gagal, selain itu nilainya.
  const nilai = (mentah, tampil) => (loading ? "…" : mentah == null ? "—" : tampil);

  return (
    <div className="flex flex-col gap-6">
      {error && (
        <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600">{error}</p>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KartuStat
          label="Total produk"
          value={nilai(ringkasan?.totalProduk, `${ringkasan?.totalProduk} produk / ${ringkasan?.jumlahVarian} varian`)}
          to="/admin/produk"
        />
        <KartuStat
          label="Pesanan menunggu alamat"
          value={nilai(ringkasan?.menunggu, ringkasan?.menunggu)}
          to="/admin/order"
        />
        <KartuStat
          label="Stok Terjual"
          value={nilai(ringkasan?.stokTerjual, `${ringkasan?.stokTerjual} pcs`)}
          to="/admin/laporan"
        />
        <KartuStat
          label="Pendapatan (pembayaran terverifikasi)"
          value={nilai(ringkasan?.totalPendapatan, formatRupiah(ringkasan?.totalPendapatan))}
          to="/admin/laporan"
        />
      </div>

      <div>
        <h2 className="mb-3 text-base font-semibold text-accentThrd">Pesanan terbaru</h2>
        <DataTable
          loading={loading}
          error=""
          rows={pesananTerbaru}
          emptyText="Belum ada pesanan masuk."
          columns={[
            { key: "id", label: "#", render: (r) => `#${r.id}` },
            { key: "nama_pembeli", label: "Pembeli" },
            { key: "tanggal", label: "Tanggal", render: (r) => formatTanggal(r.tanggal) },
            { key: "total", label: "Total", render: (r) => formatRupiah(r.total) },
            {
              key: "tahap",
              label: "Status",
              render: (r) => <StatusBadge value={tahapOrder(r)} />,
            },
          ]}
        />
      </div>
    </div>
  );
}
