import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import * as api from "../api.js";
import BarAksiFormulir from "../components/BarAksiFormulir.jsx";
import HapusSemuaButton from "../components/HapusSemuaButton.jsx";
import DataTable from "../components/dataTable.jsx";
import { Button, Field, FormPanel, Input, Select, TombolHapus } from "../components/ui.jsx";
import { bacaVarianId, flattenVarian, formatTanggal } from "../utils.js";

export default function PenyesuaianStok() {
  const [rows, setRows] = useState([]);
  const [produkList, setProdukList] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [formOpen, setFormOpen] = useState(false);
  const [varianId, setVarianId] = useState("");
  const [jumlah, setJumlah] = useState("");
  const [alasan, setAlasan] = useState("");
  const [keterangan, setKeterangan] = useState("");
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [menghapusId, setMenghapusId] = useState(null);

  const daftarVarian = useMemo(() => flattenVarian(produkList), [produkList]);

  // Tombol pintas dari Laporan > Stok: /admin/<halaman>?varian=ID mengisi varian di formulir dan membukanya. Id yang tidak ada di
  // daftar varian diabaikan. Dijalankan sekali per nilai ?varian= (bukan tiap daftar varian dimuat ulang), supaya pilihan admin
  // sesudahnya tidak ditimpa.
  const [searchParams] = useSearchParams();
  const varianDariUrl = bacaVarianId(searchParams);
  const [varianTerisi, setVarianTerisi] = useState("");
  if (varianDariUrl && varianTerisi !== varianDariUrl && daftarVarian.length > 0) {
    // Menyesuaikan state saat render (pola resmi React untuk state turunan dari masukan), bukan di dalam effect.
    setVarianTerisi(varianDariUrl);
    if (daftarVarian.some((v) => String(v.id) === varianDariUrl)) {
      setVarianId(varianDariUrl);
      setFormOpen(true);
    }
  }

  async function muat() {
    setLoading(true);
    setError("");
    try {
      const [penyesuaian, produk] = await Promise.all([api.getPenyesuaianStok(), api.getProduk()]);
      setRows(penyesuaian);
      setProdukList(produk);
    } catch (err) {
      setError(err.message || "Gagal memuat penyesuaian stok.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    (async () => {
      await muat();
    })();
  }, []);

  function labelVarian(id) {
    return daftarVarian.find((v) => v.id === id)?.label || `Varian #${id}`;
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setFormError("");
    setSubmitting(true);
    try {
      await api.createPenyesuaianStok({
        produk_varian_id: Number(varianId),
        jumlah: Number(jumlah),
        alasan,
        keterangan: keterangan || null,
      });
      setVarianId("");
      setJumlah("");
      setAlasan("");
      setKeterangan("");
      setFormOpen(false);
      await muat();
    } catch (err) {
      setFormError(err.message || "Gagal menyimpan penyesuaian stok.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleHapus(r) {
    const pesan =
      `Hapus catatan penyesuaian stok ini (${r.jumlah} pcs ${labelVarian(r.produk_varian_id)}, alasan: ${r.alasan})?` +
      `\n\nPengurangan itu dibatalkan: stok varian bertambah ${r.jumlah} pcs.`;
    if (!window.confirm(pesan)) return;
    setMenghapusId(r.id);
    try {
      await api.deletePenyesuaianStok(r.id);
      await muat();
    } catch (err) {
      window.alert(err.message || "Gagal menghapus catatan penyesuaian stok.");
    } finally {
      setMenghapusId(null);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <FormPanel title="+ Kurangi stok (rusak/hilang/dll)" open={formOpen} onToggle={() => setFormOpen((v) => !v)}>
        <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-4 sm:grid-cols-4">

          <Field label="Produk & varian">
            <Select value={varianId} onChange={(e) => setVarianId(e.target.value)} required>
              <option value="">Pilih varian</option>
              {daftarVarian.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.label} — stok {v.stok}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Jumlah dikurangi">
            <Input type="number" step="1" min="1" value={jumlah} onChange={(e) => setJumlah(e.target.value)} required />
          </Field>
          <Field label="Alasan">
            <Input
              value={alasan}
              onChange={(e) => setAlasan(e.target.value)}
              placeholder="misal: rusak, expired, hilang"
              required
            />
          </Field>
          <Field label="Keterangan (opsional)">
            <Input value={keterangan} onChange={(e) => setKeterangan(e.target.value)} />
          </Field>

          <div className="sm:col-span-4">
            <BarAksiFormulir galat={formError}>
              <Button type="submit" disabled={submitting}>
                {submitting ? "Menyimpan…" : "Simpan"}
              </Button>
            </BarAksiFormulir>
          </div>
        </form>
      </FormPanel>

      <HapusSemuaButton rows={rows} label="catatan penyesuaian stok" onDelete={(r) => api.deletePenyesuaianStok(r.id)} onDone={muat} warning="Menghapus catatan membatalkan pengurangan stok dan menambahkan kembali jumlahnya ke stok." />
      <DataTable
        loading={loading}
        error={error}
        rows={rows}
        emptyText="Belum ada penyesuaian stok."
        columns={[
          { key: "tanggal", label: "Tanggal", render: (r) => formatTanggal(r.tanggal) },
          { key: "varian", label: "Produk & varian", render: (r) => labelVarian(r.produk_varian_id) },
          { key: "jumlah", label: "Jumlah dikurangi" },
          { key: "alasan", label: "Alasan", render: (r) => <span className="capitalize">{r.alasan}</span> },
          { key: "keterangan", label: "Keterangan", render: (r) => r.keterangan || "-" },
          {
            key: "aksi",
            label: "",
            render: (r) => (
              <TombolHapus onClick={() => handleHapus(r)} disabled={menghapusId === r.id}>
                {menghapusId === r.id ? "Menghapus…" : "Hapus"}
              </TombolHapus>
            ),
          },
        ]}
      />
    </div>
  );
}
