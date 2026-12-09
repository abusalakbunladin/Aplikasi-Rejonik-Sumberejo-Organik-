import { useState } from "react";
import * as api from "../api.js";
import { useAuth } from "../useAuth.js";
import { Button, Field, Input, Notice, Select } from "../components/ui.jsx";

const ALASAN = [
  ["permintaan_subjek", "Permintaan pemilik data"],
  ["retensi_berakhir", "Masa simpan identitas berakhir"],
  ["koreksi_data", "Koreksi atau pembersihan data"],
  ["pengamanan_insiden", "Tindak lanjut insiden keamanan"],
  ["lainnya", "Lainnya"],
];

export default function PrivasiAdmin() {
  const { adalahPemilik } = useAuth();
  const [jenis, setJenis] = useState("nomor_order");
  const [nomor, setNomor] = useState("");
  const [telepon, setTelepon] = useState("");
  const [alasan, setAlasan] = useState("permintaan_subjek");
  const [pratinjau, setPratinjau] = useState(null);
  const [hasil, setHasil] = useState(null);
  const [galat, setGalat] = useState("");
  const [sibuk, setSibuk] = useState(false);

  const kriteria = () => jenis === "nomor_order"
    ? { nomor_order: Number(nomor) }
    : { telepon: telepon.trim() };

  async function cek(e) {
    e.preventDefault();
    setGalat(""); setHasil(null); setPratinjau(null); setSibuk(true);
    try {
      const data = await api.pratinjauHapusDataPembeli(kriteria());
      setPratinjau(data);
    } catch (e2) {
      setGalat(e2.message);
    } finally {
      setSibuk(false);
    }
  }

  async function jalankan() {
    if (!pratinjau) return;
    const konfirmasi = `Anda akan menganonimkan ${pratinjau.jumlah_pesanan} pesanan dan ${pratinjau.jumlah_pesan_kontak} pesan kontak. Nama, telepon, kecamatan, kode pos, jalan, detail alamat, serta isi pesan akan dibersihkan. Nomor pesanan, tanggal, nilai, kota, provinsi, dan buku penjualan tetap. Tindakan ini tidak dapat dibatalkan dari aplikasi. Lanjutkan?`;
    if (!window.confirm(konfirmasi)) return;
    setSibuk(true); setGalat(""); setHasil(null);
    try {
      const data = await api.hapusDataPembeli({
        ...kriteria(),
        alasan,
        nomor_order_terkonfirmasi: pratinjau.nomor_order_terdampak,
        pesan_kontak_terkonfirmasi: pratinjau.pesan_kontak_terdampak ?? [],
      });
      setHasil(data);
      setPratinjau(null);
    } catch (e2) {
      setGalat(e2.message);
    } finally {
      setSibuk(false);
    }
  }

  if (!adalahPemilik) {
    return <div className="mx-auto max-w-3xl"><Notice>Alat ini hanya tersedia untuk pemilik usaha.</Notice></div>;
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <header>
        <h2 className="text-xl font-bold text-accentThrd">Hapus data pembeli</h2>
        <p className="mt-1 text-sm text-quaternary">Alat ini menganonimkan identitas; tidak menghapus pesanan, rincian nilai, atau buku penjualan.</p>
      </header>

      <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm leading-6 text-amber-950">
        Gunakan setelah permintaan diverifikasi atau sesuai kebijakan retensi yang telah disetujui. Catatan nilai dan tanggal pesanan
        tetap dipertahankan. Periksa lebih dulu apakah sebagian dokumen transaksi wajib disimpan lebih lama.
      </div>

      <form onSubmit={cek} className="space-y-4 rounded-xl border border-quaternary/15 bg-white p-5">
        <Field label="Cari berdasarkan">
          <Select value={jenis} onChange={(e) => { setJenis(e.target.value); setPratinjau(null); setHasil(null); }}>
            <option value="nomor_order">Nomor pesanan</option>
            <option value="telepon">Nomor telepon / WhatsApp</option>
          </Select>
        </Field>
        {jenis === "nomor_order" ? (
          <Field label="Nomor pesanan">
            <Input type="number" min="1" required value={nomor} onChange={(e) => setNomor(e.target.value)} placeholder="Contoh: 123" />
          </Field>
        ) : (
          <Field label="Nomor telepon / WhatsApp">
            <Input type="tel" required maxLength={25} value={telepon} onChange={(e) => setTelepon(e.target.value)} placeholder="08xxxxxxxxxx atau +628xxxxxxxxxx" />
          </Field>
        )}
        <Button type="submit" disabled={sibuk || (jenis === "nomor_order" ? !nomor : !telepon.trim())}>{sibuk ? "Memeriksa…" : "Periksa data terdampak"}</Button>
      </form>

      <Notice>{galat}</Notice>
      {pratinjau && (
        <section className="space-y-3 rounded-xl border border-quaternary/15 bg-white p-5" aria-live="polite">
          <h3 className="font-bold text-accentThrd">Hasil pemeriksaan</h3>
          <div className="grid grid-cols-2 gap-3">
            <div className="rounded-lg bg-tertiary/40 p-3"><p className="text-xs text-quaternary">Pesanan</p><p className="text-2xl font-bold">{pratinjau.jumlah_pesanan}</p></div>
            <div className="rounded-lg bg-tertiary/40 p-3"><p className="text-xs text-quaternary">Pesan kontak</p><p className="text-2xl font-bold">{pratinjau.jumlah_pesan_kontak}</p></div>
          </div>
          <p className="text-xs text-quaternary">Nomor pesanan terdampak: {pratinjau.nomor_order_terdampak.length ? pratinjau.nomor_order_terdampak.map((id) => `#${id}`).join(", ") : "Tidak ada"}.</p>
          {(pratinjau.jumlah_pesanan > 0 || pratinjau.jumlah_pesan_kontak > 0) ? (
            <>
              <Field label="Alasan anonimisasi">
                <Select value={alasan} onChange={(e) => setAlasan(e.target.value)}>
                  {ALASAN.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                </Select>
              </Field>
              <Button variant="danger" onClick={jalankan} disabled={sibuk}>{sibuk ? "Memproses…" : "Anonimkan data"}</Button>
            </>
          ) : <p className="text-sm text-quaternary">Tidak ada data yang cocok.</p>}
        </section>
      )}

      {hasil && (
        <Notice type="success">
          Selesai. {hasil.jumlah_pesanan} pesanan dan {hasil.jumlah_pesan_kontak} pesan kontak dianonimkan.
          {hasil.sudah_dianonimkan ? " Data sebelumnya sudah dianonimkan." : ` Catatan audit #${hasil.id_penghapusan} tersimpan.`}
          Buku penjualan tidak diubah.
        </Notice>
      )}
    </div>
  );
}
