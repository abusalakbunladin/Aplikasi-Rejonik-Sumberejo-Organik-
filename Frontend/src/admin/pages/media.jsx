import { useCallback, useEffect, useRef, useState } from "react";
import * as api from "../api.js";
import HapusSemuaButton from "../components/HapusSemuaButton.jsx";
import { urlMedia } from "../../lib/apiBase.js";
import { Button, Field, FormPanel, Input, Notice } from "../components/ui.jsx";
import { formatTanggal } from "../utils.js";
import { GambarMedia, PratinjauMedia } from "../components/PilihGambar.jsx";
import { formatUkuranMedia, jenisMedia } from "../components/mediaUtils.js";

const MAKS_MB = 5; // sama dengan UPLOAD_MAKS_MB bawaan di backend
const MAKS_FILE = 20;
const MAKS_TOTAL_MB = 100;
const formatUkuran = formatUkuranMedia;

export default function Media() {
  const [daftar, setDaftar] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formOpen, setFormOpen] = useState(true);
  const [berkas, setBerkas] = useState([]);
  const [alt, setAlt] = useState("");
  const [errorUnggah, setErrorUnggah] = useState("");
  const [sukses, setSukses] = useState("");
  const [mengunggah, setMengunggah] = useState(false);
  const [progres, setProgres] = useState(0);
  const [hasilUnggah, setHasilUnggah] = useState([]);
  const [tersalin, setTersalin] = useState(null);
  const [pratinjauId, setPratinjauId] = useState(null);
  const [ukuranPiksel, setUkuranPiksel] = useState({});
  const inputBerkas = useRef(null);
  const inputGantiBerkas = useRef(null);
  const targetGantiRef = useRef(null);
  const [aksiMediaId, setAksiMediaId] = useState(null);
  const [ubahNamaId, setUbahNamaId] = useState(null);
  const [namaEdit, setNamaEdit] = useState("");
  const [errorAksi, setErrorAksi] = useState("");
  const [suksesAksi, setSuksesAksi] = useState("");
  const totalUkuran = berkas.reduce((total, file) => total + file.size, 0);

  const muat = useCallback(async () => {
    try {
      setDaftar(await api.getMedia());
      setError("");
    } catch (err) {
      setError(err.message || "Gagal memuat daftar gambar.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    (async () => {
      await muat();
    })();
  }, [muat]);

  function pilihBerkas(event) {
    setBerkas(Array.from(event.target.files || []));
    setErrorUnggah("");
    setSukses("");
    setHasilUnggah([]);
  }

  async function handleUnggah(event) {
    event.preventDefault();
    setErrorUnggah("");
    setSukses("");
    setHasilUnggah([]);
    if (!berkas.length) {
      setErrorUnggah("Pilih minimal satu file gambar.");
      return;
    }
    if (berkas.length > MAKS_FILE) {
      setErrorUnggah(`Maksimal ${MAKS_FILE} file dalam satu kali unggah.`);
      return;
    }
    const terlaluBesar = berkas.find((file) => file.size > MAKS_MB * 1048576);
    if (terlaluBesar) {
      setErrorUnggah(`File "${terlaluBesar.name}" melebihi batas ${MAKS_MB} MB.`);
      return;
    }
    if (totalUkuran > MAKS_TOTAL_MB * 1048576) {
      setErrorUnggah(`Total ukuran file maksimal ${MAKS_TOTAL_MB} MB dalam satu kali unggah.`);
      return;
    }

    setMengunggah(true);
    setProgres(0);
    try {
      const respons = await api.uploadMediaBatch(berkas, alt.trim(), setProgres);
      const hasil = respons.hasil || [];
      setHasilUnggah(hasil);
      if (inputBerkas.current) inputBerkas.current.value = "";
      setBerkas([]);
      const jumlahBerhasil = respons.berhasil ?? hasil.filter((item) => item.status === "berhasil").length;
      const jumlahGagal = respons.gagal ?? hasil.length - jumlahBerhasil;
      if (jumlahBerhasil > 0 && jumlahGagal === 0) {
        setSukses(`${jumlahBerhasil} gambar berhasil diunggah.`);
        setAlt("");
      } else if (jumlahBerhasil > 0) {
        setSukses(`${jumlahBerhasil} gambar berhasil diunggah; ${jumlahGagal} file gagal.`);
      } else {
        setErrorUnggah(`Tidak ada gambar yang berhasil diunggah. ${jumlahGagal} file gagal.`);
      }
      await muat();
    } catch (err) {
      setErrorUnggah(err.message || "Gagal mengunggah gambar.");
    } finally {
      setMengunggah(false);
    }
  }

  async function handleHapus(m) {
    if (!window.confirm(`Hapus gambar "${m.nama_asli || m.id}"? Gambar yang masih dipakai produk atau konten tidak bisa dihapus.`)) return;
    try {
      await api.deleteMedia(m.id);
      await muat();
    } catch (err) {
      window.alert(err.message || "Gagal menghapus gambar.");
    }
  }

  async function handleGantiBerkas(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    const id = targetGantiRef.current;
    targetGantiRef.current = null;
    if (!file || !id) return;
    const media = daftar.find((item) => item.id === id);
    if (!media) return;
    if (file.size > MAKS_MB * 1048576) {
      setErrorAksi(`File baru melebihi batas ${MAKS_MB} MB.`);
      setSuksesAksi("");
      return;
    }
    const jumlahDipakai = Number(media.jumlah_dipakai || 0);
    const konfirmasi = jumlahDipakai > 0
      ? `Ganti isi gambar “${media.nama_asli || `#${media.id}`}”? ${jumlahDipakai} penempatan yang sekarang memakai gambar ini akan otomatis menampilkan gambar baru.`
      : `Ganti isi gambar “${media.nama_asli || `#${media.id}`}”? ID dan nama gambar akan tetap dipertahankan.`;
    if (!window.confirm(konfirmasi)) return;

    setAksiMediaId(id);
    setErrorAksi("");
    setSuksesAksi("");
    try {
      await api.replaceMedia(id, file);
      setSuksesAksi(`Gambar “${media.nama_asli || `#${media.id}`}” berhasil diganti. Semua penempatannya tetap tertaut.`);
      setUkuranPiksel((sebelumnya) => {
        const berikutnya = { ...sebelumnya };
        delete berikutnya[id];
        return berikutnya;
      });
      await muat();
    } catch (err) {
      setErrorAksi(err.message || "Gambar gagal diganti.");
    } finally {
      setAksiMediaId(null);
    }
  }

  async function handleUbahNama(event, media) {
    event.preventDefault();
    const nama = namaEdit.trim();
    if (!nama) {
      setErrorAksi("Nama gambar tidak boleh kosong.");
      setSuksesAksi("");
      return;
    }

    setAksiMediaId(media.id);
    setErrorAksi("");
    setSuksesAksi("");
    try {
      const hasil = await api.renameMedia(media.id, nama);
      setUbahNamaId(null);
      setSuksesAksi(`Nama gambar berhasil diubah menjadi “${hasil.nama_asli}”.`);
      await muat();
    } catch (err) {
      setErrorAksi(err.message || "Nama gambar gagal diubah.");
    } finally {
      setAksiMediaId(null);
    }
  }

  async function handleSalin(m) {
    const alamat = new URL(urlMedia(m.url), window.location.origin).href;
    try {
      await navigator.clipboard.writeText(alamat);
      setTersalin(m.id);
      setTimeout(() => setTersalin(null), 1500);
    } catch {
      window.prompt("Salin alamat gambar:", alamat);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <FormPanel title="+ Unggah gambar" open={formOpen} onToggle={() => setFormOpen((v) => !v)}>
        <form onSubmit={handleUnggah} className="grid grid-cols-1 gap-4 sm:grid-cols-3 sm:items-end">
          <div className="sm:col-span-3">
            <Notice type="error">{errorUnggah}</Notice>
            <Notice type="success">{sukses}</Notice>
          </div>
          <div className="flex min-w-0 flex-col gap-2">
            <Field label={`File gambar (PNG, JPG, WebP, atau SVG; maks ${MAKS_MB} MB per file)`}>
              <input
                ref={inputBerkas}
                type="file"
                accept="image/png,image/jpeg,image/webp,image/svg+xml,.svg"
                multiple
                disabled={mengunggah}
                onChange={pilihBerkas}
                data-testid="input-berkas-media"
                className="w-full text-sm text-accentThrd file:mr-3 file:cursor-pointer file:rounded-lg file:border-0 file:bg-primary file:px-3 file:py-2 file:text-sm file:font-semibold file:text-white"
              />
              <span className="text-xs text-quaternary">
                Pilih hingga {MAKS_FILE} file sekaligus. Total ukuran maksimal {MAKS_TOTAL_MB} MB.
              </span>
            </Field>
            {berkas.length > 0 && (
              <div className="max-h-28 overflow-y-auto overscroll-contain rounded-lg border border-quaternary/15 bg-tertiary/20 p-2 text-xs text-quaternary">
                <p className="mb-1 font-semibold text-accentThrd">
                  {berkas.length} file dipilih · {formatUkuran(totalUkuran)}
                </p>
                {berkas.map((file, index) => (
                  <p key={`${file.name}-${file.size}-${index}`} className="truncate" title={file.name}>
                    {file.name} · {formatUkuran(file.size)}
                  </p>
                ))}
              </div>
            )}
          </div>
          <Field label="Teks alternatif (opsional, diterapkan ke semua file)">
            <Input value={alt} maxLength={250} disabled={mengunggah} onChange={(event) => setAlt(event.target.value)} placeholder="Contoh: Karung beras organik 5 kg" />
          </Field>
          <Button type="submit" disabled={mengunggah || berkas.length === 0}>
            {mengunggah ? "Mengunggah…" : `Unggah ${berkas.length || ""} gambar`}
          </Button>
          {mengunggah && (
            <div className="sm:col-span-3" aria-live="polite">
              <div className="mb-1 flex justify-between gap-3 text-xs text-quaternary">
                <span>{progres >= 100 ? "File terkirim, server sedang menyimpan…" : "Mengirim file…"}</span>
                <span className="font-semibold tabular-nums">{progres}%</span>
              </div>
              <div
                className="h-2 overflow-hidden rounded-full bg-quaternary/15"
                role="progressbar"
                aria-label="Progres unggah gambar"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={progres}
              >
                <div className="h-full rounded-full bg-primary transition-[width] duration-150" style={{ width: `${progres}%` }} />
              </div>
            </div>
          )}
        </form>
        <p className="mt-3 text-xs text-quaternary">
          File SVG akan dibersihkan dari skrip, event handler, dan referensi luar sebelum disimpan.
        </p>
        {hasilUnggah.length > 0 && (
          <div className="mt-4 rounded-lg border border-quaternary/15 p-3" aria-live="polite">
            <p className="mb-2 text-sm font-semibold text-accentThrd">Hasil unggah per file</p>
            <div className="max-h-48 space-y-2 overflow-y-auto overscroll-contain">
              {hasilUnggah.map((item, index) => (
                <div key={`${item.nama_asli}-${index}`} className="flex flex-wrap items-start justify-between gap-2 text-xs">
                  <span className="min-w-0 flex-1 break-all text-accentThrd">{item.nama_asli}</span>
                  {item.status === "berhasil" ? (
                    <span className="shrink-0 font-semibold text-secondary">Berhasil ✓</span>
                  ) : (
                    <span className="shrink-0 font-semibold text-red-600">Gagal: {item.pesan}</span>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </FormPanel>

      {loading && <p className="text-sm text-quaternary/70">Memuat gambar…</p>}
      {!loading && error && <p className="text-sm text-red-600">{error}</p>}
      {!loading && !error && daftar.length === 0 && <p className="text-sm text-quaternary/70">Belum ada gambar. Unggah gambar pertama di atas.</p>}

      <input
        ref={inputGantiBerkas}
        type="file"
        accept="image/png,image/jpeg,image/webp,image/svg+xml,.svg"
        className="sr-only"
        tabIndex={-1}
        aria-label="Pilih gambar pengganti"
        onChange={handleGantiBerkas}
      />
      <Notice>{errorAksi}</Notice>
      <Notice type="success">{suksesAksi}</Notice>

      <HapusSemuaButton rows={daftar} label="gambar media" onDelete={(m) => api.deleteMedia(m.id)} onDone={muat} warning="Gambar yang sedang dipakai konten atau produk tidak dapat dihapus." />
      <div className="grid content-start grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {daftar.map((m) => (
          <article key={m.id} className="overflow-hidden rounded-xl border border-quaternary/20 bg-white shadow-sm">
            <button type="button" onClick={() => setPratinjauId(m.id)} className="block w-full cursor-zoom-in text-left" aria-label={`Lihat pratinjau ${m.nama_asli || `gambar ${m.id}`}`}>
              <GambarMedia media={m} className="latar-papan aspect-[4/3] w-full border-0 border-b border-slate-300" onLoadSize={(ukuran) => setUkuranPiksel((sebelumnya) => ({ ...sebelumnya, [m.id]: ukuran }))} />
            </button>
            <div className="space-y-2 p-3 text-xs text-slate-700">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="rounded bg-slate-100 px-2 py-1 font-semibold text-slate-800">{jenisMedia(m)}</span>
                {Number(m.jumlah_dipakai || 0) > 0 ? (
                  <span className="rounded bg-amber-100 px-2 py-1 font-semibold text-amber-900">Dipakai · {m.jumlah_dipakai}</span>
                ) : (
                  <span className="rounded bg-slate-100 px-2 py-1 font-semibold text-slate-600">Belum dipakai</span>
                )}
              </div>
              <p className="break-words font-semibold text-slate-900" title={m.nama_asli || ""}>#{m.id} · {m.nama_asli || "tanpa nama"}</p>
              <p>{formatUkuran(m.ukuran_byte)} · {ukuranPiksel[m.id] || "Dimensi memuat…"}</p>
              <p>Diunggah: {formatTanggal(m.tanggal)}</p>
              {m.alt_text && <p className="line-clamp-2">Alt: {m.alt_text}</p>}
              {m.dipakai_di?.length > 0 && <div className="rounded-md bg-amber-50 p-2 text-amber-950"><p className="mb-1 font-semibold">Dipakai di:</p><ul className="list-inside list-disc space-y-0.5">{m.dipakai_di.slice(0, 4).map((tempat) => <li key={tempat} className="break-words">{tempat}</li>)}</ul>{m.dipakai_di.length > 4 && <p className="mt-1">+{m.dipakai_di.length - 4} lokasi lainnya</p>}</div>}
              {ubahNamaId === m.id && (
                <form onSubmit={(event) => void handleUbahNama(event, m)} className="space-y-2 rounded-lg border border-quaternary/15 bg-neutral-50 p-3">
                  <label className="flex flex-col gap-1 font-semibold text-accentThrd">
                    Nama gambar
                    <Input autoFocus value={namaEdit} maxLength={245} disabled={aksiMediaId !== null} onChange={(event) => setNamaEdit(event.target.value)} />
                  </label>
                  <p className="text-[11px] leading-4 text-quaternary">Ekstensi file dipertahankan. Nama yang sudah dipakai otomatis diberi nomor, misalnya “foto (1).jpg”. Alamat dan penempatan foto tidak berubah.</p>
                  <div className="flex flex-wrap gap-2">
                    <Button type="submit" disabled={aksiMediaId !== null}>{aksiMediaId === m.id ? "Menyimpan…" : "Simpan nama"}</Button>
                    <Button type="button" variant="ghost" disabled={aksiMediaId !== null} onClick={() => { setUbahNamaId(null); setNamaEdit(""); }}>Batal</Button>
                  </div>
                </form>
              )}
              <div className="flex flex-wrap items-center gap-3 border-t border-slate-100 pt-2">
                <button type="button" onClick={() => setPratinjauId(m.id)} className="cursor-pointer font-semibold text-primary hover:underline">Pratinjau</button>
                <button type="button" onClick={() => handleSalin(m)} className="cursor-pointer font-semibold text-secondary hover:underline">
                  {tersalin === m.id ? "Tersalin ✓" : "Salin alamat"}
                </button>
                <button type="button" disabled={aksiMediaId !== null} onClick={() => { targetGantiRef.current = m.id; inputGantiBerkas.current?.click(); }} className="min-h-10 cursor-pointer font-semibold text-primary hover:underline disabled:cursor-wait disabled:opacity-50">
                  {aksiMediaId === m.id ? "Memproses…" : "Ganti gambar"}
                </button>
                <button type="button" disabled={aksiMediaId !== null} onClick={() => { setUbahNamaId(m.id); setNamaEdit((m.nama_asli || "gambar").replace(/\.[^.]+$/, "")); setErrorAksi(""); setSuksesAksi(""); }} className="min-h-10 cursor-pointer font-semibold text-primary hover:underline disabled:cursor-wait disabled:opacity-50">Ubah nama</button>
                <button type="button" disabled={aksiMediaId !== null} onClick={() => handleHapus(m)} className="cursor-pointer font-semibold text-red-700 hover:underline disabled:cursor-wait disabled:opacity-50">Hapus</button>
              </div>
            </div>
          </article>
        ))}
      </div>
      <PratinjauMedia media={daftar.find((m) => m.id === pratinjauId)} daftar={daftar} onClose={() => setPratinjauId(null)} onChange={setPratinjauId} />
    </div>
  );
}
