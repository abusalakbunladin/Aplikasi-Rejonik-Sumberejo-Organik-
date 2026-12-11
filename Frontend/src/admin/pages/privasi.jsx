import { useEffect, useState } from "react";
import * as api from "../api.js";
import { useAuth } from "../useAuth.js";
import { Button, Field, Input, Notice, Select } from "../components/ui.jsx";
import { PROVINSI } from "../../pages/pemesanan/util.js";
import { KOTA_PER_PROVINSI } from "../../pages/pemesanan/wilayah.js";
import { daftarKecamatan } from "../../pages/pemesanan/daftarKecamatan.js";

const ALASAN = [
  ["permintaan_subjek", "Permintaan pemilik data"],
  ["retensi_berakhir", "Masa simpan identitas berakhir"],
  ["koreksi_data", "Koreksi atau pembersihan data"],
  ["pengamanan_insiden", "Tindak lanjut insiden keamanan"],
  ["lainnya", "Lainnya"],
];

const BATAS_DEFAULT = 50;
const PILIHAN_BATAS = [20, 50, 100];
const FORM_KOSONG = {
  nama: "", no_telepon: "", provinsi: "", kota: "", kecamatan: "",
  kode_pos: "", nama_jalan: "", detail_lainnya: "",
};

function pesanGalatDaftar(error) {
  const pesan = String(error?.message || "Gagal memuat daftar pembeli.");
  if (/not found|404/i.test(pesan)) {
    return "Layanan daftar pembeli belum tersedia di backend yang sedang berjalan. Perbarui atau mulai ulang backend, lalu pilih Muat ulang.";
  }
  return pesan;
}

export default function PenangananPembeliAdmin() {
  const { adalahPemilik } = useAuth();
  const [tab, setTab] = useState("akun");

  if (!adalahPemilik) {
    return <div className="mx-auto max-w-3xl"><Notice>Fitur ini hanya tersedia untuk pemilik usaha.</Notice></div>;
  }

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <header>
        <h2 className="text-xl font-bold text-accentThrd">Penanganan Pembeli</h2>
        <p className="mt-1 text-sm text-quaternary">Cari dan kelola akun pembeli, perbarui data, atur akses, atau tangani penghapusan data.</p>
      </header>

      <div className="flex flex-wrap gap-2 border-b border-quaternary/15" role="tablist" aria-label="Bagian Penanganan Pembeli">
        <button type="button" role="tab" aria-selected={tab === "akun"} onClick={() => setTab("akun")}
          className={`min-h-11 border-b-2 px-4 text-sm font-semibold ${tab === "akun" ? "border-primary text-primary" : "border-transparent text-quaternary hover:text-primary"}`}>
          Pengatur Akun Pembeli
        </button>
        <button type="button" role="tab" aria-selected={tab === "hapus"} onClick={() => setTab("hapus")}
          className={`min-h-11 border-b-2 px-4 text-sm font-semibold ${tab === "hapus" ? "border-primary text-primary" : "border-transparent text-quaternary hover:text-primary"}`}>
          Hapus Data Pembeli
        </button>
      </div>

      {tab === "akun" ? <PengaturAkun /> : <PenghapusanPembeli />}
    </div>
  );
}

function PengaturAkun() {
  const [akun, setAkun] = useState([]);
  const [total, setTotal] = useState(0);
  const [halaman, setHalaman] = useState(1);
  const [kataCari, setKataCari] = useState("");
  const [pencarian, setPencarian] = useState("");
  const [status, setStatus] = useState("semua");
  const [batas, setBatas] = useState(BATAS_DEFAULT);
  const [ringkasan, setRingkasan] = useState({ aktif: 0, nonaktif: 0 });
  const [muatUlang, setMuatUlang] = useState(0);
  const [sibuk, setSibuk] = useState(true);
  const [galat, setGalat] = useState("");
  const [pesan, setPesan] = useState("");
  const [edit, setEdit] = useState(null);
  const [form, setForm] = useState(FORM_KOSONG);
  const [simpanSibuk, setSimpanSibuk] = useState(false);
  const [pratinjauHapus, setPratinjauHapus] = useState(null);
  const [alasan, setAlasan] = useState("permintaan_subjek");
  const [hapusSibuk, setHapusSibuk] = useState(false);

  useEffect(() => {
    let batal = false;
    api.getAkunPelanggan({ q: pencarian, halaman, batas, status })
      .then((hasil) => {
        if (batal) return;
        const totalBaru = hasil.total || 0;
        const halamanTerakhir = Math.max(1, Math.ceil(totalBaru / batas));
        if (halaman > halamanTerakhir) {
          setHalaman(halamanTerakhir);
          return;
        }
        setAkun(hasil.items || []);
        setTotal(totalBaru);
        setRingkasan(hasil.ringkasan || { aktif: 0, nonaktif: 0 });
        setGalat("");
      })
      .catch((e) => { if (!batal) setGalat(pesanGalatDaftar(e)); })
      .finally(() => { if (!batal) setSibuk(false); });
    return () => { batal = true; };
  }, [pencarian, halaman, status, batas, muatUlang]);

  const jumlahHalaman = Math.max(1, Math.ceil(total / batas));
  const daftarKotaEdit = KOTA_PER_PROVINSI[form.provinsi] || [];
  let daftarKecamatanEdit = [];
  if (form.provinsi && daftarKotaEdit.includes(form.kota)) {
    try {
      daftarKecamatanEdit = daftarKecamatan(form.provinsi, form.kota);
    } catch {
      daftarKecamatanEdit = [];
    }
  }

  function bukaEdit(pelanggan) {
    setEdit(pelanggan);
    setForm(Object.fromEntries(Object.keys(FORM_KOSONG).map((key) => [key, pelanggan[key] || ""])));
    setGalat("");
    setPesan("");
  }

  async function simpan(e) {
    e.preventDefault();
    if (!edit) return;
    if (form.provinsi && !PROVINSI.includes(form.provinsi)) {
      setGalat("Pilih provinsi yang tersedia di daftar.");
      return;
    }
    if (form.kota && !daftarKotaEdit.includes(form.kota)) {
      setGalat("Pilih kabupaten/kota yang sesuai dengan provinsi.");
      return;
    }
    if (form.kecamatan && !daftarKecamatanEdit.includes(form.kecamatan)) {
      setGalat("Pilih kecamatan yang sesuai dengan kabupaten/kota.");
      return;
    }
    const bagianAlamat = [form.provinsi, form.kota, form.kecamatan, form.kode_pos, form.nama_jalan, form.detail_lainnya]
      .map((bagian) => String(bagian || "").trim());
    if (bagianAlamat.some(Boolean) && !bagianAlamat.slice(0, 5).every(Boolean)) {
      setGalat("Alamat harus lengkap atau dikosongkan seluruhnya.");
      return;
    }
    if (form.kode_pos && !/^\d{5}$/.test(form.kode_pos.trim())) {
      setGalat("Kode pos harus terdiri dari 5 angka.");
      return;
    }
    setSimpanSibuk(true); setGalat(""); setPesan("");
    try {
      await api.updateAkunPelanggan(edit.id, form);
      setEdit(null);
      setPesan(`Data akun #${edit.id} berhasil diperbarui.`);
      const hasil = await api.getAkunPelanggan({ q: pencarian, halaman, batas, status });
      setAkun(hasil.items || []); setTotal(hasil.total || 0); setRingkasan(hasil.ringkasan || { aktif: 0, nonaktif: 0 });
    } catch (e2) {
      setGalat(e2.message);
    } finally {
      setSimpanSibuk(false);
    }
  }

  async function ubahStatus(pelanggan) {
    const aktifBaru = !pelanggan.aktif;
    if (!aktifBaru && !window.confirm(`Nonaktifkan akun ${pelanggan.nama}? Pelanggan tidak dapat masuk atau membuat pesanan sampai akun diaktifkan kembali.`)) return;
    setGalat(""); setPesan("");
    try {
      await api.setStatusAkunPelanggan(pelanggan.id, aktifBaru);
      setPesan(`Akun #${pelanggan.id} ${aktifBaru ? "diaktifkan" : "dinonaktifkan"}.`);
      const hasil = await api.getAkunPelanggan({ q: pencarian, halaman, batas, status });
      setAkun(hasil.items || []); setTotal(hasil.total || 0); setRingkasan(hasil.ringkasan || { aktif: 0, nonaktif: 0 });
    } catch (e) { setGalat(e.message); }
  }

  async function mulaiHapus(pelanggan) {
    setGalat(""); setPesan(""); setHapusSibuk(true); setAlasan("permintaan_subjek");
    try {
      const hasil = await api.pratinjauHapusAkunPelanggan(pelanggan.id);
      setPratinjauHapus(hasil);
    } catch (e) { setGalat(e.message); }
    finally { setHapusSibuk(false); }
  }

  async function hapusAkun() {
    if (!pratinjauHapus) return;
    const { akun: pelanggan } = pratinjauHapus;
    const konfirmasi = `Hapus akun ${pelanggan.nama} (#${pelanggan.id})? ${pratinjauHapus.jumlah_pesanan} pesanan akan dianonimkan dan tetap disimpan untuk rekonsiliasi; ${pratinjauHapus.jumlah_pesan_kontak} pesan kontak akan dibersihkan. Akun tidak dapat dipulihkan.`;
    if (!window.confirm(konfirmasi)) return;
    setHapusSibuk(true); setGalat("");
    try {
      const hasil = await api.hapusAkunPelanggan(pelanggan.id, {
        alasan,
        nomor_order_terkonfirmasi: pratinjauHapus.nomor_order_terdampak,
        pesan_kontak_terkonfirmasi: pratinjauHapus.pesan_kontak_terdampak,
      });
      setPratinjauHapus(null);
      setPesan(`Akun #${pelanggan.id} dihapus. ${hasil.jumlah_pesanan} pesanan dan ${hasil.jumlah_pesan_kontak} pesan kontak dianonimkan; catatan transaksi tetap tersimpan.`);
      const hasilDaftar = await api.getAkunPelanggan({ q: pencarian, halaman, batas, status });
      setAkun(hasilDaftar.items || []); setTotal(hasilDaftar.total || 0); setRingkasan(hasilDaftar.ringkasan || { aktif: 0, nonaktif: 0 });
    } catch (e) { setGalat(e.message); }
    finally { setHapusSibuk(false); }
  }

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-3">
        <div className="rounded-xl border border-quaternary/15 bg-white p-4"><p className="text-sm text-quaternary">Hasil daftar</p><p className="mt-1 text-2xl font-bold text-primary">{total}</p></div>
        <div className="rounded-xl border border-quaternary/15 bg-white p-4"><p className="text-sm text-quaternary">Pembeli aktif</p><p className="mt-1 text-2xl font-bold text-primary">{ringkasan.aktif}</p></div>
        <div className="rounded-xl border border-quaternary/15 bg-white p-4"><p className="text-sm text-quaternary">Pembeli nonaktif</p><p className="mt-1 text-2xl font-bold text-primary">{ringkasan.nonaktif}</p></div>
      </div>

      <section className="rounded-xl border border-quaternary/15 bg-white p-4 lg:p-5">
        <div className="mb-5 grid items-end gap-3 lg:grid-cols-[minmax(17rem,1fr)_12rem_12rem_auto_auto]">
          <form className="flex min-w-0 items-end gap-2" onSubmit={(e) => { e.preventDefault(); setGalat(""); setSibuk(true); setHalaman(1); setPencarian(kataCari.trim()); setMuatUlang((v) => v + 1); }}>
            <div className="min-w-0 flex-1"><Field label="Cari pembeli"><Input className="w-full" type="search" value={kataCari} onChange={(e) => setKataCari(e.target.value)} maxLength={100} placeholder="Nama, WhatsApp, atau ID" aria-label="Cari pembeli berdasarkan nama, nomor WhatsApp, atau ID" /></Field></div>
            <Button type="submit" className="shrink-0">Cari</Button>
          </form>
          <Field label="Status"><Select className="w-full" aria-label="Filter status pembeli" value={status} onChange={(e) => { setGalat(""); setSibuk(true); setHalaman(1); setStatus(e.target.value); }}>
            <option value="semua">Semua status</option><option value="aktif">Aktif</option><option value="nonaktif">Nonaktif</option>
          </Select></Field>
          <Field label="Baris per halaman"><Select className="w-full" value={batas} onChange={(e) => { setGalat(""); setSibuk(true); setHalaman(1); setBatas(Number(e.target.value)); }} aria-label="Jumlah pembeli per halaman">
            {PILIHAN_BATAS.map((jumlah) => <option key={jumlah} value={jumlah}>{jumlah} pembeli</option>)}
          </Select></Field>
          <Button variant="ghost" className="whitespace-nowrap" onClick={() => { setGalat(""); setSibuk(true); setKataCari(""); setPencarian(""); setHalaman(1); setStatus("semua"); setBatas(BATAS_DEFAULT); setMuatUlang((v) => v + 1); }}>Atur ulang</Button>
          <Button variant="ghost" className="whitespace-nowrap" onClick={() => { setGalat(""); setSibuk(true); setMuatUlang((v) => v + 1); }}>Muat ulang</Button>
        </div>

        <Notice>{galat}</Notice>
        <Notice type="success">{pesan}</Notice>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] border-collapse text-left text-sm">
            <thead><tr className="border-b border-quaternary/20 text-quaternary">
              <th className="px-3 py-3 font-semibold">Pembeli</th><th className="px-3 py-3 font-semibold">Pesanan</th><th className="px-3 py-3 font-semibold">Status</th><th className="px-3 py-3 font-semibold">Tindakan</th>
            </tr></thead>
            <tbody>
              {sibuk ? <tr><td colSpan="4" className="px-3 py-10 text-center text-quaternary">Memuat daftar pembeli…</td></tr>
                : galat ? <tr><td colSpan="4" className="px-3 py-10 text-center text-quaternary">Daftar belum dapat ditampilkan. Periksa pesan di atas, lalu muat ulang.</td></tr>
                  : akun.length === 0 ? <tr><td colSpan="4" className="px-3 py-10 text-center text-quaternary">Belum ada pembeli yang cocok dengan pencarian ini.</td></tr>
                  : akun.map((pelanggan) => (
                    <tr key={pelanggan.id} className="border-b border-quaternary/10 align-top last:border-0">
                      <td className="px-3 py-4"><p className="font-semibold text-accentThrd">{pelanggan.nama}</p><p className="mt-1 text-xs text-quaternary">{pelanggan.no_telepon} · ID #{pelanggan.id}</p></td>
                      <td className="px-3 py-4">{pelanggan.jumlah_pesanan}</td>
                      <td className="px-3 py-4"><span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${pelanggan.aktif ? "bg-green-100 text-green-800" : "bg-slate-100 text-slate-600"}`}>{pelanggan.aktif ? "Aktif" : "Nonaktif"}</span></td>
                      <td className="px-3 py-3"><div className="flex flex-wrap gap-2">
                        <Button variant="ghost" className="min-h-9 px-3 py-1.5" onClick={() => bukaEdit(pelanggan)}>Ubah data</Button>
                        <Button variant="ghost" className="min-h-9 px-3 py-1.5" onClick={() => ubahStatus(pelanggan)}>{pelanggan.aktif ? "Nonaktifkan" : "Aktifkan"}</Button>
                        <Button variant="danger" className="min-h-9 px-3 py-1.5" disabled={hapusSibuk} onClick={() => mulaiHapus(pelanggan)}>Hapus & anonimkan</Button>
                      </div></td>
                    </tr>
                  ))}
            </tbody>
          </table>
        </div>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-quaternary/10 pt-4 text-sm">
          <p className="text-quaternary">Menampilkan {akun.length ? (halaman - 1) * batas + 1 : 0}–{Math.min(halaman * batas, total)} dari {total} pembeli <span className="ml-1 text-quaternary/70">· halaman {halaman} dari {jumlahHalaman}</span></p>
          <div className="flex gap-2"><Button variant="ghost" disabled={halaman <= 1 || sibuk} onClick={() => setHalaman((v) => v - 1)}>Sebelumnya</Button><Button variant="ghost" disabled={halaman >= jumlahHalaman || sibuk} onClick={() => setHalaman((v) => v + 1)}>Berikutnya</Button></div>
        </div>
      </section>

      <div className="rounded-xl border border-blue-200 bg-blue-50 p-4 text-sm leading-6 text-blue-950">
        Menonaktifkan akun langsung menghentikan akses pembeli. Penghapusan akun menganonimkan pesanan yang tertaut ke akun dan pesan kontak terkait, menghapus akses akun, dan mempertahankan nilai serta item transaksi untuk catatan usaha. Pesanan lama yang hanya terhubung lewat nomor telepon dapat dibersihkan terpisah pada tab Hapus Data Pembeli.
      </div>

      {pratinjauHapus && (
        <section className="space-y-4 rounded-xl border border-red-200 bg-white p-5" aria-live="polite">
          <div><h3 className="font-bold text-accentThrd">Periksa penghapusan akun #{pratinjauHapus.akun.id}</h3><p className="mt-1 text-sm text-quaternary">Akun: {pratinjauHapus.akun.nama} · {pratinjauHapus.akun.no_telepon}</p></div>
          <div className="grid gap-3 sm:grid-cols-2"><div className="rounded-lg bg-tertiary/40 p-3"><p className="text-xs text-quaternary">Pesanan yang dianonimkan</p><p className="text-2xl font-bold">{pratinjauHapus.jumlah_pesanan}</p></div><div className="rounded-lg bg-tertiary/40 p-3"><p className="text-xs text-quaternary">Pesan kontak yang dibersihkan</p><p className="text-2xl font-bold">{pratinjauHapus.jumlah_pesan_kontak}</p></div></div>
          <p className="text-sm text-quaternary">Pesanan yang tertaut ke akun dan nilai transaksi tetap disimpan untuk rekonsiliasi, tanpa nama, telepon, dan alamat rinci pembeli.</p>
          <Field label="Alasan penghapusan"><Select value={alasan} onChange={(e) => setAlasan(e.target.value)}>{ALASAN.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</Select></Field>
          <div className="flex flex-wrap gap-2"><Button variant="danger" disabled={hapusSibuk} onClick={hapusAkun}>{hapusSibuk ? "Memproses…" : "Hapus akun dan anonimisasi"}</Button><Button variant="ghost" disabled={hapusSibuk} onClick={() => setPratinjauHapus(null)}>Batal</Button></div>
        </section>
      )}

      {edit && (
        <div className="fixed inset-0 z-[70] flex items-center justify-center overflow-y-auto bg-black/50 p-4" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) setEdit(null); }}>
          <section role="dialog" aria-modal="true" aria-labelledby="judul-edit-akun" className="my-auto max-h-[92vh] w-full max-w-3xl overflow-y-auto rounded-xl bg-white p-5 shadow-xl lg:p-6">
            <div className="mb-5 flex items-start justify-between gap-3"><div><h3 id="judul-edit-akun" className="text-lg font-bold text-accentThrd">Ubah data pembeli #{edit.id}</h3><p className="mt-1 text-sm text-quaternary">Perubahan nomor WhatsApp akan mengubah nomor untuk masuk ke akun ini.</p></div><button type="button" aria-label="Tutup" onClick={() => setEdit(null)} className="rounded-md px-3 py-1 text-xl text-quaternary hover:bg-neutral-100">×</button></div>
            <form onSubmit={simpan} className="space-y-4">
              <Notice>{galat}</Notice>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Nama"><Input required maxLength={60} value={form.nama} onChange={(e) => setForm({ ...form, nama: e.target.value })} /></Field>
                <Field label="Nomor WhatsApp"><Input required type="tel" maxLength={25} value={form.no_telepon} onChange={(e) => setForm({ ...form, no_telepon: e.target.value })} /></Field>
                <Field label="Provinsi">
                  <Select
                    value={form.provinsi}
                    onChange={(e) => setForm((sebelumnya) => ({
                      ...sebelumnya,
                      provinsi: e.target.value,
                      kota: "",
                      kecamatan: "",
                    }))}
                    aria-label="Pilih provinsi pembeli"
                  >
                    <option value="">Pilih provinsi</option>
                    {form.provinsi && !PROVINSI.includes(form.provinsi) && (
                      <option value={form.provinsi} disabled>
                        Data lama di luar daftar: {form.provinsi}
                      </option>
                    )}
                    {PROVINSI.map((provinsi) => <option key={provinsi} value={provinsi}>{provinsi}</option>)}
                  </Select>
                </Field>
                <Field label="Kabupaten / kota">
                  <Select
                    value={form.kota}
                    onChange={(e) => setForm((sebelumnya) => ({
                      ...sebelumnya,
                      kota: e.target.value,
                      kecamatan: "",
                    }))}
                    disabled={!PROVINSI.includes(form.provinsi)}
                    aria-label="Pilih kabupaten atau kota pembeli"
                  >
                    <option value="">Pilih kabupaten / kota</option>
                    {form.kota && !daftarKotaEdit.includes(form.kota) && (
                      <option value={form.kota} disabled>
                        Data lama di luar daftar: {form.kota}
                      </option>
                    )}
                    {daftarKotaEdit.map((kota) => <option key={kota} value={kota}>{kota}</option>)}
                  </Select>
                </Field>
                <Field label="Kecamatan">
                  <Select
                    value={form.kecamatan}
                    onChange={(e) => setForm({ ...form, kecamatan: e.target.value })}
                    disabled={!daftarKecamatanEdit.length}
                    aria-label="Pilih kecamatan pembeli"
                  >
                    <option value="">Pilih kecamatan</option>
                    {form.kecamatan && !daftarKecamatanEdit.includes(form.kecamatan) && (
                      <option value={form.kecamatan} disabled>
                        Data lama di luar daftar: {form.kecamatan}
                      </option>
                    )}
                    {daftarKecamatanEdit.map((kecamatan) => <option key={kecamatan} value={kecamatan}>{kecamatan}</option>)}
                  </Select>
                </Field>
                <Field label="Kode pos"><Input inputMode="numeric" maxLength={5} value={form.kode_pos} onChange={(e) => setForm({ ...form, kode_pos: e.target.value })} /></Field>
                <Field label="Nama jalan"><Input maxLength={255} value={form.nama_jalan} onChange={(e) => setForm({ ...form, nama_jalan: e.target.value })} /></Field>
                <Field label="Detail alamat"><Input maxLength={255} value={form.detail_lainnya} onChange={(e) => setForm({ ...form, detail_lainnya: e.target.value })} /></Field>
                {(form.provinsi && !PROVINSI.includes(form.provinsi) || form.kota && !daftarKotaEdit.includes(form.kota) || form.kecamatan && !daftarKecamatanEdit.includes(form.kecamatan)) && (
                  <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-5 text-amber-900 sm:col-span-2">
                    Ada data wilayah lama yang tidak cocok dengan daftar resmi. Pilih wilayah yang benar sebelum menyimpan, atau kosongkan seluruh alamat.
                  </p>
                )}
              </div>
              <div className="flex flex-col gap-2 border-t border-quaternary/10 pt-3 text-xs text-quaternary sm:flex-row sm:items-center sm:justify-between">
                <p>Alamat harus lengkap atau dikosongkan seluruhnya. Data alamat pesanan lama tidak diubah dari formulir ini.</p>
                <Button
                  type="button"
                  variant="ghost"
                  className="min-h-9 shrink-0 px-3 py-1.5"
                  onClick={() => setForm((sebelumnya) => ({
                    ...sebelumnya,
                    provinsi: "",
                    kota: "",
                    kecamatan: "",
                    kode_pos: "",
                    nama_jalan: "",
                    detail_lainnya: "",
                  }))}
                >
                  Kosongkan seluruh alamat
                </Button>
              </div>
              <div className="flex justify-end gap-2 border-t border-quaternary/10 pt-4"><Button type="button" variant="ghost" onClick={() => setEdit(null)}>Batal</Button><Button type="submit" disabled={simpanSibuk}>{simpanSibuk ? "Menyimpan…" : "Simpan perubahan"}</Button></div>
            </form>
          </section>
        </div>
      )}
    </div>
  );
}

function PenghapusanPembeli() {
  const [jenis, setJenis] = useState("nomor_order");
  const [nomor, setNomor] = useState("");
  const [telepon, setTelepon] = useState("");
  const [alasan, setAlasan] = useState("permintaan_subjek");
  const [pratinjau, setPratinjau] = useState(null);
  const [hasil, setHasil] = useState(null);
  const [galat, setGalat] = useState("");
  const [sibuk, setSibuk] = useState(false);

  const kriteria = () => jenis === "nomor_order" ? { nomor_order: Number(nomor) } : { telepon: telepon.trim() };
  async function cek(e) {
    e.preventDefault(); setGalat(""); setHasil(null); setPratinjau(null); setSibuk(true);
    try { setPratinjau(await api.pratinjauHapusDataPembeli(kriteria())); }
    catch (e2) { setGalat(e2.message); }
    finally { setSibuk(false); }
  }
  async function jalankan() {
    if (!pratinjau) return;
    const konfirmasi = `Anda akan menganonimkan ${pratinjau.jumlah_pesanan} pesanan dan ${pratinjau.jumlah_pesan_kontak} pesan kontak. Data transaksi tetap disimpan. Tindakan ini tidak dapat dibatalkan dari aplikasi. Lanjutkan?`;
    if (!window.confirm(konfirmasi)) return;
    setSibuk(true); setGalat(""); setHasil(null);
    try {
      const data = await api.hapusDataPembeli({ ...kriteria(), alasan, nomor_order_terkonfirmasi: pratinjau.nomor_order_terdampak, pesan_kontak_terkonfirmasi: pratinjau.pesan_kontak_terdampak ?? [] });
      setHasil(data); setPratinjau(null);
    } catch (e2) { setGalat(e2.message); }
    finally { setSibuk(false); }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <header><h3 className="text-lg font-bold text-accentThrd">Anonimisasi data pembeli</h3><p className="mt-1 text-sm text-quaternary">Bersihkan identitas dari pesanan atau pesan kontak sambil mempertahankan catatan transaksi.</p></header>
      <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm leading-6 text-amber-950">Gunakan setelah permintaan diverifikasi atau sesuai kebijakan retensi. Nama, telepon, dan alamat rinci dihapus; nomor pesanan, tanggal, nilai, serta item transaksi tetap.</div>
      <form onSubmit={cek} className="space-y-4 rounded-xl border border-quaternary/15 bg-white p-5">
        <Field label="Cari berdasarkan"><Select value={jenis} onChange={(e) => { setJenis(e.target.value); setPratinjau(null); setHasil(null); }}><option value="nomor_order">Nomor pesanan</option><option value="telepon">Nomor telepon / WhatsApp</option></Select></Field>
        {jenis === "nomor_order" ? <Field label="Nomor pesanan"><Input type="number" min="1" required value={nomor} onChange={(e) => setNomor(e.target.value)} placeholder="Contoh: 123" /></Field> : <Field label="Nomor telepon / WhatsApp"><Input type="tel" required maxLength={25} value={telepon} onChange={(e) => setTelepon(e.target.value)} placeholder="08xxxxxxxxxx atau +628xxxxxxxxxx" /></Field>}
        <Button type="submit" disabled={sibuk || (jenis === "nomor_order" ? !nomor : !telepon.trim())}>{sibuk ? "Memeriksa…" : "Periksa data terdampak"}</Button>
      </form>
      <Notice>{galat}</Notice>
      {pratinjau && <section className="space-y-3 rounded-xl border border-quaternary/15 bg-white p-5" aria-live="polite">
        <h4 className="font-bold text-accentThrd">Hasil pemeriksaan</h4>
        <div className="grid grid-cols-2 gap-3"><div className="rounded-lg bg-tertiary/40 p-3"><p className="text-xs text-quaternary">Pesanan</p><p className="text-2xl font-bold">{pratinjau.jumlah_pesanan}</p></div><div className="rounded-lg bg-tertiary/40 p-3"><p className="text-xs text-quaternary">Pesan kontak</p><p className="text-2xl font-bold">{pratinjau.jumlah_pesan_kontak}</p></div></div>
        <p className="text-xs text-quaternary">Nomor pesanan terdampak: {pratinjau.nomor_order_terdampak.length ? pratinjau.nomor_order_terdampak.map((id) => `#${id}`).join(", ") : "Tidak ada"}.</p>
        {(pratinjau.jumlah_pesanan > 0 || pratinjau.jumlah_pesan_kontak > 0) ? <><Field label="Alasan anonimisasi"><Select value={alasan} onChange={(e) => setAlasan(e.target.value)}>{ALASAN.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</Select></Field><Button variant="danger" onClick={jalankan} disabled={sibuk}>{sibuk ? "Memproses…" : "Anonimkan data"}</Button></> : <p className="text-sm text-quaternary">Tidak ada data yang cocok.</p>}
      </section>}
      {hasil && <Notice type="success">Selesai. {hasil.jumlah_pesanan} pesanan dan {hasil.jumlah_pesan_kontak} pesan kontak dianonimkan.{hasil.sudah_dianonimkan ? " Data sebelumnya sudah dianonimkan." : ` Catatan audit #${hasil.id_penghapusan} tersimpan.`} Buku penjualan tidak diubah.</Notice>}
    </div>
  );
}
