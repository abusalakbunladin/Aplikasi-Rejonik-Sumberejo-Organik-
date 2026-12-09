import { useEffect, useRef, useState } from "react";
import { urlMedia } from "../../lib/apiBase.js";
import { formatUkuranMedia, jenisDokumen } from "./mediaUtils.js";

const BATAS_DOKUMEN_BYTE = 10 * 1024 * 1024;
const TIPE_DITERIMA = "application/pdf,image/png,image/jpeg,image/webp";

export default function PilihDokumen({ label, value = null, dokumen = null, onChange, onUnggah }) {
  const inputRef = useRef(null);
  const [sibuk, setSibuk] = useState(false);
  const [galat, setGalat] = useState("");
  const [pratinjau, setPratinjau] = useState({ url: "", src: "" });
  const [pratinjauLokal, setPratinjauLokal] = useState(null);
  const idDokumen = value == null || value === "" ? null : Number(value);
  const mime = dokumen?.mime || dokumen?.dokumen_mime || "";
  const nama = dokumen?.nama_asli || dokumen?.dokumen_nama || "";
  const ukuran = dokumen?.ukuran_byte ?? dokumen?.dokumen_ukuran ?? 0;
  const url = dokumen?.url_unduh || dokumen?.dokumen_url || "";
  const jenis = jenisDokumen(mime);
  const gambar = mime.startsWith("image/");

  useEffect(() => {
    let objectUrl = "";
    const controller = new AbortController();
    if (gambar && url && pratinjauLokal?.url !== url) {
      fetch(urlMedia(url), { credentials: "include", signal: controller.signal })
        .then((response) => {
          if (!response.ok) throw new Error("Pratinjau tidak tersedia");
          return response.blob();
        })
        .then((blob) => {
          objectUrl = URL.createObjectURL(blob);
          setPratinjau({ url, src: objectUrl });
        })
        .catch((error) => {
          if (error.name !== "AbortError") setPratinjau({ url, src: "" });
        });
    }
    return () => {
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [gambar, url, pratinjauLokal?.url]);

  useEffect(() => () => {
    if (pratinjauLokal?.src) URL.revokeObjectURL(pratinjauLokal.src);
  }, [pratinjauLokal]);

  const sumberPratinjau = pratinjauLokal?.url === url
    ? pratinjauLokal.src
    : pratinjau.url === url ? pratinjau.src : "";

  async function pilihFile(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (file.size > BATAS_DOKUMEN_BYTE) {
      setGalat(`Ukuran file melebihi batas 10 MB: ${file.name}`);
      return;
    }
    if (!onUnggah) {
      setGalat("Fitur unggah dokumen tidak tersedia saat ini.");
      return;
    }
    setSibuk(true);
    setGalat("");
    try {
      const hasil = await onUnggah(file);
      if (file.type.startsWith("image/") && hasil.url_unduh) {
        setPratinjauLokal({ url: hasil.url_unduh, src: URL.createObjectURL(file) });
      } else {
        setPratinjauLokal(null);
      }
      onChange?.(hasil.id, hasil);
    } catch (error) {
      setGalat(error.message || "Gagal mengunggah dokumen.");
    } finally {
      setSibuk(false);
    }
  }

  function kosongkan() {
    if (sibuk) return;
    setGalat("");
    setPratinjauLokal(null);
    onChange?.(null, null);
  }

  return (
    <div className="md:col-span-2 space-y-2">
      <span className="block text-sm font-medium text-primary">{label}</span>
      <div className="flex flex-col gap-3 rounded-lg border border-quaternary/20 bg-white p-3 sm:flex-row sm:items-center">
        {gambar && sumberPratinjau ? (
          <img src={sumberPratinjau} alt={`Pratinjau ${nama || "dokumen"}`} className="h-20 w-20 shrink-0 rounded-md border border-slate-200 bg-slate-50 object-contain p-1" />
        ) : (
          <div className="flex h-20 w-20 shrink-0 items-center justify-center rounded-md border border-slate-200 bg-slate-50 text-xs font-bold text-primary" aria-hidden="true">
            {idDokumen ? jenis : "—"}
          </div>
        )}
        <div className="min-w-0 flex-1">
          {idDokumen ? (
            <>
              <div className="mb-1 flex flex-wrap items-center gap-2">
                <span className="rounded bg-primary/10 px-2 py-0.5 text-[10px] font-bold text-primary">{jenis}</span>
                <span className="text-xs text-quaternary">{formatUkuranMedia(ukuran)}</span>
              </div>
              <p className="truncate text-sm font-medium text-primary" title={nama}>{nama || `Dokumen #${idDokumen}`}</p>
            </>
          ) : <p className="text-sm text-quaternary">Belum ada file</p>}
          <p className="mt-1 text-xs text-quaternary">PDF, PNG, JPG, atau WebP · Maksimal 10 MB</p>
        </div>
        <div className="flex shrink-0 flex-wrap gap-2">
          <input ref={inputRef} type="file" accept={TIPE_DITERIMA} className="sr-only" onChange={pilihFile} aria-label={`Pilih file dokumen untuk ${label}`} />
          <button type="button" onClick={() => inputRef.current?.click()} disabled={sibuk} aria-label={idDokumen ? `Ganti ${label}` : `Unggah ${label}`} className="rounded-lg border border-primary/30 px-3 py-2 text-xs font-semibold text-primary hover:bg-primary/5 disabled:cursor-wait disabled:opacity-50">
            {sibuk ? "Mengunggah…" : idDokumen ? "Ganti" : "Unggah"}
          </button>
          {idDokumen && <button type="button" onClick={kosongkan} disabled={sibuk} aria-label={`Kosongkan ${label}`} className="rounded-lg border border-red-200 px-3 py-2 text-xs font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50">Kosongkan</button>}
        </div>
      </div>
      {galat && <p role="alert" className="text-xs font-medium text-red-700">{galat}</p>}
    </div>
  );
}
