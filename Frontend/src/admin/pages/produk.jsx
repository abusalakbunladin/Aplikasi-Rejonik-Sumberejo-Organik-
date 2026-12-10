import { useEffect, useState } from "react";
import * as api from "../api.js";
import { Button, Field, FormPanel, Input, Select, Textarea } from "../components/ui.jsx";
import { urlMedia } from "../../lib/apiBase.js";
import { cx, formatBerat, formatRupiah } from "../utils.js";
import PilihGambar from "../components/PilihGambar.jsx";
import ModalDasar from "../components/ModalDasar.jsx";
import BarAksiFormulir from "../components/BarAksiFormulir.jsx";

const MAKS_DESKRIPSI_PRODUK = 5000;

export default function Produk() {
  const [produkList, setProdukList] = useState([]);
  const [kategoriList, setKategoriList] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [formProdukOpen, setFormProdukOpen] = useState(false);
  const [namaProduk, setNamaProduk] = useState("");
  const [kategoriIdProduk, setKategoriIdProduk] = useState("");
  const [deskripsiProduk, setDeskripsiProduk] = useState("");
  const [gambarIdProduk, setGambarIdProduk] = useState("");
  const [mediaList, setMediaList] = useState([]);
  const [errorProduk, setErrorProduk] = useState("");
  const [submitProduk, setSubmitProduk] = useState(false);

  const [formVarianOpen, setFormVarianOpen] = useState(false);
  const [varianProdukId, setVarianProdukId] = useState("");
  const [berat, setBerat] = useState("");
  const [harga, setHarga] = useState("");
  const [stok, setStok] = useState("0");
  const [errorVarian, setErrorVarian] = useState("");
  const [submitVarian, setSubmitVarian] = useState(false);

  // Ubah nama/kategori produk dan ubah harga varian (memakai PUT yang sudah ada di backend).
  const [editProdukId, setEditProdukId] = useState(null);
  const [editNama, setEditNama] = useState("");
  const [editKategori, setEditKategori] = useState("");
  const [editDeskripsi, setEditDeskripsi] = useState("");
  const [editGambar, setEditGambar] = useState("");
  const [errorEditProduk, setErrorEditProduk] = useState("");
  const [savingProduk, setSavingProduk] = useState(false);
  const [editVarianId, setEditVarianId] = useState(null);
  const [editHarga, setEditHarga] = useState("");
  const [errorEditVarian, setErrorEditVarian] = useState("");
  const [savingVarian, setSavingVarian] = useState(false);

  // Seleksi massal dan penghapusan bertingkat: relasi yang dipilih ikut dihapus dalam satu transaksi.
  const [selectedVarianIds, setSelectedVarianIds] = useState([]);
  const [dialogHapusOpen, setDialogHapusOpen] = useState(false);
  const [analisisHapus, setAnalisisHapus] = useState([]);
  const [memuatAnalisisHapus, setMemuatAnalisisHapus] = useState(false);
  const [hapusMassalLoading, setHapusMassalLoading] = useState(false);
  const [hapusMassalError, setHapusMassalError] = useState("");
  const [infoHapusMassal, setInfoHapusMassal] = useState("");
  const [opsiHapus, setOpsiHapus] = useState({
    hapus_pengemasan: true,
    hapus_pesanan: true,
    hapus_penyesuaian_stok: true,
    termasuk_dikonfirmasi: false,
    paksa_selisih_stok: false,
    hapus_produk_kosong: false,
  });

  async function muat() {
    setLoading(true);
    setError("");
    try {
      const [produk, kategori] = await Promise.all([api.getProduk(), api.getKategori()]);
      setProdukList(produk);
      setKategoriList(kategori);
      setMediaList(await api.getMedia().catch(() => [])); // daftar gambar hanya pelengkap; gagal tidak mengganggu halaman
    } catch (err) {
      setError(err.message || "Gagal memuat produk.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    (async () => {
      await muat();
    })();
  }, []);

  async function unggahMedia(file, altText) {
    const hasil = await api.uploadMedia(file, altText || undefined);
    setMediaList((sebelumnya) => [hasil, ...sebelumnya]);
    return hasil;
  }

  function namaKategori(id) {
    return kategoriList.find((k) => k.id === id)?.nama || "Tanpa kategori";
  }

  async function handleSubmitProduk(e) {
    e.preventDefault();
    setErrorProduk("");
    setSubmitProduk(true);
    try {
      await api.createProduk({
        nama: namaProduk,
        kategori_id: kategoriIdProduk ? Number(kategoriIdProduk) : null,
        deskripsi: deskripsiProduk.trim() || null,
        gambar_id: gambarIdProduk ? Number(gambarIdProduk) : null,
      });
      setNamaProduk("");
      setKategoriIdProduk("");
      setDeskripsiProduk("");
      setGambarIdProduk("");
      setFormProdukOpen(false);
      await muat();
    } catch (err) {
      setErrorProduk(err.message || "Gagal menambah produk.");
    } finally {
      setSubmitProduk(false);
    }
  }

  async function handleSubmitVarian(e) {
    e.preventDefault();
    setErrorVarian("");
    if (!varianProdukId) {
      setErrorVarian("Pilih produk dulu.");
      return;
    }
    setSubmitVarian(true);
    try {
      await api.createVarian({
        produk_id: Number(varianProdukId),
        berat: Number(berat),
        harga: Number(harga),
        stok: Number(stok || 0),
      });
      setBerat("");
      setHarga("");
      setStok("0");
      setFormVarianOpen(false);
      await muat();
    } catch (err) {
      setErrorVarian(err.message || "Gagal menambah varian.");
    } finally {
      setSubmitVarian(false);
    }
  }

  function mulaiUbahProduk(p) {
    setEditVarianId(null);
    setErrorEditProduk("");
    setEditProdukId(p.id);
    setEditNama(p.nama);
    setEditKategori(p.kategori_id ? String(p.kategori_id) : "");
    setEditDeskripsi(p.deskripsi ?? "");
    setEditGambar(p.gambar_id ? String(p.gambar_id) : "");
  }

  async function handleSimpanProduk(e, id) {
    e.preventDefault();
    setErrorEditProduk("");
    setSavingProduk(true);
    try {
      await api.updateProduk(id, {
        nama: editNama,
        kategori_id: editKategori ? Number(editKategori) : null,
        deskripsi: editDeskripsi.trim() || null,
        gambar_id: editGambar ? Number(editGambar) : null,
      });
      setEditProdukId(null);
      await muat();
    } catch (err) {
      setErrorEditProduk(err.message || "Gagal menyimpan produk.");
    } finally {
      setSavingProduk(false);
    }
  }

  function mulaiUbahHarga(v) {
    setEditProdukId(null);
    setErrorEditVarian("");
    setEditVarianId(v.id);
    setEditHarga(String(v.harga));
  }

  async function handleSimpanHarga(e, v) {
    e.preventDefault();
    setErrorEditVarian("");
    setSavingVarian(true);
    try {
      // Sejak backend 1.0.0, PUT /produk-varian mengabaikan field stok (stok hanya berubah lewat pesanan,
      // pengemasan, dan penyesuaian stok), jadi harga aman diubah tanpa risiko menimpa stok.
      await api.updateVarian(v.id, { produk_id: v.produk_id, berat: v.berat, harga: Number(editHarga), stok: v.stok });
      setEditVarianId(null);
      await muat();
    } catch (err) {
      setErrorEditVarian(err.message || "Gagal menyimpan harga.");
    } finally {
      setSavingVarian(false);
    }
  }

  async function handleHapusProduk(id) {
    if (!window.confirm("Hapus produk ini? Produk yang masih punya varian atau catatan penerimaan bahan baku tidak bisa dihapus.")) return;
    try {
      await api.deleteProduk(id);
      await muat();
    } catch (err) {
      window.alert(err.message || "Gagal menghapus produk.");
    }
  }

  function ubahPilihanVarian(id, checked) {
    setSelectedVarianIds((sebelumnya) =>
      checked ? [...new Set([...sebelumnya, id])] : sebelumnya.filter((x) => x !== id),
    );
  }

  function pilihSemuaVarian(checked) {
    const semua = produkList.flatMap((p) => p.varian.map((v) => v.id));
    setSelectedVarianIds(checked ? semua : []);
  }

  async function bukaDialogHapus(ids = selectedVarianIds) {
    const unik = [...new Set(ids)];
    if (!unik.length) return;
    setHapusMassalError("");
    setInfoHapusMassal("");
    setMemuatAnalisisHapus(true);
    setDialogHapusOpen(true);
    try {
      const hasil = await api.getAnalisisHapusVarian(unik);
      setAnalisisHapus(hasil.varian || []);
      setOpsiHapus({
        hapus_pengemasan: true,
        hapus_pesanan: true,
        hapus_penyesuaian_stok: true,
        termasuk_dikonfirmasi: false,
        paksa_selisih_stok: false,
        hapus_produk_kosong: false,
      });
    } catch (err) {
      setHapusMassalError(err.message || "Gagal memeriksa relasi varian.");
    } finally {
      setMemuatAnalisisHapus(false);
    }
  }

  async function jalankanHapusMassal() {
    if (!selectedVarianIds.length) return;
    const detail = analisisHapus.map((v) => {
      const barisOrder = Object.entries(v.pesanan.per_status || {})
        .map(([status, isi]) => `${status}: ${isi.jumlah_item} item / ${isi.jumlah_pcs} pcs`)
        .join(", ") || "tidak ada pesanan";
      return `${v.nama_produk} ${formatBerat(v.berat)} — stok ${v.stok} pcs; pengemasan ${v.pengemasan.jumlah_data} catatan (${v.pengemasan.jumlah_pcs} pcs); ${barisOrder}; penyesuaian ${v.penyesuaian_stok.jumlah_data} catatan`;
    });
    const opsi = [
      opsiHapus.hapus_pengemasan ? "• Hapus catatan pengemasan terkait" : "• Pertahankan catatan pengemasan (penghapusan dapat ditolak)",
      opsiHapus.hapus_pesanan ? "• Hapus baris pesanan yang memakai varian ini" : "• Pertahankan baris pesanan",
      opsiHapus.termasuk_dikonfirmasi ? "• Termasuk pesanan yang alamatnya sudah dikonfirmasi tetapi belum dibayar" : "• Pesanan yang alamatnya sudah dikonfirmasi tetapi belum dibayar dilindungi",
      opsiHapus.hapus_penyesuaian_stok ? "• Hapus riwayat penyesuaian stok terkait" : "• Pertahankan riwayat penyesuaian stok",
      opsiHapus.paksa_selisih_stok ? "• Izinkan selisih: stok yang tersedia saja yang ditarik" : "• Tolak jika stok pengemasan tidak cukup",
      opsiHapus.hapus_produk_kosong ? "• Hapus produk induk bila sudah tidak punya varian/penerimaan" : "• Produk induk tetap disimpan",
    ];
    const pesan = `Hapus ${selectedVarianIds.length} varian secara permanen?

${detail.join("\n")}

Yang akan dilakukan:
${opsi.join("\n")}

Stok yang tersisa ikut hilang bersama varian. Tindakan ini tidak dapat dibatalkan.`;
    if (!window.confirm(pesan)) return;
    setHapusMassalLoading(true);
    setHapusMassalError("");
    try {
      const hasil = await api.deleteVarianMassal({ ids: selectedVarianIds, ...opsiHapus });
      const ringkas = `${hasil.varian_terhapus} varian; ${hasil.pengemasan_terhapus} pengemasan; ${hasil.baris_pesanan_terhapus} baris pesanan; ${hasil.penyesuaian_stok_terhapus} penyesuaian stok dihapus.`;
      const selisih = hasil.total_selisih_tidak_tersedia
        ? ` Selisih stok yang tidak tersedia: ${hasil.total_selisih_tidak_tersedia} pcs.`
        : "";
      setInfoHapusMassal(ringkas + selisih);
      setSelectedVarianIds([]);
      setDialogHapusOpen(false);
      await muat();
    } catch (err) {
      setHapusMassalError(err.message || "Gagal menghapus varian terpilih.");
    } finally {
      setHapusMassalLoading(false);
    }
  }

  async function handleHapusVarian(id) {
    setSelectedVarianIds([id]);
    await bukaDialogHapus([id]);
  }

  return (
    <div className="flex flex-col gap-4">
      <FormPanel
        title="+ Tambah produk"
        open={formProdukOpen}
        onToggle={() => setFormProdukOpen((v) => !v)}
      >
        <form onSubmit={handleSubmitProduk} className="grid grid-cols-1 gap-4 sm:grid-cols-2 sm:items-end">
          <Field label="Nama produk">
            <Input value={namaProduk} onChange={(e) => setNamaProduk(e.target.value)} required autoFocus />
          </Field>
          <Field label="Kategori">
            <Select value={kategoriIdProduk} onChange={(e) => setKategoriIdProduk(e.target.value)}>
              <option value="">Tanpa kategori</option>
              {kategoriList.map((k) => (
                <option key={k.id} value={k.id}>
                  {k.nama}
                </option>
              ))}
            </Select>
          </Field>
          <PilihGambar label="Gambar produk (opsional)" value={gambarIdProduk} onChange={(id) => setGambarIdProduk(id ?? "")} media={mediaList} onUnggah={unggahMedia} />
          <Field label="Deskripsi (opsional)">
            <Textarea rows={2} maxLength={MAKS_DESKRIPSI_PRODUK} value={deskripsiProduk} onChange={(e) => setDeskripsiProduk(e.target.value)} />
            <span className="self-end text-xs text-quaternary/70">{deskripsiProduk.length}/{MAKS_DESKRIPSI_PRODUK} karakter</span>
          </Field>
          <div className="sm:col-span-2">
            <BarAksiFormulir galat={errorProduk}>
              <Button type="submit" disabled={submitProduk}>
                {submitProduk ? "Menyimpan…" : "Simpan produk"}
              </Button>
            </BarAksiFormulir>
          </div>
        </form>
      </FormPanel>

      <FormPanel
        title="+ Tambah varian (berat/harga/stok)"
        open={formVarianOpen}
        onToggle={() => setFormVarianOpen((v) => !v)}
      >
        <form onSubmit={handleSubmitVarian} className="grid grid-cols-1 gap-4 sm:grid-cols-5 sm:items-end">
          <Field label="Produk">
            <Select value={varianProdukId} onChange={(e) => setVarianProdukId(e.target.value)} required>
              <option value="">Pilih produk</option>
              {produkList.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.nama}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Berat (kg)">
            <Input type="number" step="0.01" min="0.01" value={berat} onChange={(e) => setBerat(e.target.value)} required />
          </Field>
          <Field label="Harga (Rp)">
            <Input type="number" step="1" min="1" max="10000000" value={harga} onChange={(e) => setHarga(e.target.value)} required />
          </Field>
          <Field label="Stok awal">
            <Input type="number" step="1" min="0" max="1000000" value={stok} onChange={(e) => setStok(e.target.value)} />
          </Field>
          <div className="sm:col-span-5">
            <BarAksiFormulir galat={errorVarian}>
              <Button type="submit" disabled={submitVarian}>
                {submitVarian ? "Menyimpan…" : "Simpan varian"}
              </Button>
            </BarAksiFormulir>
          </div>
        </form>
      </FormPanel>

      <p className="text-xs text-quaternary/80">
        Nama produk, kategori, dan harga bisa diubah di sini. Stok tidak diubah dari halaman ini: tambah stok lewat menu
        Pengemasan, kurangi lewat Penyesuaian Stok, supaya riwayat stok tetap tercatat.
      </p>

      {infoHapusMassal && (
        <p role="status" className="rounded-lg bg-green-50 px-3 py-2 text-sm text-green-800">{infoHapusMassal}</p>
      )}

      {!loading && !error && produkList.some((p) => p.varian.length > 0) && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-quaternary/15 bg-white px-4 py-3">
          <label className="flex items-center gap-2 text-sm text-accentThrd">
            <input
              type="checkbox"
              checked={produkList.flatMap((p) => p.varian).length > 0 && selectedVarianIds.length === produkList.flatMap((p) => p.varian).length}
              onChange={(e) => pilihSemuaVarian(e.target.checked)}
            />
            Pilih semua varian
          </label>
          <div className="flex items-center gap-3">
            <span className="text-sm text-quaternary">{selectedVarianIds.length} varian dipilih</span>
            <Button type="button" variant="danger" disabled={!selectedVarianIds.length} onClick={() => bukaDialogHapus()}>
              Hapus pilihan
            </Button>
          </div>
        </div>
      )}

      {dialogHapusOpen && (
        <ModalDasar
          terbuka={dialogHapusOpen}
          onTutup={() => setDialogHapusOpen(false)}
          sibuk={hapusMassalLoading}
          judulId="judul-hapus-varian"
          lebar="max-w-2xl"
          kelasBadan="p-5"
          header={(
            <div className="flex items-start justify-between gap-3 px-5 py-4">
              <div>
                <h2 id="judul-hapus-varian" className="text-lg font-bold text-accentThrd">Pengaturan penghapusan varian</h2>
                <p className="mt-1 text-sm text-quaternary">Pilih data terkait yang ikut dihapus. Proses dijalankan sebagai satu transaksi.</p>
              </div>
              <button type="button" aria-label="Tutup" disabled={hapusMassalLoading} className="text-xl text-quaternary disabled:opacity-50" onClick={() => setDialogHapusOpen(false)}>×</button>
            </div>
          )}
          footer={(
            <div className="px-5 py-4">
              {hapusMassalError && <p role="alert" className="mb-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{hapusMassalError}</p>}
              <div className="flex flex-wrap justify-end gap-2">
                <Button type="button" variant="ghost" onClick={() => setDialogHapusOpen(false)} disabled={hapusMassalLoading}>Batal</Button>
                <Button type="button" variant="danger" onClick={jalankanHapusMassal} disabled={memuatAnalisisHapus || hapusMassalLoading || !analisisHapus.length}>
                  {hapusMassalLoading ? "Menghapus…" : `Hapus ${selectedVarianIds.length} varian`}
                </Button>
              </div>
            </div>
          )}
        >
            {memuatAnalisisHapus ? (
              <p className="py-5 text-sm text-quaternary">Memeriksa data terkait…</p>
            ) : (
              <>
                <div className="mb-4 space-y-2 rounded-lg bg-tertiary/30 p-3">
                  {analisisHapus.map((v) => (
                    <div key={v.id} className="border-b border-quaternary/10 pb-2 last:border-0 last:pb-0 text-sm">
                      <p className="font-semibold text-accentThrd">{v.nama_produk} — {formatBerat(v.berat)}</p>
                      <p className="text-quaternary">Stok: {v.stok} pcs · Pengemasan: {v.pengemasan.jumlah_data} catatan / {v.pengemasan.jumlah_pcs} pcs · Pesanan: {v.pesanan.jumlah_item} baris / {v.pesanan.jumlah_pcs} pcs · Penyesuaian: {v.penyesuaian_stok.jumlah_data} catatan / {v.penyesuaian_stok.jumlah_pcs} pcs</p>
                      {Math.max(0, v.pengemasan.jumlah_pcs - v.stok) > 0 && (
                        <p className="mt-1 text-xs font-semibold text-amber-700">
                          Stok saat ini kurang {Math.max(0, v.pengemasan.jumlah_pcs - v.stok)} pcs dari catatan pengemasan.
                          {(v.pesanan.per_status?.menunggu?.jumlah_pcs || 0) > 0
                            ? ` Ada ${v.pesanan.per_status.menunggu.jumlah_pcs} pcs yang masih ditahan pesanan Menunggu; selesaikan pesanan itu sebelum memakai opsi selisih. Setelah stok pesanan dikembalikan, potensi kekurangan tersisa ${Math.max(0, v.pengemasan.jumlah_pcs - v.stok - v.pesanan.per_status.menunggu.jumlah_pcs)} pcs.`
                            : ` Kekurangan yang tidak tersedia: ${Math.max(0, v.pengemasan.jumlah_pcs - v.stok)} pcs.`}
                        </p>
                      )}
                      {Object.keys(v.pesanan.per_status || {}).length > 0 && (
                        <p className="mt-1 text-xs text-quaternary">{Object.entries(v.pesanan.per_status).map(([status, isi]) => `${status}: ${isi.jumlah_item} item (${isi.jumlah_pcs} pcs)`).join(" · ")}</p>
                      )}
                    </div>
                  ))}
                </div>
                <div className="space-y-3 text-sm text-accentThrd">
                  <label className="flex items-start gap-2"><input type="checkbox" checked={opsiHapus.hapus_pengemasan} onChange={(e) => setOpsiHapus((o) => ({ ...o, hapus_pengemasan: e.target.checked }))} /><span>Hapus catatan pengemasan terkait. Stok yang tersedia akan ditarik kembali.</span></label>
                  <label className="flex items-start gap-2"><input type="checkbox" checked={opsiHapus.hapus_pesanan} onChange={(e) => setOpsiHapus((o) => ({ ...o, hapus_pesanan: e.target.checked }))} /><span>Hapus baris pesanan yang menggunakan varian ini. Baris produk lain dalam pesanan yang sama tetap dipertahankan.</span></label>
                  <label className="flex items-start gap-2"><input type="checkbox" checked={opsiHapus.termasuk_dikonfirmasi} onChange={(e) => setOpsiHapus((o) => ({ ...o, termasuk_dikonfirmasi: e.target.checked }))} /><span><strong>Termasuk pesanan yang alamatnya sudah dikonfirmasi tetapi belum dibayar.</strong> Pesanan itu belum menjadi penjualan, jadi boleh ikut dihapus. Pesanan yang pembayarannya sudah diverifikasi tidak pernah ikut terhapus: batalkan penjualannya dulu di halaman Pesanan (tombol Batalkan penjualan), lalu ulangi.</span></label>
                  <label className="flex items-start gap-2"><input type="checkbox" checked={opsiHapus.hapus_penyesuaian_stok} onChange={(e) => setOpsiHapus((o) => ({ ...o, hapus_penyesuaian_stok: e.target.checked }))} /><span>Hapus catatan penyesuaian stok terkait.</span></label>
                  <label className="flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 p-2"><input type="checkbox" checked={opsiHapus.paksa_selisih_stok} onChange={(e) => setOpsiHapus((o) => ({ ...o, paksa_selisih_stok: e.target.checked }))} /><span><strong>Izinkan selisih stok.</strong> Jika stok kurang dari jumlah pengemasan, sistem hanya menarik stok yang benar-benar tersedia dan mencatat selisihnya. Stok tidak akan dibuat minus.</span></label>
                  <label className="flex items-start gap-2"><input type="checkbox" checked={opsiHapus.hapus_produk_kosong} onChange={(e) => setOpsiHapus((o) => ({ ...o, hapus_produk_kosong: e.target.checked }))} /><span>Hapus produk induk jika sudah tidak mempunyai varian dan tidak memiliki catatan penerimaan bahan baku.</span></label>
                </div>
              </>
            )}
        </ModalDasar>
      )}

      {loading && <p className="text-sm text-quaternary/70">Memuat data…</p>}
      {!loading && error && <p className="text-sm text-red-600">{error}</p>}
      {!loading && !error && produkList.length === 0 && (
        <p className="text-sm text-quaternary/70">Belum ada produk.</p>
      )}

      {!loading &&
        !error &&
        produkList.map((p) => (
          <div key={p.id} className="rounded-lg border border-quaternary/15 bg-white">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-quaternary/15 px-4 py-3">
              {editProdukId === p.id ? (
                <form onSubmit={(e) => handleSimpanProduk(e, p.id)} className="flex flex-1 flex-wrap items-end gap-3">
                  <Field label="Nama produk">
                    <Input value={editNama} onChange={(e) => setEditNama(e.target.value)} required autoFocus />
                  </Field>
                  <Field label="Kategori">
                    <Select value={editKategori} onChange={(e) => setEditKategori(e.target.value)}>
                      <option value="">Tanpa kategori</option>
                      {kategoriList.map((k) => (
                        <option key={k.id} value={k.id}>
                          {k.nama}
                        </option>
                      ))}
                    </Select>
                  </Field>
                  <PilihGambar label="Gambar produk (opsional)" value={editGambar} onChange={(id) => setEditGambar(id ?? "")} media={mediaList} onUnggah={unggahMedia} />
                  <Field label="Deskripsi">
                    <Textarea rows={2} maxLength={MAKS_DESKRIPSI_PRODUK} value={editDeskripsi} onChange={(e) => setEditDeskripsi(e.target.value)} />
                    <span className={cx("self-end text-xs", editDeskripsi.length > MAKS_DESKRIPSI_PRODUK ? "text-red-600" : "text-quaternary/70")}>
                      {editDeskripsi.length}/{MAKS_DESKRIPSI_PRODUK} karakter
                    </span>
                  </Field>
                  <BarAksiFormulir galat={errorEditProduk} className="basis-full">
                    <Button type="submit" disabled={savingProduk}>
                      {savingProduk ? "Menyimpan…" : "Simpan"}
                    </Button>
                    <Button type="button" variant="ghost" disabled={savingProduk} onClick={() => setEditProdukId(null)}>
                      Batal
                    </Button>
                  </BarAksiFormulir>
                </form>
              ) : (
                <>
                  <div className="flex items-center gap-3">
                    {p.gambar_url && <img src={urlMedia(p.gambar_url)} alt={p.gambar_alt || p.nama} className="latar-papan size-12 rounded-md border border-slate-300 object-contain" />}
                    <div>
                      <p className="font-semibold text-accentThrd">{p.nama}</p>
                      <p className="text-xs text-quaternary">{namaKategori(p.kategori_id)}</p>
                      {p.deskripsi && <p className="mt-1 line-clamp-2 max-w-xl text-xs text-quaternary/80">{p.deskripsi}</p>}
                    </div>
                  </div>
                  <div className="flex items-center gap-4">
                    <button
                      type="button"
                      onClick={() => mulaiUbahProduk(p)}
                      className="cursor-pointer text-sm font-medium text-secondary hover:underline"
                    >
                      Ubah
                    </button>
                    <button
                      type="button"
                      onClick={() => handleHapusProduk(p.id)}
                      className="cursor-pointer text-sm font-medium text-red-600 hover:underline"
                    >
                      Hapus produk
                    </button>
                  </div>
                </>
              )}
            </div>

            {p.varian.length === 0 ? (
              <p className="px-4 py-3 text-sm text-quaternary/70">Belum ada varian untuk produk ini.</p>
            ) : (
              <div className="w-full overflow-x-auto overscroll-contain">
              <table className="w-full min-w-[620px] text-left text-sm">
                <thead>
                  <tr className="bg-tertiary/20 text-accentThrd">
                    <th className="px-3 py-2 font-semibold">Pilih</th>
                    <th className="px-4 py-2 font-semibold">Berat</th>
                    <th className="px-4 py-2 font-semibold">Harga <span aria-hidden="true" className="text-red-600">*</span></th>
                    <th className="px-4 py-2 font-semibold">Stok</th>
                    <th className="px-4 py-2" />
                  </tr>
                </thead>
                <tbody>
                  {p.varian.map((v) => (
                    <tr key={v.id} className="border-t border-quaternary/10">
                      <td className="px-3 py-2">
                        <input
                          type="checkbox"
                          checked={selectedVarianIds.includes(v.id)}
                          onChange={(e) => ubahPilihanVarian(v.id, e.target.checked)}
                          aria-label={`Pilih ${p.nama} ${formatBerat(v.berat)}`}
                        />
                      </td>
                      <td className="px-4 py-2 text-accentThrd">{formatBerat(v.berat)}</td>
                      <td className="px-4 py-2 text-accentThrd">
                        {editVarianId === v.id ? (
                          <form onSubmit={(e) => handleSimpanHarga(e, v)} className="flex flex-wrap items-center gap-2">
                            <Input
                              type="number"
                              step="1"
                              min="1"
                              max="10000000"
                              value={editHarga}
                              onChange={(e) => setEditHarga(e.target.value)}
                              required
                              autoFocus
                              aria-label="Harga baru (Rp)"
                              className="w-32"
                            />
                            <Button type="submit" disabled={savingVarian} className="px-3 py-1.5">
                              {savingVarian ? "…" : "Simpan"}
                            </Button>
                            <Button type="button" variant="ghost" className="px-3 py-1.5" onClick={() => setEditVarianId(null)}>
                              Batal
                            </Button>
                          </form>
                        ) : (
                          formatRupiah(v.harga)
                        )}
                        {editVarianId === v.id && errorEditVarian && <p className="mt-1 text-xs text-red-600">{errorEditVarian}</p>}
                      </td>
                      <td className="px-4 py-2 text-accentThrd">{v.stok}</td>
                      <td className="px-4 py-2 text-right whitespace-nowrap" colSpan={1}>
                        <button
                          type="button"
                          onClick={() => mulaiUbahHarga(v)}
                          className="mr-4 cursor-pointer text-sm font-medium text-secondary hover:underline"
                        >
                          Ubah harga
                        </button>
                        <button
                          type="button"
                          onClick={() => handleHapusVarian(v.id)}
                          className="cursor-pointer text-sm font-medium text-red-600 hover:underline"
                        >
                          Hapus
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              </div>
            )}
          </div>
        ))}
    </div>
  );
}

