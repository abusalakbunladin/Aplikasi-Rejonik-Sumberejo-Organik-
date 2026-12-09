import { useEffect, useMemo, useRef, useState } from "react";
import { urlMedia } from "../../lib/apiBase.js";
import { filterUrutMedia, formatUkuranMedia, jenisMedia } from "./mediaUtils.js";
import ModalDasar from "./ModalDasar.jsx";

const BATAS_TAMPIL = 60;

export function GambarMedia({ media, className = "", alt, onLoadSize, fit = "contain" }) {
  const [status, setStatus] = useState({ id: media?.id, memuat: true, galat: false });
  const statusSaatIni = status.id === media?.id ? status : { memuat: true, galat: false };

  if (!media?.url) {
    return <div className={`flex items-center justify-center bg-slate-100 p-3 text-center text-xs text-slate-600 ${className}`}>Tidak ada gambar dipilih</div>;
  }

  return (
    <div className={`relative flex items-center justify-center overflow-hidden border border-slate-300 bg-white ${className}`}>
      {statusSaatIni.memuat && !statusSaatIni.galat && <div className="absolute inset-0 animate-pulse bg-slate-200" aria-label="Memuat gambar" />}
      {statusSaatIni.galat ? (
        <span className="z-10 px-3 text-center text-xs font-medium text-red-700">Gambar tidak bisa dimuat</span>
      ) : (
        <img
          src={urlMedia(media.url)}
          alt={alt ?? media.alt_text ?? media.nama_asli ?? ""}
          loading="lazy"
          decoding="async"
          onLoad={(event) => {
            setStatus({ id: media.id, memuat: false, galat: false });
            onLoadSize?.(`${event.currentTarget.naturalWidth} × ${event.currentTarget.naturalHeight} px`);
          }}
          onError={() => setStatus({ id: media.id, memuat: false, galat: true })}
          className={`relative z-[1] h-full w-full p-2 ${fit === "cover" ? "object-cover" : "object-contain"}`}
        />
      )}
    </div>
  );
}

export function PratinjauMedia({ media, daftar = [], onClose, onChange }) {
  const [dimensi, setDimensi] = useState({ id: null, teks: "" });
  const ukuranPiksel = dimensi.id === media?.id ? dimensi.teks : "";
  const indeks = daftar.findIndex((item) => item.id === media?.id);
  const tombolTutupRef = useRef(null);

  const tampilkan = (arah) => {
    if (!daftar.length || !onChange) return;
    const berikutnya = (Math.max(indeks, 0) + arah + daftar.length) % daftar.length;
    onChange(daftar[berikutnya].id);
  };

  useEffect(() => {
    if (!media) return undefined;
    const keydown = (event) => {
      if ((event.key === "ArrowLeft" || event.key === "ArrowRight") && daftar.length > 1) {
        event.preventDefault();
        tampilkan(event.key === "ArrowLeft" ? -1 : 1);
      }
    };
    window.addEventListener("keydown", keydown);
    return () => window.removeEventListener("keydown", keydown);
    // tampilkan memakai indeks dan daftar terbaru dari render ini.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [media?.id, indeks, daftar, onChange]);

  if (!media) return null;

  return (
    <ModalDasar
      terbuka={Boolean(media)}
      onTutup={onClose}
      label="Pratinjau gambar"
      fokusAwalRef={tombolTutupRef}
      lebar="max-w-6xl"
      zIndex="z-[90]"
      kelasBadan="flex min-h-0 flex-1 items-center overflow-y-auto overscroll-contain bg-slate-100 p-3 sm:p-5"
      header={(
        <div className="flex items-center justify-between gap-3 px-4 py-3">
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-slate-900" title={media.nama_asli || ""}>{media.nama_asli || `Gambar #${media.id}`}</p>
            <p className="text-xs text-slate-600">#{media.id} · {jenisMedia(media)} · {formatUkuranMedia(media.ukuran_byte)}{ukuranPiksel ? ` · ${ukuranPiksel}` : ""}</p>
          </div>
          <button ref={tombolTutupRef} type="button" onClick={onClose} className="rounded-lg px-3 py-2 text-xl leading-none text-slate-700 hover:bg-slate-100" aria-label="Tutup pratinjau">×</button>
        </div>
      )}
      footer={(
        <div className="flex items-center justify-between gap-3 px-4 py-3">
          <button type="button" onClick={() => tampilkan(-1)} disabled={daftar.length < 2} className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-800 disabled:opacity-40">← Sebelumnya</button>
          <span className="text-center text-xs text-slate-600">{indeks >= 0 ? `${indeks + 1} dari ${daftar.length}` : "Pratinjau"}</span>
          <button type="button" onClick={() => tampilkan(1)} disabled={daftar.length < 2} className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-800 disabled:opacity-40">Berikutnya →</button>
        </div>
      )}
    >
      <GambarMedia media={media} className="latar-papan mx-auto h-[min(56dvh,56vh)] min-h-32 w-full max-w-5xl rounded-lg" onLoadSize={(teks) => setDimensi({ id: media.id, teks })} />
    </ModalDasar>
  );
}

export default function PilihGambar({ media = [], value = null, onChange, onUnggah, label = "Gambar", allowClear = true }) {
  const [terbuka, setTerbuka] = useState(false);
  const [sorotId, setSorotId] = useState(value ? Number(value) : null);
  const [pencarian, setPencarian] = useState("");
  const [jenis, setJenis] = useState("Semua");
  const [belumDipakai, setBelumDipakai] = useState(false);
  const [urutan, setUrutan] = useState("terbaru");
  const [batas, setBatas] = useState(BATAS_TAMPIL);
  const [unggahTerbuka, setUnggahTerbuka] = useState(false);
  const [alt, setAlt] = useState("");
  const [sibuk, setSibuk] = useState(false);
  const [galat, setGalat] = useState("");
  const [dimensiSorot, setDimensiSorot] = useState({ id: null, teks: "" });
  const [dimensiKartu, setDimensiKartu] = useState({});
  const [lihatId, setLihatId] = useState(null);
  const ukuranPiksel = dimensiSorot.id === sorotId ? dimensiSorot.teks : "";
  const [lightbox, setLightbox] = useState(false);
  const pemicuRef = useRef(null);
  const pencarianRef = useRef(null);
  const valueId = value === "" || value == null ? null : Number(value);
  const mediaTerpilih = media.find((item) => item.id === valueId);
  const mediaSorot = media.find((item) => item.id === sorotId) || null;
  const hasil = useMemo(() => filterUrutMedia(media, { pencarian, jenis, belumDipakai, urutan }), [media, pencarian, jenis, belumDipakai, urutan]);
  const hasilTampil = hasil.slice(0, batas);
  const labelJenis = jenisMedia(mediaSorot);

  function buka() {
    setSorotId(valueId ?? (media[0]?.id ?? null));
    setPencarian("");
    setJenis("Semua");
    setBelumDipakai(false);
    setUrutan("terbaru");
    setBatas(BATAS_TAMPIL);
    setGalat("");
    setTerbuka(true);
  }

  function tutup() {
    setTerbuka(false);
    setLightbox(false);
  }

  function gunakanGambar(id = sorotId) {
    if (id == null) return;
    onChange?.(Number(id));
    tutup();
  }

  async function unggah(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      setGalat(`Ukuran file melebihi batas 5 MB: ${file.name}`);
      return;
    }
    if (!onUnggah) {
      setGalat("Fitur unggah tidak tersedia di bagian ini. Unggah melalui menu Media (Gambar).");
      return;
    }
    setSibuk(true);
    setGalat("");
    try {
      const baru = await onUnggah(file, alt.trim());
      setSorotId(baru.id);
      setPencarian("");
      setJenis("Semua");
      setBelumDipakai(false);
      setUrutan("terbaru");
      setUnggahTerbuka(false);
    } catch (error) {
      setGalat(error.message || "Gagal mengunggah gambar.");
    } finally {
      setSibuk(false);
    }
  }


  useEffect(() => {
    if (!terbuka || lightbox) return undefined;
    const keydown = (event) => {
      if (["ArrowDown", "ArrowUp", "ArrowLeft", "ArrowRight"].includes(event.key)) {
        const target = event.target;
        if (target instanceof HTMLInputElement || target instanceof HTMLSelectElement || target instanceof HTMLTextAreaElement) return;
        if (!hasil.length) return;
        event.preventDefault();
        const sekarang = hasil.findIndex((item) => item.id === sorotId);
        const arah = event.key === "ArrowDown" || event.key === "ArrowRight" ? 1 : -1;
        const berikutnya = (Math.max(sekarang, 0) + arah + hasil.length) % hasil.length;
        setSorotId(hasil[berikutnya].id);
      }
    };
    window.addEventListener("keydown", keydown);
    return () => window.removeEventListener("keydown", keydown);
  }, [terbuka, lightbox, hasil, sorotId]);

  return (
    <div className="min-w-0">
      <div className="mb-1 text-sm font-medium text-accentThrd">{label}</div>
      <div className="flex min-w-0 flex-wrap items-center gap-3 rounded-lg border border-quaternary/25 bg-white p-2.5">
        <button type="button" onClick={() => mediaTerpilih && setLihatId(mediaTerpilih.id)} disabled={!mediaTerpilih} aria-label="Perbesar pratinjau gambar yang terpasang" className="shrink-0 cursor-zoom-in rounded-md disabled:cursor-default">
          <GambarMedia media={mediaTerpilih} className="latar-papan h-20 w-24 rounded-md" />
        </button>
        <button ref={pemicuRef} type="button" onClick={buka} className="min-w-0 flex-1 cursor-pointer rounded-md text-left outline-offset-2 focus-visible:outline-2 focus-visible:outline-primary" aria-haspopup="dialog">
          <span className="block break-words text-sm font-semibold text-slate-900">{mediaTerpilih?.nama_asli || (mediaTerpilih ? `Gambar #${mediaTerpilih.id}` : "Belum ada gambar")}</span>
          <span className="mt-1 block text-xs text-slate-600">{mediaTerpilih ? `#${mediaTerpilih.id} · ${jenisMedia(mediaTerpilih)} · ${formatUkuranMedia(mediaTerpilih.ukuran_byte)}` : "Pilih dari galeri media"}</span>
          <span className="mt-1 block text-xs font-semibold text-primary">{mediaTerpilih ? "Klik untuk mengganti gambar" : "Pilih gambar"}</span>
        </button>
        <div className="flex shrink-0 flex-wrap gap-2">
          <button type="button" onClick={buka} className="rounded-lg bg-primary px-3 py-2 text-sm font-semibold text-white hover:bg-secondary">{mediaTerpilih ? "Ganti" : "Pilih gambar"}</button>
          {allowClear && <button type="button" onClick={() => onChange?.(null)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">{valueId != null ? "Kosongkan" : "Tanpa gambar"}</button>}
        </div>
      </div>
      <PratinjauMedia media={media.find((item) => item.id === lihatId)} daftar={media} onClose={() => setLihatId(null)} onChange={setLihatId} />

      <ModalDasar
        terbuka={terbuka}
        onTutup={tutup}
        sibuk={sibuk}
        judulId="judul-pilih-gambar"
        fokusAwalRef={pencarianRef}
        lebar="max-w-6xl"
        zIndex="z-[70]"
        kelasBadan="flex min-h-0 flex-1 flex-col overflow-y-auto overscroll-contain p-0"
        header={(
          <div className="flex items-center justify-between gap-3 px-4 py-3 sm:px-5">
            <div>
              <h3 id="judul-pilih-gambar" className="font-semibold text-slate-900">Pilih gambar</h3>
              <p className="text-xs text-slate-600">Sorot gambar untuk melihat detail, lalu konfirmasi pilihan.</p>
            </div>
            <button type="button" onClick={tutup} disabled={sibuk} aria-label="Tutup" className="rounded-lg px-3 py-2 text-2xl leading-none text-slate-700 hover:bg-slate-100 disabled:opacity-50">×</button>
          </div>
        )}
        footer={(
          <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 px-4 py-3">
            <p className="text-xs text-slate-600">Klik dua kali kartu untuk langsung memilih.</p>
            <div className="flex gap-2">
              <button type="button" onClick={tutup} disabled={sibuk} className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50">Batal</button>
              <button type="button" onClick={() => gunakanGambar()} disabled={!mediaSorot || sibuk} className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-secondary disabled:cursor-not-allowed disabled:opacity-40">Gunakan gambar ini</button>
            </div>
          </div>
        )}
      >
            <div className="shrink-0 border-b border-slate-200 bg-slate-50 px-3 py-2 sm:px-4">
              <div className="flex flex-wrap items-center gap-2">
                <button type="button" onClick={() => setUnggahTerbuka((b) => !b)} aria-expanded={unggahTerbuka} className="rounded-lg border border-primary/30 px-3 py-2 text-xs font-semibold text-primary hover:bg-primary/5">{unggahTerbuka ? "Tutup unggah" : "+ Unggah gambar baru"}</button>
                <span className="text-xs text-slate-600">PNG, JPG, WebP, atau SVG · maksimal 5 MB</span>
                <span className="ml-auto text-xs font-medium text-slate-700">{hasil.length} dari {media.length} gambar</span>
              </div>
              {unggahTerbuka && (
                <div className="mt-2 grid gap-2 rounded-lg border border-slate-200 bg-white p-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-end">
                  <label className="block text-xs font-medium text-slate-700">Teks alternatif (alt)
                    <input value={alt} onChange={(event) => setAlt(event.target.value)} maxLength={255} placeholder="Mis. Beras Original" className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900 outline-none focus:border-primary focus:ring-2 focus:ring-primary/20" />
                  </label>
                  <label className={`inline-flex cursor-pointer items-center justify-center rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-secondary ${sibuk ? "pointer-events-none opacity-50" : ""}`}>
                    {sibuk ? "Mengunggah…" : "Pilih file…"}
                    <input type="file" accept="image/png,image/jpeg,image/webp,image/svg+xml,.svg" className="sr-only" onChange={unggah} disabled={sibuk} />
                  </label>
                </div>
              )}
              {galat && <p role="alert" className="mt-2 text-xs font-medium text-red-700">{galat}</p>}
            </div>

            <div className="pemilih-gambar-grid">
              <section className="pemilih-gambar-daftar border-b border-slate-200 md:border-b-0 md:border-r" aria-label="Daftar gambar">
                <div className="shrink-0 space-y-2 border-b border-slate-200 p-3">
                  <input ref={pencarianRef} value={pencarian} onChange={(event) => { setPencarian(event.target.value); setBatas(BATAS_TAMPIL); }} placeholder="Cari nama file atau teks alt…" aria-label="Cari gambar" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 outline-none focus:border-primary focus:ring-2 focus:ring-primary/20" />
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                    <select value={jenis} onChange={(event) => { setJenis(event.target.value); setBatas(BATAS_TAMPIL); }} aria-label="Filter jenis gambar" className="min-w-0 rounded-lg border border-slate-300 px-2 py-2 text-xs text-slate-800">
                      {["Semua", "PNG", "JPG", "WebP", "SVG"].map((item) => <option key={item} value={item}>{item === "Semua" ? "Semua jenis" : item}</option>)}
                    </select>
                    <select value={urutan} onChange={(event) => setUrutan(event.target.value)} aria-label="Urutkan gambar" className="min-w-0 rounded-lg border border-slate-300 px-2 py-2 text-xs text-slate-800">
                      <option value="terbaru">Terbaru</option><option value="terlama">Terlama</option><option value="nama">Nama A–Z</option><option value="ukuran">Ukuran terbesar</option>
                    </select>
                    <label className="col-span-2 flex items-center gap-2 text-xs text-slate-700 sm:col-span-1"><input type="checkbox" checked={belumDipakai} onChange={(event) => { setBelumDipakai(event.target.checked); setBatas(BATAS_TAMPIL); }} /> Belum dipakai</label>
                  </div>
                </div>
                <div className="pemilih-gambar-daftar-isi min-h-0 flex-1 p-3">
                  {hasil.length === 0 ? (
                    <div className="flex h-full min-h-40 flex-col items-center justify-center gap-2 text-center">
                      <p className="text-sm font-semibold text-slate-800">Tidak ada gambar yang cocok</p>
                      <p className="text-xs text-slate-600">Coba ubah kata pencarian atau filter.</p>
                      <button type="button" onClick={() => { setPencarian(""); setJenis("Semua"); setBelumDipakai(false); setUrutan("terbaru"); }} className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-800">Reset filter</button>
                    </div>
                  ) : (
                    <div className="grid content-start auto-rows-max grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-4">
                      {hasilTampil.map((item) => {
                        const aktif = item.id === sorotId;
                        const saatIni = item.id === valueId;
                        return (
                          <button key={item.id} type="button" aria-pressed={aktif} aria-label={`${item.nama_asli || `Gambar ${item.id}`}, ${formatUkuranMedia(item.ukuran_byte)}, ${jenisMedia(item)}`} onClick={() => setSorotId(item.id)} onDoubleClick={() => gunakanGambar(item.id)} className={`flex min-h-[168px] min-w-0 shrink-0 flex-col rounded-lg border-2 p-1.5 text-left transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary ${aktif ? "border-primary bg-green-50 ring-2 ring-primary/25" : "border-slate-200 bg-white hover:border-slate-400"}`}>
                            <GambarMedia media={item} className="latar-papan aspect-[4/3] w-full shrink-0 rounded-md" onLoadSize={(teks) => setDimensiKartu((sebelumnya) => ({ ...sebelumnya, [item.id]: teks }))} />
                            <span className="mt-1.5 line-clamp-2 min-h-8 w-full break-words text-[11px] font-semibold leading-4 text-slate-900" title={item.nama_asli || "tanpa nama"}>{item.nama_asli || `Gambar #${item.id}`}</span>
                            <span className="mt-1 flex w-full flex-wrap items-center gap-1 text-[10px] text-slate-600"><span>#{item.id}</span><span>·</span><span>{formatUkuranMedia(item.ukuran_byte)}</span></span>
                            <span className="mt-0.5 block w-full text-[10px] text-slate-600">{dimensiKartu[item.id] || "Dimensi memuat…"}</span>
                            <span className="mt-1 flex w-full flex-wrap gap-1">
                              <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[9px] font-semibold text-slate-700">{jenisMedia(item)}</span>
                              {saatIni && <span className="rounded bg-primary px-1.5 py-0.5 text-[9px] font-semibold text-white">✓ Terpilih saat ini</span>}
                              {Number(item.jumlah_dipakai ?? item.dipakai_di?.length ?? 0) > 0 && <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[9px] font-semibold text-amber-900">Dipakai</span>}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  )}
                  {hasil.length > batas && <button type="button" onClick={() => setBatas((jumlah) => jumlah + BATAS_TAMPIL)} className="mt-3 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50">Muat lebih banyak ({hasil.length - batas} tersisa)</button>}
                </div>
              </section>

              <aside className="pemilih-gambar-aside flex min-h-0 flex-col bg-slate-50 p-3 sm:p-4" aria-label="Pratinjau gambar terpilih">
                <div className="mb-2 flex items-center justify-between gap-2">
                  <h4 className="text-sm font-semibold text-slate-900">Pratinjau</h4>
                  {mediaSorot && <span className="rounded bg-slate-200 px-2 py-1 text-[10px] font-semibold text-slate-700">{labelJenis}</span>}
                </div>
                {mediaSorot ? (
                  <>
                    <GambarMedia media={mediaSorot} className="latar-papan h-48 w-full shrink-0 rounded-lg sm:h-56" onLoadSize={(teks) => setDimensiSorot({ id: mediaSorot.id, teks })} />
                    <button type="button" onClick={() => setLightbox(true)} className="mt-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-100">Perbesar gambar</button>
                    <dl className="mt-3 grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-2 text-xs">
                      <dt className="text-slate-500">Nama file</dt><dd className="break-all font-medium text-slate-900">{mediaSorot.nama_asli || "tanpa nama"}</dd>
                      <dt className="text-slate-500">ID</dt><dd className="font-medium text-slate-900">#{mediaSorot.id}</dd>
                      <dt className="text-slate-500">Jenis</dt><dd className="font-medium text-slate-900">{labelJenis}</dd>
                      <dt className="text-slate-500">Ukuran file</dt><dd className="font-medium text-slate-900">{formatUkuranMedia(mediaSorot.ukuran_byte)}</dd>
                      <dt className="text-slate-500">Ukuran piksel</dt><dd className="font-medium text-slate-900">{ukuranPiksel || "Memuat…"}</dd>
                      <dt className="text-slate-500">Tanggal unggah</dt><dd className="font-medium text-slate-900">{mediaSorot.tanggal ? new Date(mediaSorot.tanggal).toLocaleString("id-ID") : "—"}</dd>
                      <dt className="text-slate-500">Teks alt</dt><dd className="break-words font-medium text-slate-900">{mediaSorot.alt_text || "Belum diisi"}</dd>
                      <dt className="text-slate-500">Dipakai di</dt><dd className="font-medium text-slate-900">{mediaSorot.dipakai_di?.length ? mediaSorot.dipakai_di.join("; ") : "Belum dipakai"}</dd>
                    </dl>
                  </>
                ) : <p className="py-8 text-center text-xs text-slate-600">Pilih gambar dari daftar untuk melihat pratinjau.</p>}
              </aside>
            </div>

          {lightbox && <PratinjauMedia media={mediaSorot} daftar={hasil} onClose={() => setLightbox(false)} onChange={setSorotId} />}
      </ModalDasar>
    </div>
  );
}
