import { useEffect, useState } from "react";
import * as api from "../api.js";
import BarAksiFormulir from "../components/BarAksiFormulir.jsx";
import HapusSemuaButton from "../components/HapusSemuaButton.jsx";
import DataTable from "../components/dataTable.jsx";
import { Button, Field, FormPanel, Input, TombolHapus } from "../components/ui.jsx";

export default function Pemasok() {
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [formOpen, setFormOpen] = useState(false);
  const [nama, setNama] = useState("");
  const [kontak, setKontak] = useState("");
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [menghapusId, setMenghapusId] = useState(null);

  async function muat() {
    setLoading(true);
    setError("");
    try {
      setRows(await api.getPemasok());
    } catch (err) {
      setError(err.message || "Gagal memuat pemasok.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    (async () => {
      await muat();
    })();
  }, []);

  async function handleSubmit(e) {
    e.preventDefault();
    setFormError("");
    setSubmitting(true);
    try {
      await api.createPemasok({ nama, kontak });
      setNama("");
      setKontak("");
      setFormOpen(false);
      await muat();
    } catch (err) {
      setFormError(err.message || "Gagal menambah pemasok.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleHapus(p) {
    if (!window.confirm(`Hapus pemasok "${p.nama}"?\n\nPemasok yang masih punya catatan penerimaan bahan baku tidak bisa dihapus.`)) return;
    setMenghapusId(p.id);
    try {
      await api.deletePemasok(p.id);
      await muat();
    } catch (err) {
      window.alert(err.message || "Gagal menghapus pemasok.");
    } finally {
      setMenghapusId(null);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <FormPanel title="+ Tambah pemasok" open={formOpen} onToggle={() => setFormOpen((v) => !v)}>
        <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-4 sm:grid-cols-3 sm:items-end">
          <Field label="Nama pemasok">
            <Input value={nama} onChange={(e) => setNama(e.target.value)} required autoFocus />
          </Field>
          <Field label="Kontak (No. HP)">
            <Input value={kontak} onChange={(e) => setKontak(e.target.value)} required />
          </Field>
          <div className="sm:col-span-3">
            <BarAksiFormulir galat={formError}>
              <Button type="submit" disabled={submitting}>
                {submitting ? "Menyimpan…" : "Simpan"}
              </Button>
            </BarAksiFormulir>
          </div>
        </form>
      </FormPanel>

      <HapusSemuaButton rows={rows} label="pemasok" onDelete={(r) => api.deletePemasok(r.id)} onDone={muat} warning="Pemasok yang masih memiliki catatan penerimaan tidak dapat dihapus." />
      <DataTable
        loading={loading}
        error={error}
        rows={rows}
        emptyText="Belum ada pemasok."
        columns={[
          { key: "id", label: "#" },
          { key: "nama", label: "Nama" },
          { key: "kontak", label: "Kontak" },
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
