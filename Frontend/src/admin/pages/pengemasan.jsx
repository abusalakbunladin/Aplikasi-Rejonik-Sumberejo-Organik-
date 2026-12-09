import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import * as api from "../api.js";
import { Button, Field, FormPanel, Input, Select } from "../components/ui.jsx";
import BarAksiFormulir from "../components/BarAksiFormulir.jsx";
import { bacaVarianId, flattenVarian, formatBerat, formatTanggal } from "../utils.js";


export default function Pengemasan() {
  const [rows, setRows] = useState([]);
  const [produkList, setProdukList] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [formOpen, setFormOpen] = useState(false);
  const [varianId, setVarianId] = useState("");
  const [jumlahPcs, setJumlahPcs] = useState("");
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [selectedIds, setSelectedIds] = useState([]);
  const [paksaSelisihStok, setPaksaSelisihStok] = useState(false);
  const [hapusError, setHapusError] = useState("");
  const [hapusInfo, setHapusInfo] = useState("");
  const [menghapusMassal, setMenghapusMassal] = useState(false);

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
      const [pengemasan, produk] = await Promise.all([api.getPengemasan(), api.getProduk()]);
      setRows(pengemasan);
      setProdukList(produk);
    } catch (err) {
      setError(err.message || "Gagal memuat data pengemasan.");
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
      await api.createPengemasan({ produk_varian_id: Number(varianId), jumlah_pcs: Number(jumlahPcs) });
      setVarianId("");
      setJumlahPcs("");
      setFormOpen(false);
      await muat();
    } catch (err) {
      setFormError(err.message || "Gagal menyimpan data pengemasan.");
    } finally {
      setSubmitting(false);
    }
  }

  const terpilih = rows.filter((r) => selectedIds.includes(r.id));
  const totalPcsTerpilih = terpilih.reduce((total, r) => total + r.jumlah_pcs, 0);
  const totalBeratTerpilih = terpilih.reduce((total, r) => total + (r.berat_terpakai_kg || 0), 0);

  function ubahPilihan(id, checked) {
    setSelectedIds((sebelumnya) => checked ? [...new Set([...sebelumnya, id])] : sebelumnya.filter((x) => x !== id));
  }

  async function jalankanHapusTerpilih() {
    if (!terpilih.length) return;
    const rincian = terpilih.map((r) => `#${r.id} · ${labelVarian(r.produk_varian_id)} · ${r.jumlah_pcs} pcs`).join("\n");
    const pesan = `Hapus ${terpilih.length} catatan pengemasan?\n\n${rincian}\n\nTotal pengemasan: ${totalPcsTerpilih} pcs (${formatBerat(totalBeratTerpilih)}).\nStok yang tersedia akan ditarik kembali. Jika mode selisih dipilih, kekurangan tidak dibuat menjadi stok negatif dan akan dilaporkan.`;
    if (!window.confirm(pesan)) return;
    setMenghapusMassal(true);
    setHapusError("");
    setHapusInfo("");
    try {
      const hasil = await api.deletePengemasanMassal(selectedIds, paksaSelisihStok);
      setHapusInfo(`${hasil.terhapus} catatan dihapus. Total stok ditarik sesuai ketersediaan. Selisih yang tidak tersedia: ${hasil.total_selisih_tidak_tersedia} pcs.`);
      setSelectedIds([]);
      setPaksaSelisihStok(false);
      await muat();
    } catch (err) {
      setHapusError(err.message || "Gagal menghapus data pengemasan.");
    } finally {
      setMenghapusMassal(false);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <FormPanel title="+ Catat pengemasan" open={formOpen} onToggle={() => setFormOpen((v) => !v)}>
        <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-4 sm:grid-cols-3 sm:items-end">
          <Field label="Produk & varian">
            <Select value={varianId} onChange={(e) => setVarianId(e.target.value)} required>
              <option value="">Pilih varian</option>
              {daftarVarian.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.label}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Jumlah kemasan (pcs)">
            <Input type="number" step="1" min="1" value={jumlahPcs} onChange={(e) => setJumlahPcs(e.target.value)} required />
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

      <p className="text-sm text-quaternary/80">
        Mengemas otomatis menambah stok varian terkait. Beras yang dipakai diambil dari hasil giling yang
        belum dikemas — cek halaman Hasil Giling kalau simpan gagal karena stok gilingan tidak cukup.
      </p>

      {hapusInfo && <p role="status" className="rounded-lg bg-green-50 px-3 py-2 text-sm text-green-800">{hapusInfo}</p>}
      {hapusError && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{hapusError}</p>}

      {rows.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-quaternary/15 bg-white px-4 py-3">
          <label className="flex items-center gap-2 text-sm text-accentThrd">
            <input
              type="checkbox"
              checked={rows.length > 0 && selectedIds.length === rows.length}
              onChange={(e) => setSelectedIds(e.target.checked ? rows.map((r) => r.id) : [])}
            />
            Pilih semua catatan
          </label>
          <span className="text-sm text-quaternary">{selectedIds.length} catatan dipilih</span>
          <label className="flex items-center gap-2 text-sm text-accentThrd">
            <input type="checkbox" checked={paksaSelisihStok} onChange={(e) => setPaksaSelisihStok(e.target.checked)} />
            Izinkan selisih stok
          </label>
          <Button type="button" variant="danger" onClick={jalankanHapusTerpilih} disabled={!terpilih.length || menghapusMassal}>
            {menghapusMassal ? "Menghapus…" : `Hapus pilihan (${selectedIds.length})`}
          </Button>
        </div>
      )}

      <div className="w-full overflow-x-auto rounded-lg border border-quaternary/15 bg-white">
        <table className="w-full min-w-max text-left text-sm">
          <thead><tr className="border-b border-quaternary/15 bg-tertiary/30 text-accentThrd">
            <th className="px-3 py-3">Pilih</th><th className="px-4 py-3">Tanggal</th><th className="px-4 py-3">Produk & varian</th><th className="px-4 py-3">Jumlah (pcs)</th><th className="px-4 py-3">Berat terpakai</th>
          </tr></thead>
          <tbody>
            {loading && <tr><td colSpan={5} className="px-4 py-6 text-center text-quaternary/70">Memuat data…</td></tr>}
            {!loading && error && <tr><td colSpan={5} className="px-4 py-6 text-center text-red-600">{error}</td></tr>}
            {!loading && !error && rows.length === 0 && <tr><td colSpan={5} className="px-4 py-6 text-center text-quaternary/70">Belum ada riwayat pengemasan.</td></tr>}
            {!loading && !error && rows.map((r) => (
              <tr key={r.id} className="border-b border-quaternary/10 last:border-0 hover:bg-tertiary/15">
                <td className="px-3 py-3"><input type="checkbox" checked={selectedIds.includes(r.id)} onChange={(e) => ubahPilihan(r.id, e.target.checked)} aria-label={`Pilih catatan pengemasan ${r.id}`} /></td>
                <td className="px-4 py-3 whitespace-nowrap">{formatTanggal(r.tanggal)}</td>
                <td className="px-4 py-3">{labelVarian(r.produk_varian_id)}</td>
                <td className="px-4 py-3">{r.jumlah_pcs}</td>
                <td className="px-4 py-3">{formatBerat(r.berat_terpakai_kg)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
