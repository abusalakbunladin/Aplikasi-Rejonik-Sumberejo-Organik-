import { useCallback, useEffect, useState } from "react";
import * as api from "../api.js";
import { Button, Notice } from "../components/ui.jsx";
import { formatTanggal, cx } from "../utils.js";
import { linkWhatsApp } from "../../lib/konten.js";

// Email -> mailto:, nomor HP/WA -> tautan WhatsApp. Selain itu hanya teks.
function tautanKontak(kontak) {
  if (kontak.includes("@")) return { href: `mailto:${kontak}`, label: "Balas lewat email" };
  const wa = linkWhatsApp(kontak);
  return wa ? { href: wa, label: "Balas lewat WhatsApp" } : null;
}

function KartuPesan({ pesan, terbuka, onToggle, onTandai, onHapus, sibuk }) {
  const tautan = tautanKontak(pesan.kontak);
  return (
    <article className={cx("rounded-lg border bg-white", pesan.sudah_dibaca ? "border-quaternary/15" : "border-secondary/50 shadow-sm")}>
      <button type="button" onClick={onToggle} className="flex w-full cursor-pointer items-start gap-3 p-4 text-left" aria-expanded={terbuka}>
        <span
          aria-label={pesan.sudah_dibaca ? "Sudah dibaca" : "Belum dibaca"}
          className={cx("mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full", pesan.sudah_dibaca ? "bg-quaternary/20" : "bg-secondary")}
        />
        <span className="min-w-0 flex-1">
          <span className="flex flex-wrap items-baseline justify-between gap-x-4">
            <span className={cx("text-sm text-accentThrd", !pesan.sudah_dibaca && "font-bold")}>{pesan.nama}</span>
            <span className="text-xs text-quaternary/70">{formatTanggal(pesan.tanggal)}</span>
          </span>
          {pesan.subjek && <span className="block text-sm font-medium text-primary">{pesan.subjek}</span>}
          {!terbuka && <span className="block truncate text-sm text-quaternary/80">{pesan.pesan}</span>}
        </span>
      </button>

      {terbuka && (
        <div className="space-y-3 border-t border-quaternary/10 px-4 pt-3 pb-4">
          <p className="text-sm whitespace-pre-line text-accentThrd">{pesan.pesan}</p>
          <p className="text-sm text-quaternary">
            Kontak: <span className="font-medium text-accentThrd">{pesan.kontak}</span>
          </p>
          <div className="flex flex-wrap gap-2">
            {tautan && (
              <a
                href={tautan.href}
                target="_blank"
                rel="noopener noreferrer"
                className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-secondary"
              >
                {tautan.label}
              </a>
            )}
            <Button variant="ghost" disabled={sibuk} onClick={() => onTandai(pesan, !pesan.sudah_dibaca)}>
              {pesan.sudah_dibaca ? "Tandai belum dibaca" : "Tandai sudah dibaca"}
            </Button>
            <Button variant="danger" disabled={sibuk} onClick={() => onHapus(pesan)}>
              Hapus
            </Button>
          </div>
        </div>
      )}
    </article>
  );
}

export default function PesanMasuk() {
  const [pesan, setPesan] = useState([]);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [hanyaBaru, setHanyaBaru] = useState(false);
  const [terbuka, setTerbuka] = useState(null);
  const [sibuk, setSibuk] = useState(false);

  const muat = useCallback(async () => {
    setMemuat(true);
    setGalat("");
    try {
      setPesan(await api.getPesanKontak());
    } catch (e) {
      setGalat(e.message);
    } finally {
      setMemuat(false);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- pemuatan awal data halaman
    muat();
  }, [muat]);

  async function tandai(p, sudah) {
    setSibuk(true);
    try {
      const baru = await api.tandaiPesanKontak(p.id, sudah);
      setPesan((daftar) => daftar.map((x) => (x.id === baru.id ? baru : x)));
    } catch (e) {
      setGalat(e.message);
    } finally {
      setSibuk(false);
    }
  }

  async function bukaPesan(p) {
    const buka = terbuka !== p.id;
    setTerbuka(buka ? p.id : null);
    if (buka && !p.sudah_dibaca) await tandai(p, true); // membuka pesan = sudah dibaca
  }

  async function hapus(p) {
    if (!window.confirm(`Hapus pesan dari ${p.nama}? Tindakan ini tidak bisa dibatalkan.`)) return;
    setSibuk(true);
    try {
      await api.hapusPesanKontak(p.id);
      setPesan((daftar) => daftar.filter((x) => x.id !== p.id));
      setTerbuka(null);
    } catch (e) {
      setGalat(e.message);
    } finally {
      setSibuk(false);
    }
  }

  const belumDibaca = pesan.filter((p) => !p.sudah_dibaca).length;
  const tampil = hanyaBaru ? pesan.filter((p) => !p.sudah_dibaca) : pesan;

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-quaternary">
          Pesan dari formulir di halaman Kontak. {pesan.length ? `${pesan.length} pesan, ${belumDibaca} belum dibaca.` : ""}
        </p>
        <div className="flex gap-2">
          <Button variant={hanyaBaru ? "primary" : "ghost"} onClick={() => setHanyaBaru((v) => !v)}>
            Hanya yang belum dibaca
          </Button>
          <Button variant="ghost" onClick={muat} disabled={memuat}>
            Muat ulang
          </Button>
        </div>
      </div>

      <Notice>{galat}</Notice>
      {memuat && <p className="py-8 text-center text-quaternary/70">Memuat pesan…</p>}
      {!memuat && !galat && tampil.length === 0 && (
        <p className="rounded-lg border border-quaternary/15 bg-white py-10 text-center text-quaternary/70">
          {hanyaBaru ? "Tidak ada pesan yang belum dibaca." : "Belum ada pesan masuk."}
        </p>
      )}
      <div className="space-y-3">
        {tampil.map((p) => (
          <KartuPesan
            key={p.id}
            pesan={p}
            terbuka={terbuka === p.id}
            onToggle={() => bukaPesan(p)}
            onTandai={tandai}
            onHapus={hapus}
            sibuk={sibuk}
          />
        ))}
      </div>
    </div>
  );
}
