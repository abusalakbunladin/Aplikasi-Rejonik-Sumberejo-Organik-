import { useState } from "react";

/**
 * Aksi massal aman untuk daftar yang belum memiliki endpoint massal khusus.
 * Menghapus baris satu per satu memakai aturan validasi/hapus yang sudah ada di backend.
 */
export default function HapusSemuaButton({ rows = [], onDelete, onDone, label = "data", warning = "" }) {
  const [proses, setProses] = useState(false);
  if (!rows.length) return null;

  async function hapusSemua() {
    const pesan = `Hapus seluruh ${rows.length} ${label} yang tampil?\n\n${warning}\n\nTindakan ini tidak dapat dibatalkan.`;
    if (!window.confirm(pesan)) return;
    const ketik = window.prompt(`Untuk memastikan, ketik HAPUS untuk menghapus ${rows.length} ${label}.`);
    if ((ketik || "").trim().toUpperCase() !== "HAPUS") return;
    setProses(true);
    let berhasil = 0;
    try {
      for (const row of rows) {
        await onDelete(row);
        berhasil += 1;
      }
      window.alert(`${berhasil} ${label} berhasil dihapus.`);
    } catch (error) {
      window.alert(`${berhasil} ${label} berhasil dihapus sebelum proses berhenti.\n\n${error.message || "Terjadi kesalahan."}`);
    } finally {
      setProses(false);
      await onDone?.();
    }
  }

  return (
    <div className="flex justify-end">
      <button
        type="button"
        onClick={hapusSemua}
        disabled={proses}
        className="rounded-lg border border-red-300 px-3 py-2 text-sm font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50"
      >
        {proses ? "Menghapus…" : `Hapus semua ${label} (${rows.length})`}
      </button>
    </div>
  );
}
