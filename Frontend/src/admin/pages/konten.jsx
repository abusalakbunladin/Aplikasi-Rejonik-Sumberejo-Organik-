import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import * as api from "../api.js";
import { urlMedia } from "../../lib/apiBase.js";
import HapusSemuaButton from "../components/HapusSemuaButton.jsx";
import { Button, Field, Input, Notice, Textarea } from "../components/ui.jsx";
import { cx } from "../utils.js";
import PilihGambar from "../components/PilihGambar.jsx";
import PilihDokumen from "../components/PilihDokumen.jsx";

// Panel "Konten Halaman": SEMUA teks dan gambar situs publik diatur dari sini (disimpan di backend).
// Bentuk formulirnya mengikuti daftar bagian dari backend (GET /konten/skema), jadi menambah bagian baru
// di backend otomatis muncul di sini tanpa mengubah halaman ini.

const URL_HALAMAN = { umum: "/", home: "/", produk: "/produk", keunggulan: "/keunggulan", sertifikasi: "/sertifikat", tentang: "/tentang", kontak: "/kontak", faq: "/FAQ" };
const batasKolom = (kolom) => kolom.maks_panjang ?? (kolom.jenis === "teks_panjang" || kolom.jenis === "url" ? 250 : 80);
const statistikBerandaTerkunci = (item) => item?.halaman === "home" && (item?.bagian ?? item?.nama) === "pencapaian";

// ---------- konversi antara draft di formulir dan isi API ----------
const draftKosong = (bagian) => ({
  id: null, halaman: bagian.halaman, bagian: bagian.nama, urutan: 0,
  judul: "", subjudul: "", deskripsi: "", gambar_id: null, gambar2_id: null, dokumen_id: null,
  dokumen_url: null, dokumen_nama: "", dokumen_mime: "", dokumen_ukuran: 0, data: {}, aktif: true,
});

const draftDari = (k) => ({
  id: k.id, halaman: k.halaman, bagian: k.bagian, urutan: k.urutan,
  judul: k.judul ?? "", subjudul: k.subjudul ?? "", deskripsi: k.deskripsi ?? "",
  gambar_id: k.gambar_id ?? null, gambar2_id: k.gambar2_id ?? null, dokumen_id: k.dokumen_id ?? null,
  dokumen_url: k.dokumen_url ?? null, dokumen_nama: k.dokumen_nama ?? "", dokumen_mime: k.dokumen_mime ?? "",
  dokumen_ukuran: k.dokumen_ukuran ?? 0, data: { ...(k.data ?? {}) }, aktif: k.aktif,
});

function muatan(d) {
  const data = {};
  for (const [kunci, nilai] of Object.entries(d.data)) {
    const t = String(nilai ?? "").trim();
    if (t) data[kunci] = t;
  }
  return {
    halaman: d.halaman, bagian: d.bagian, urutan: d.urutan,
    judul: d.judul.trim() || null, subjudul: d.subjudul.trim() || null, deskripsi: d.deskripsi.trim() || null,
    gambar_id: d.gambar_id, gambar2_id: d.gambar2_id, dokumen_id: d.dokumen_id, data, aktif: d.aktif,
  };
}
const sidikJari = (d) => JSON.stringify({ ...muatan(d), urutan: 0 });

function bacaKolom(d, nama) {
  if (nama.startsWith("data.")) return d.data[nama.slice(5)] ?? "";
  if (nama === "gambar") return d.gambar_id;
  if (nama === "gambar2") return d.gambar2_id;
  if (nama === "dokumen") return d.dokumen_id;
  return d[nama] ?? "";
}
function tulisKolom(d, nama, nilai) {
  if (nama.startsWith("data.")) return { ...d, data: { ...d.data, [nama.slice(5)]: nilai } };
  if (nama === "gambar") return { ...d, gambar_id: nilai };
  if (nama === "gambar2") return { ...d, gambar2_id: nilai };
  if (nama === "dokumen") return { ...d, dokumen_id: nilai };
  return { ...d, [nama]: nilai };
}

function ringkasan(d, bagian) {
  for (const kolom of bagian.kolom) {
    if (kolom.jenis === "gambar" || kolom.jenis === "dokumen") continue;
    const v = String(bacaKolom(d, kolom.nama) ?? "").trim();
    if (v) return v.length > 90 ? `${v.slice(0, 90)}…` : v;
  }
  return "(masih kosong)";
}

function kelompokKolom(bagian) {
  if (bagian.halaman !== "sertifikasi" || bagian.nama !== "sertifikat") {
    return [{ judul: "", kolom: bagian.kolom }];
  }
  const gambar = bagian.kolom.filter((kolom) => ["gambar", "gambar2"].includes(kolom.nama));
  const dokumen = bagian.kolom.filter((kolom) => kolom.nama === "dokumen");
  const data = bagian.kolom.filter((kolom) => !["gambar", "gambar2", "dokumen"].includes(kolom.nama));
  return [
    { judul: "Gambar", kolom: gambar },
    { judul: "Data sertifikat", kolom: data },
    { judul: "File unduhan", kolom: dokumen },
  ].filter((kelompok) => kelompok.kolom.length > 0);
}

// ---------- kolom formulir, termasuk pemilih gambar bersama ----------
function KolomInput({ kolom, draft, setDraft, media, onUnggah, onUnggahDokumen }) {
  const nilai = bacaKolom(draft, kolom.nama);
  const label = kolom.wajib ? kolom.label + " *" : kolom.label;
  const ubah = (v) => setDraft((d) => tulisKolom(d, kolom.nama, v));
  const maks = batasKolom(kolom);
  const jumlahKarakter = String(nilai ?? "").length;
  const hitungKarakter = (
    <span className={cx("self-end text-xs", jumlahKarakter > maks ? "text-red-600" : "text-quaternary/70")}>
      {jumlahKarakter}/{maks} karakter
    </span>
  );

  if (kolom.jenis === "gambar") {
    return <PilihGambar label={label} media={media} value={nilai} onChange={ubah} onUnggah={onUnggah} />;
  }
  if (kolom.jenis === "dokumen") {
    return (
      <PilihDokumen
        label={label}
        value={nilai}
        dokumen={{ dokumen_url: draft.dokumen_url, dokumen_nama: draft.dokumen_nama, dokumen_mime: draft.dokumen_mime, dokumen_ukuran: draft.dokumen_ukuran }}
        onChange={(id, metadata) => setDraft((d) => ({
          ...tulisKolom(d, kolom.nama, id),
          dokumen_url: metadata?.url_unduh ?? null,
          dokumen_nama: metadata?.nama_asli ?? "",
          dokumen_mime: metadata?.mime ?? "",
          dokumen_ukuran: metadata?.ukuran_byte ?? 0,
        }))}
        onUnggah={onUnggahDokumen}
      />
    );
  }
  if (kolom.jenis === "teks_panjang") {
    return (
      <div className="md:col-span-2">
        <Field label={kolom.label}>
          <Textarea rows={4} maxLength={maks} required={Boolean(kolom.wajib)} value={nilai} onChange={(e) => ubah(e.target.value)} />
          {hitungKarakter}
        </Field>
      </div>
    );
  }
  return (
      <Field label={kolom.label}>
        <Input value={nilai} maxLength={maks} required={Boolean(kolom.wajib)} onChange={(e) => ubah(e.target.value)} placeholder={kolom.jenis === "url" ? "https://…" : undefined} />
        {hitungKarakter}
    </Field>
  );
}

// ---------- satu item (satu blok teks/gambar) ----------
function ItemEditor({ bagian, item, media, nomor, total, buka, onToggle, onSimpan, onHapus, onGeser, onBatalBaru, onUnggah, onUnggahDokumen }) {
  const [draft, setDraft] = useState(() => (item ? draftDari(item) : draftKosong(bagian)));
  const [sibuk, setSibuk] = useState(false);
  const [galat, setGalat] = useState("");
  const tunggal = bagian.maks === 1; // bagian satu item: langsung tampil sebagai formulir
  const berubah = item ? sidikJari(draft) !== sidikJari(draftDari(item)) : true;
  const terbuka = tunggal || buka || !item;


  async function simpan() {
    const terlaluPanjang = bagian.kolom.find((kolom) => {
      if (!["teks", "teks_panjang", "url"].includes(kolom.jenis)) return false;
      const nilai = String(bacaKolom(draft, kolom.nama) ?? "");
      return nilai.length > batasKolom(kolom);
    });
    if (terlaluPanjang) {
      const jumlah = String(bacaKolom(draft, terlaluPanjang.nama) ?? "").length;
      setGalat(`${terlaluPanjang.label} maksimal ${batasKolom(terlaluPanjang)} karakter (saat ini ${jumlah}).`);
      return;
    }
    const wajibKosong = bagian.kolom.filter((kolom) => {
      if (!kolom.wajib) return false;
      const nilai = bacaKolom(draft, kolom.nama);
      return nilai == null || String(nilai).trim() === "";
    });
    if (wajibKosong.length) {
      setGalat("Lengkapi kolom wajib: " + wajibKosong.map((kolom) => kolom.label).join(", ") + ".");
      return;
    }
    setSibuk(true);
    setGalat("");
    try {
      const hasil = await onSimpan(draft);
      if (hasil) setDraft(draftDari(hasil));
    } catch (e) {
      setGalat(e.message || "Gagal menyimpan konten.");
    } finally {
      setSibuk(false);
    }
  }

  const thumb = media.find((m) => m.id === (draft.gambar_id ?? draft.gambar2_id));

  return (
    <div className={cx("rounded-lg border bg-white", berubah && item ? "border-accent" : "border-quaternary/15")}>
      {!tunggal && (
        <div className="flex items-center gap-2 p-3">
          <button type="button" onClick={onToggle} aria-expanded={terbuka} disabled={!item} className="flex min-w-0 flex-1 cursor-pointer items-center gap-3 text-left disabled:cursor-default">
            <span className="latar-papan flex h-10 w-10 shrink-0 items-center justify-center overflow-hidden rounded border border-slate-300">
              {thumb && <img src={urlMedia(thumb.url)} alt="" className="h-full w-full object-contain" />}
            </span>
            <span className="min-w-0">
              <span className="block text-xs text-quaternary/70">{item ? `Item ${nomor}` : "Item baru (belum disimpan)"}{item && !item.aktif && " · disembunyikan dari situs"}</span>
              <span className="block truncate text-sm font-medium text-accentThrd">{ringkasan(draft, bagian)}</span>
            </span>
          </button>
          {bagian.daftar && item && (
            <div className="flex shrink-0 gap-1">
              <Button type="button" variant="ghost" className="px-2.5" disabled={nomor <= 1} onClick={() => onGeser(-1)} aria-label="Naikkan urutan">↑</Button>
              <Button type="button" variant="ghost" className="px-2.5" disabled={nomor >= total} onClick={() => onGeser(1)} aria-label="Turunkan urutan">↓</Button>
            </div>
          )}
          {item && <span className="w-4 text-center text-lg text-secondary">{terbuka ? "−" : "+"}</span>}
        </div>
      )}

      {terbuka && (
        <div className={cx("space-y-4 p-4", !tunggal && "border-t border-quaternary/10")}>
          <div className="space-y-5">
            {kelompokKolom(bagian).map((kelompok) => (
              <fieldset key={kelompok.judul || "umum"} className="min-w-0 space-y-3">
                {kelompok.judul && <legend className="mb-2 text-sm font-semibold text-primary">{kelompok.judul}</legend>}
                <div className="grid gap-3 md:grid-cols-2">
                  {kelompok.kolom.map((kolom) => (
                    <KolomInput key={kolom.nama} kolom={kolom} draft={draft} setDraft={setDraft} media={media} onUnggah={onUnggah} onUnggahDokumen={onUnggahDokumen} />
                  ))}
                </div>
              </fieldset>
            ))}
          </div>

          {bagian.daftar && (
            <label className="flex items-center gap-2 text-sm text-accentThrd">
              <input type="checkbox" checked={draft.aktif} onChange={(e) => setDraft((d) => ({ ...d, aktif: e.target.checked }))} />
              Tampilkan di situs
            </label>
          )}

          <div className="sticky bottom-0 z-10 -mx-4 -mb-4 mt-5 flex flex-wrap items-center gap-2 border-t border-quaternary/15 bg-white/95 px-4 py-3 shadow-[0_-8px_18px_rgba(0,0,0,0.06)] backdrop-blur-sm">
            <div className="mr-auto min-w-0 flex-1 basis-full sm:basis-auto" aria-live="polite">
              {galat && <p role="alert" className="text-sm text-red-700">{galat}</p>}
              {!galat && !berubah && item && <p role="status" className="text-xs text-secondary">Tidak ada perubahan yang belum disimpan.</p>}
            </div>
            <Button type="button" onClick={simpan} disabled={sibuk || !berubah}>{sibuk ? "Menyimpan…" : "Simpan"}</Button>
            {item && berubah && <Button type="button" variant="ghost" disabled={sibuk} onClick={() => { setDraft(draftDari(item)); setGalat(""); }}>Batalkan perubahan</Button>}
            {!item && <Button type="button" variant="ghost" disabled={sibuk} onClick={onBatalBaru}>Batal</Button>}
            {item && bagian.daftar && <Button type="button" variant="danger" className="ml-auto" disabled={sibuk} onClick={onHapus}>Hapus item</Button>}
          </div>
        </div>
      )}

    </div>
  );
}

// ---------- satu bagian halaman (kumpulan item) ----------
function BagianKartu({ bagian, daftar, baru, media, terbuka, setTerbuka, aksi }) {
  const otomatis = statistikBerandaTerkunci(bagian);
  const jumlahItem = daftar.length + baru.length;
  const batasPenuh = Number.isInteger(bagian.maks) && jumlahItem >= bagian.maks;

  return (
    <section className="rounded-xl border border-quaternary/15 bg-neutral-50 p-4">
      <div className="mb-3 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="font-semibold text-primary">{bagian.label}</h2>
          {bagian.petunjuk && <p className="mt-0.5 text-xs text-quaternary">{bagian.petunjuk}</p>}
        </div>
        {bagian.daftar && !otomatis && (
          <div className="flex items-center gap-2">
            {Number.isInteger(bagian.maks) && <span className="text-xs text-quaternary">{jumlahItem}/{bagian.maks}</span>}
            <Button type="button" variant="ghost" disabled={batasPenuh} onClick={() => aksi.tambah(bagian)}>
              {batasPenuh ? "Batas maksimal tercapai" : "+ Tambah item"}
            </Button>
          </div>
        )}
      </div>
      <div className="space-y-3">
        {otomatis ? (
          <div className="rounded-lg border border-primary/15 bg-white p-4 text-sm text-quaternary">
            <p className="font-semibold text-primary">Statistik otomatis dari backend</p>
            <ul className="mt-2 space-y-1">
              <li>Karung Terjual: buku penjualan.</li>
              <li>Stok Beras: jumlah stok semua varian.</li>
              <li>Petani Mitra: jumlah pemasok terdaftar.</li>
            </ul>
            <p className="mt-3 text-xs">Angka tidak dapat diubah dari Konten Halaman dan berubah mengikuti data sumbernya.</p>
          </div>
        ) : (
          <>
            {daftar.map((item, i) => (
              <ItemEditor
                key={item.id}
                bagian={bagian}
                item={item}
                media={media}
                nomor={i + 1}
                total={daftar.length}
                buka={terbuka.has(item.id)}
                onToggle={() => setTerbuka((s) => { const n = new Set(s); if (n.has(item.id)) n.delete(item.id); else n.add(item.id); return n; })}
                onSimpan={(d) => aksi.simpan(d)}
                onHapus={() => aksi.hapus(item)}
                onGeser={(arah) => aksi.geser(bagian, item, arah)}
                onUnggah={aksi.unggah}
                onUnggahDokumen={aksi.unggahDokumen}
              />
            ))}
            {baru.map((b) => (
              <ItemEditor key={b} bagian={bagian} item={null} media={media} nomor={0} total={0} onSimpan={(d) => aksi.simpan(d, b)} onBatalBaru={() => aksi.batalBaru(b)} onUnggah={aksi.unggah} onUnggahDokumen={aksi.unggahDokumen} />
            ))}
            {daftar.length === 0 && baru.length === 0 && <p className="py-3 text-center text-sm text-quaternary/70">Belum ada item. Klik &quot;Tambah item&quot; untuk mengisinya.</p>}
          </>
        )}
      </div>
    </section>
  );
}

export default function Konten() {
  const [skema, setSkema] = useState(null);
  const [items, setItems] = useState([]);
  const [media, setMedia] = useState([]);
  const [memuat, setMemuat] = useState(true);
  const [memuatUlang, setMemuatUlang] = useState(false);
  const sudahMuatRef = useRef(false);
  const [galat, setGalat] = useState("");
  const [notif, setNotif] = useState("");
  const [tab, setTab] = useState("home");
  const [baru, setBaru] = useState([]); // item baru yang belum disimpan: [{ kunci, halaman, bagian }]
  const [terbuka, setTerbuka] = useState(() => new Set());

  const muat = useCallback(async () => {
    const pemuatanAwal = !sudahMuatRef.current;
    if (pemuatanAwal) setMemuat(true);
    else setMemuatUlang(true);
    setGalat("");
    try {
      const [s, k, m] = await Promise.all([api.getKontenSkema(), api.getKontenSemua(), api.getMedia()]);
      setSkema(s);
      setItems(k);
      setMedia(m);
      sudahMuatRef.current = true;
      setTab((t) => (s.halaman.some((h) => h.kode === t) ? t : s.halaman[0]?.kode ?? "home"));
    } catch (e) {
      setGalat(e.message || "Gagal memuat ulang konten.");
    } finally {
      setMemuat(false);
      setMemuatUlang(false);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- pemuatan awal data halaman
    muat();
  }, [muat]);

  useEffect(() => {
    if (!notif) return undefined;
    const t = setTimeout(() => setNotif(""), 5000);
    return () => clearTimeout(t);
  }, [notif]);

  const urut = useCallback((daftar) => [...daftar].sort((a, b) => a.urutan - b.urutan || a.id - b.id), []);
  const itemDi = useCallback((halaman, bagian) => urut(items.filter((k) => k.halaman === halaman && k.bagian === bagian)), [items, urut]);

  const aksi = useMemo(() => ({
    async simpan(draft, kunciBaru) {
      const isi = muatan(draft);
      if (!draft.id) isi.urutan = Math.max(-1, ...items.filter((k) => k.halaman === draft.halaman && k.bagian === draft.bagian).map((k) => k.urutan)) + 1;
      const hasil = draft.id ? await api.updateKonten(draft.id, isi) : await api.createKonten(isi);
      setItems((prev) => (draft.id ? prev.map((k) => (k.id === hasil.id ? hasil : k)) : [...prev, hasil]));
      if (kunciBaru) setBaru((prev) => prev.filter((b) => b.kunci !== kunciBaru));
      setNotif("Tersimpan. Perubahan sudah tampil di situs (muat ulang halaman situs untuk melihatnya).");
      return hasil;
    },
    async hapus(item) {
      if (!window.confirm("Hapus item ini dari situs? Tindakan ini tidak bisa dibatalkan.")) return;
      try {
        await api.deleteKonten(item.id);
        setItems((prev) => prev.filter((k) => k.id !== item.id));
        setNotif("Item dihapus.");
      } catch (e) {
        setGalat(e.message);
      }
    },
    async geser(bagian, item, arah) {
      const daftar = urut(items.filter((k) => k.halaman === bagian.halaman && k.bagian === bagian.nama));
      const i = daftar.findIndex((k) => k.id === item.id);
      const j = i + arah;
      if (i < 0 || j < 0 || j >= daftar.length) return;
      const susun = [...daftar];
      [susun[i], susun[j]] = [susun[j], susun[i]];
      const urutan = susun.map((k, n) => ({ id: k.id, urutan: n }));
      try {
        await api.urutkanKonten(urutan);
        setItems((prev) => prev.map((k) => { const u = urutan.find((x) => x.id === k.id); return u ? { ...k, urutan: u.urutan } : k; }));
      } catch (e) {
        setGalat(e.message);
      }
    },
    tambah(bagian) {
      setBaru((prev) => [...prev, { kunci: `baru-${Date.now()}-${prev.length}`, halaman: bagian.halaman, bagian: bagian.nama }]);
    },
    batalBaru(kunci) {
      setBaru((prev) => prev.filter((b) => b.kunci !== kunci));
    },
    async unggah(file, alt) {
      const m = await api.uploadMedia(file, alt || undefined);
      setMedia((prev) => [m, ...prev]);
      return m;
    },
    async unggahDokumen(file) {
      return api.uploadDokumen(file);
    },
  }), [items, urut]);

  if (memuat && !skema) return <p className="py-10 text-center text-quaternary/70" role="status">Memuat konten…</p>;
  if (!skema) return <div className="space-y-3"><Notice>{galat || "Daftar bagian konten tidak bisa dimuat."}</Notice><Button type="button" onClick={muat} disabled={memuat}>Coba lagi</Button></div>;

  const bagianHalaman = skema.bagian.filter((b) => b.halaman === tab);
  const dikenal = new Set(skema.bagian.map((b) => `${b.halaman}/${b.nama}`));
  const yatim = items.filter((k) => !dikenal.has(`${k.halaman}/${k.bagian}`));

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <p className="text-sm text-quaternary">
        Semua teks dan gambar di situs publik diatur di sini. Pilih halaman, ubah isinya, lalu klik <strong>Simpan</strong> pada bagian yang diubah.
        Gambar diambil dari menu <em>Media (Gambar)</em> atau bisa diunggah langsung saat memilih gambar.
      </p>

      {(notif || galat) && (
        <div className="pointer-events-none fixed top-20 right-4 z-40 w-[min(28rem,calc(100vw-2rem))] space-y-2">
          {notif && <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-800 shadow-lg">{notif}</p>}
          {galat && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 shadow-lg">{galat}</p>}
        </div>
      )}

      <HapusSemuaButton
        rows={items.filter((item) => item.halaman === tab && !statistikBerandaTerkunci(item))}
        label={`item konten halaman ${tab}`}
        onDelete={(item) => api.deleteKonten(item.id)}
        onDone={muat}
        warning="Hapus semua item konten yang bisa diubah pada tab halaman terpilih. Statistik beranda otomatis tidak termasuk."
      />

      {memuatUlang && <p role="status" className="text-xs text-quaternary">Memperbarui data konten…</p>}

      <div className="flex flex-wrap items-center gap-2" role="tablist" aria-label="Halaman situs">
        {skema.halaman.map((h) => (
          <button
            key={h.kode}
            type="button"
            role="tab"
            aria-selected={tab === h.kode}
            onClick={() => setTab(h.kode)}
            className={cx("cursor-pointer rounded-full px-4 py-1.5 text-sm font-medium", tab === h.kode ? "bg-primary text-white" : "border border-primary/30 text-primary hover:bg-primary/5")}
          >
            {h.label}
          </button>
        ))}
        <a href={URL_HALAMAN[tab] ?? "/"} target="_blank" rel="noopener noreferrer" className="ml-auto text-sm text-quaternary hover:text-primary">
          Lihat halaman di situs ↗
        </a>
      </div>

      <div className="space-y-5">
        {bagianHalaman.map((b) => (
          <BagianKartu
            key={`${b.halaman}/${b.nama}`}
            bagian={b}
            daftar={itemDi(b.halaman, b.nama)}
            baru={baru.filter((x) => x.halaman === b.halaman && x.bagian === b.nama).map((x) => x.kunci)}
            media={media}
            terbuka={terbuka}
            setTerbuka={setTerbuka}
            aksi={aksi}
          />
        ))}
      </div>

      {yatim.length > 0 && (
        <section className="rounded-xl border border-amber-300 bg-amber-50 p-4">
          <h2 className="font-semibold text-amber-800">Konten lama yang tidak dipakai lagi</h2>
          <p className="mb-3 text-xs text-amber-800/80">Blok ini berasal dari versi lama dan tidak tampil di situs. Aman dihapus.</p>
          <ul className="space-y-2">
            {yatim.map((k) => (
              <li key={k.id} className="flex items-center justify-between gap-3 rounded-lg bg-white px-3 py-2 text-sm">
                <span className="min-w-0 truncate">{k.halaman}/{k.bagian}: {k.judul || k.subjudul || k.deskripsi || "(kosong)"}</span>
                <Button type="button" variant="danger" onClick={() => aksi.hapus(k)}>Hapus</Button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
