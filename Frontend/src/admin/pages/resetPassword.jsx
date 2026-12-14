import { useEffect, useState } from "react";
import * as api from "../api.js";
import { Button, Notice, Select } from "../components/ui.jsx";

const LABEL_STATUS = {
  menunggu: "Menunggu verifikasi",
  disetujui: "Kode diterbitkan",
  ditolak: "Ditolak",
  selesai: "Selesai",
  kedaluwarsa: "Kedaluwarsa",
};

function waktu(teks) {
  if (!teks) return "—";
  const tanggal = new Date(teks);
  return Number.isNaN(tanggal.getTime()) ? teks : tanggal.toLocaleString("id-ID");
}

function nomorWhatsapp(nomor) {
  return String(nomor || "").replace(/\D/g, "").replace(/^0/, "62");
}

function tautanKonfirmasiWhatsapp(nomor, nama) {
  const pesan = `Halo ${nama}, kami menerima permintaan perubahan kata sandi untuk akun Sumberejo Organik atas nama *${nama}*.\n\nApakah benar Anda yang meminta perubahan kata sandi?\n\nBalas *YA* jika Anda mengajukannya. Balas *TIDAK* jika bukan Anda. Kode reset hanya akan diterbitkan setelah kami menerima konfirmasi YA. Jangan kirim kata sandi atau kode apa pun melalui chat ini.`;
  return `https://wa.me/${nomorWhatsapp(nomor)}?text=${encodeURIComponent(pesan)}`;
}

function tautanWhatsappKode(nomor, nama, kode) {
  const pesan = `Halo ${nama}, konfirmasi Anda sudah kami terima dan permintaan perubahan kata sandi akun Sumberejo Organik telah diverifikasi.\n\nKode reset sekali pakai Anda: *${kode}*\nKode berlaku selama 30 menit. Buka halaman Masuk, pilih *Lupa kata sandi*, lalu masukkan kode ini untuk membuat kata sandi baru.\n\nJaga kerahasiaan kode ini. Tim Sumberejo Organik tidak akan meminta kode atau kata sandi Anda.`;
  return `https://wa.me/${nomorWhatsapp(nomor)}?text=${encodeURIComponent(pesan)}`;
}

export default function ResetPasswordAdmin() {
  const [status, setStatus] = useState("menunggu");
  const [muatUlang, setMuatUlang] = useState(0);
  const [items, setItems] = useState([]);
  const [sibuk, setSibuk] = useState(true);
  const [aksi, setAksi] = useState(null);
  const [galat, setGalat] = useState("");
  const [pesan, setPesan] = useState("");
  const [kodeTerbit, setKodeTerbit] = useState(null);
  const [salin, setSalin] = useState(false);
  const [terverifikasi, setTerverifikasi] = useState({});

  useEffect(() => {
    let batal = false;
    api.getPermintaanResetKataSandi(status)
      .then((hasil) => { if (!batal) setItems(hasil.items || []); })
      .catch((error) => { if (!batal) setGalat(error.message || "Permintaan reset belum dapat dimuat."); })
      .finally(() => { if (!batal) setSibuk(false); });
    return () => { batal = true; };
  }, [status, muatUlang]);

  async function terbitkan(item) {
    if (!terverifikasi[item.id]) {
      setGalat(`Konfirmasi pembeli ${item.pelanggan.nama} belum dicatat. Hubungi nomor WhatsApp terdaftar dan pastikan ia membalas YA terlebih dahulu.`);
      return;
    }
    if (item.status === "disetujui" && !window.confirm("Terbitkan kode baru? Kode sebelumnya akan langsung tidak berlaku.")) return;
    setAksi(item.id); setGalat(""); setPesan(""); setKodeTerbit(null); setSalin(false);
    try {
      const hasil = await api.terbitkanKodeResetKataSandi(item.id);
      setKodeTerbit(hasil);
      setPesan(`Kode reset untuk ${item.pelanggan.nama} berhasil dibuat. Kirim melalui WhatsApp terdaftar.`);
      setTerverifikasi((sebelumnya) => ({ ...sebelumnya, [item.id]: false }));
      setSibuk(true); setMuatUlang((n) => n + 1);
    } catch (error) {
      setGalat(error.message || "Kode reset gagal diterbitkan.");
    } finally {
      setAksi(null);
    }
  }

  async function tolak(item) {
    if (!window.confirm(`Tolak permintaan reset kata sandi dari ${item.pelanggan.nama}?`)) return;
    setAksi(item.id); setGalat(""); setPesan(""); setKodeTerbit(null);
    try {
      const hasil = await api.tolakPermintaanResetKataSandi(item.id);
      setTerverifikasi((sebelumnya) => ({ ...sebelumnya, [item.id]: false }));
      setPesan(hasil.pesan || "Permintaan ditolak.");
      setSibuk(true); setMuatUlang((n) => n + 1);
    } catch (error) {
      setGalat(error.message || "Permintaan gagal ditolak.");
    } finally {
      setAksi(null);
    }
  }

  async function salinKode() {
    if (!kodeTerbit?.kode_reset) return;
    try {
      await navigator.clipboard.writeText(kodeTerbit.kode_reset);
      setSalin(true);
    } catch {
      setGalat("Kode tidak dapat disalin otomatis. Pilih dan salin kode dari kotak secara manual.");
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <header>
        <h2 className="text-xl font-bold text-accentThrd">Permintaan Lupa Kata Sandi</h2>
        <p className="mt-1 text-sm text-quaternary">Tinjau permintaan pembeli dan verifikasi identitasnya sebelum menerbitkan kode reset.</p>
      </header>

      <section className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm leading-6 text-amber-950">
        Buka template konfirmasi WhatsApp pada permintaan pembeli dan tunggu balasan <strong>YA</strong>. Setelah pembeli mengonfirmasi dari nomor terdaftar, centang verifikasi pada permintaan tersebut. Kode hanya berlaku 30 menit dan hanya dapat digunakan sekali.
      </section>

      <div className="flex flex-wrap items-end justify-between gap-3 rounded-xl border border-quaternary/15 bg-white p-4">
        <label className="flex min-w-52 flex-col gap-1 text-sm">
          <span className="font-medium text-accentThrd">Status permintaan</span>
          <Select value={status} onChange={(event) => { setGalat(""); setSibuk(true); setStatus(event.target.value); }}>
            <option value="menunggu">Menunggu verifikasi</option>
            <option value="disetujui">Kode diterbitkan</option>
            <option value="ditolak">Ditolak</option>
            <option value="selesai">Selesai</option>
            <option value="kedaluwarsa">Kedaluwarsa</option>
            <option value="semua">Semua status</option>
          </Select>
        </label>
        <Button variant="ghost" onClick={() => { setGalat(""); setSibuk(true); setMuatUlang((n) => n + 1); }} disabled={sibuk}>{sibuk ? "Memuat…" : "Muat ulang"}</Button>
      </div>

      <Notice>{galat}</Notice>
      <Notice type="success">{pesan}</Notice>

      {kodeTerbit && (
        <section className="space-y-3 rounded-xl border border-secondary/40 bg-white p-4 sm:p-5" aria-live="polite">
          <div>
            <h3 className="font-bold text-accentThrd">Kode reset untuk {kodeTerbit.pelanggan.nama}</h3>
            <p className="mt-1 text-sm text-quaternary">Kirim kepada nomor WhatsApp terdaftar sebelum {waktu(kodeTerbit.kode_kedaluwarsa)}.</p>
          </div>
          <div className="flex flex-col gap-2 sm:flex-row">
            <input aria-label="Kode reset sekali pakai" readOnly value={kodeTerbit.kode_reset} className="min-h-11 min-w-0 flex-1 rounded-lg border border-quaternary/25 bg-neutral-50 px-3 font-mono text-sm text-accentThrd" onFocus={(event) => event.target.select()} />
            <Button variant="ghost" onClick={salinKode}>{salin ? "Tersalin" : "Salin kode"}</Button>
            <a className="inline-flex min-h-11 items-center justify-center rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-secondary" href={tautanWhatsappKode(kodeTerbit.pelanggan.no_telepon, kodeTerbit.pelanggan.nama, kodeTerbit.kode_reset)} target="_blank" rel="noreferrer">Kirim lewat WhatsApp</a>
          </div>
          <p className="text-xs leading-5 text-quaternary">Kode disimpan dalam bentuk hash dan tidak dapat dilihat lagi setelah halaman ditutup. Jika belum terkirim, terbitkan kode baru; kode lama akan dibatalkan.</p>
        </section>
      )}

      <section className="space-y-3" aria-live="polite">
        {sibuk ? <div className="rounded-xl border border-quaternary/15 bg-white p-8 text-center text-sm text-quaternary">Memuat permintaan…</div>
          : galat ? <div className="rounded-xl border border-quaternary/15 bg-white p-8 text-center text-sm text-quaternary">Daftar belum dapat ditampilkan. Periksa pesan di atas lalu muat ulang.</div>
            : items.length === 0 ? <div className="rounded-xl border border-quaternary/15 bg-white p-8 text-center text-sm text-quaternary">Tidak ada permintaan dengan status ini.</div>
              : items.map((item) => (
                <article key={item.id} className="space-y-4 rounded-xl border border-quaternary/15 bg-white p-4 sm:p-5">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h3 className="font-bold text-accentThrd">{item.pelanggan.nama} <span className="font-normal text-quaternary">· akun #{item.pelanggan.id}</span></h3>
                      <p className="mt-1 text-sm text-quaternary">WhatsApp: <a className="font-semibold text-primary underline" href={tautanKonfirmasiWhatsapp(item.pelanggan.no_telepon, item.pelanggan.nama)} target="_blank" rel="noreferrer">{item.pelanggan.no_telepon} · buka template konfirmasi</a></p>
                    </div>
                    <span className={`rounded-full px-3 py-1 text-xs font-semibold ${item.status === "menunggu" ? "bg-amber-100 text-amber-900" : item.status === "disetujui" ? "bg-blue-100 text-blue-900" : "bg-neutral-100 text-neutral-700"}`}>{LABEL_STATUS[item.status] || item.status}</span>
                  </div>
                  <div className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-quaternary">
                    <span>Diminta: {waktu(item.diminta_pada)}</span>
                    {item.ditinjau_pada && <span>Ditinjau: {waktu(item.ditinjau_pada)} oleh {item.ditinjau_oleh}</span>}
                    {item.kode_kedaluwarsa && <span>Kode berlaku sampai: {waktu(item.kode_kedaluwarsa)}</span>}
                  </div>
                  {(item.status === "menunggu" || item.status === "disetujui") && (
                    <div className="space-y-3 border-t border-quaternary/10 pt-3">
                      <label className="flex cursor-pointer items-start gap-3 rounded-lg border border-quaternary/15 bg-neutral-50 p-3 text-sm leading-5 text-accentThrd">
                        <input type="checkbox" className="mt-1 h-4 w-4 shrink-0 accent-primary" checked={Boolean(terverifikasi[item.id])} onChange={(event) => setTerverifikasi((sebelumnya) => ({ ...sebelumnya, [item.id]: event.target.checked }))} disabled={aksi !== null} />
                        <span>Saya sudah menerima balasan <strong>“YA”</strong> dari {item.pelanggan.nama} melalui nomor WhatsApp terdaftar.</span>
                      </label>
                      <div className="flex flex-wrap gap-2">
                        <Button disabled={aksi !== null || !terverifikasi[item.id]} onClick={() => void terbitkan(item)}>{aksi === item.id ? "Memproses…" : item.status === "menunggu" ? "Terbitkan kode reset" : "Terbitkan kode baru"}</Button>
                        <Button variant="ghost" disabled={aksi !== null} onClick={() => void tolak(item)}>Tolak permintaan</Button>
                      </div>
                    </div>
                  )}
                </article>
              ))}
      </section>
      <p className="text-xs leading-5 text-quaternary">Daftar menampilkan paling banyak 100 permintaan terbaru. Kode reset tidak pernah ditampilkan pada daftar ini.</p>
    </div>
  );
}
