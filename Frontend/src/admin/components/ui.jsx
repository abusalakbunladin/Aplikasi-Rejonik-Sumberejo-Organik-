import { Children, isValidElement, useCallback, useEffect, useId, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { cx, formatPersenAngka } from "../utils.js";

// Panel form yang bisa dibuka/tutup, dipakai untuk semua form "tambah data".
export function FormPanel({ title, open, onToggle, children }) {
  return (
    <div className="mb-5 rounded-lg border border-quaternary/15 bg-white">
      <button
        type="button"
        onClick={onToggle}
        className="flex min-h-11 w-full items-center justify-between px-4 py-3 text-left font-semibold text-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-secondary"
      >
        <span>{title}</span>
        <span className="text-xl leading-none text-secondary">{open ? "−" : "+"}</span>
      </button>
      {open && <div className="border-t border-quaternary/15 p-4">{children}</div>}
    </div>
  );
}

function adaKolomWajib(children) {
  return Children.toArray(children).some((anak) => {
    if (!isValidElement(anak)) return false;
    return Boolean(anak.props.required) || adaKolomWajib(anak.props.children);
  });
}

export function Field({ label, children, required = adaKolomWajib(children) }) {
  return (
    <label className="flex flex-col gap-1 text-sm">
      <span className="font-medium text-accentThrd">
        {label}
        {required && <><span aria-hidden="true" className="ml-1 text-red-600">*</span><span className="sr-only">, wajib diisi</span></>}
      </span>
      {children}
    </label>
  );
}

const inputClass =
  "min-h-11 rounded-lg border border-quaternary/25 bg-white px-3 py-2 text-sm text-accentThrd outline-none focus:border-secondary focus:ring-2 focus:ring-secondary/20";

export function Input(props) {
  return <input {...props} className={cx(inputClass, props.className)} />;
}

export function Select(props) {
  return <select {...props} className={cx(inputClass, props.className)} />;
}

export function Textarea(props) {
  return <textarea {...props} className={cx(inputClass, props.className)} />;
}

export function Button({ variant = "primary", className, ...props }) {
  const gaya = {
    primary: "bg-primary text-white hover:bg-secondary",
    accent: "bg-accent text-accentThrd hover:bg-accentScnd",
    danger: "bg-red-600 text-white hover:bg-red-700",
    ghost: "bg-transparent text-primary border border-primary/30 hover:bg-primary/5",
  }[variant];

  return (
    <button
      {...props}
      className={cx(
        "min-h-11 cursor-pointer rounded-lg px-4 py-2 text-sm font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-secondary disabled:cursor-not-allowed disabled:opacity-50",
        gaya,
        className,
      )}
    />
  );
}

// Tombol "Hapus" bergaya tautan merah untuk kolom aksi tabel (sama dengan tombol hapus di halaman Kategori/Produk).
export function TombolHapus({ children = "Hapus", className, ...props }) {
  return (
    <button
      type="button"
      {...props}
      className={cx(
        "inline-flex min-h-11 items-center px-2 text-sm font-medium text-red-600 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-secondary disabled:cursor-not-allowed disabled:opacity-50",
        className,
      )}
    >
      {children}
    </button>
  );
}

// Pesan sukses/gagal setelah submit form.
export function Notice({ type = "error", children }) {
  if (!children) return null;
  const gaya =
    type === "success" ? "bg-secondary/10 text-secondary" : "bg-red-50 text-red-600";
  return <p className={cx("mb-3 rounded-lg px-3 py-2 text-sm", gaya)}>{children}</p>;
}

// Selisih terhadap periode pembanding di bawah angka kartu. `delta`:
//   { persen: number | null, teks: string }  -> persen dari SERVER (satu desimal); null = tidak bisa dihitung, tampil "—"
// Arah ditulis tiga cara (panah, tanda +/-, dan teks untuk pembaca layar) supaya tidak bergantung pada warna.
function Selisih({ delta }) {
  const { persen, teks } = delta;
  const ada = persen !== null && persen !== undefined;
  const naik = ada && persen > 0;
  const turun = ada && persen < 0;
  const warna = naik ? "text-secondary" : turun ? "text-red-600" : "text-quaternary";
  return (
    <p className="mt-2 flex flex-wrap items-baseline gap-x-2 text-xs">
      <span className={cx("font-semibold", warna)}>
        {ada ? (
          <>
            {naik && <span aria-hidden="true">▲ </span>}
            {turun && <span aria-hidden="true">▼ </span>}
            <span className="sr-only">{naik ? "Naik " : turun ? "Turun " : "Tidak berubah "}</span>
            {formatPersenAngka(persen, { tanda: true })}
          </>
        ) : (
          <>
            <span aria-hidden="true">—</span>
            <span className="sr-only">Tanpa pembanding</span>
          </>
        )}
      </span>
      {teks && <span className="text-quaternary/80">{teks}</span>}
    </p>
  );
}

// Kartu angka ringkas (Dashboard dan halaman Laporan).
//   to: bila diisi, seluruh kartu menjadi tautan · delta: lihat Selisih (tidak diisi = tanpa baris selisih)
//   hint: keterangan kecil di bawah angka · negatif: angka dicetak merah (tanda minus tetap harus ada di `value`)
export function KartuStat({ label, value, to, delta, hint, negatif = false }) {
  const isi = (
    <div className="h-full rounded-lg border border-quaternary/15 bg-white p-5">
      <p className="text-sm text-quaternary">{label}</p>
      <p className={cx("mt-2 text-2xl font-extrabold", negatif ? "text-red-600" : "text-primary")}>{value}</p>
      {delta !== undefined && <Selisih delta={delta ?? { persen: null }} />}
      {hint && <p className="mt-1 text-xs text-quaternary/80">{hint}</p>}
    </div>
  );
  return to ? (
    <Link to={to} className="block h-full transition hover:-translate-y-0.5">
      {isi}
    </Link>
  ) : (
    isi
  );
}

// Label kecil berbentuk pil dengan penjelasan yang muncul saat disorot atau difokus keyboard (mis. "Perkiraan", "Berjalan").
export function Penanda({ children, penjelasan, className }) {
  const id = useId();
  return (
    <span className="group relative inline-block">
      <span
        tabIndex={0}
        aria-describedby={id}
        className={cx(
          "inline-block cursor-help rounded-full px-2.5 py-1 text-xs font-medium outline-none focus-visible:ring-2 focus-visible:ring-secondary/40",
          className,
        )}
      >
        {children}
      </span>
      <span
        id={id}
        role="tooltip"
        className="pointer-events-none absolute top-full left-0 z-20 mt-1 hidden w-64 rounded-lg bg-accentThrd p-2 text-xs font-normal text-white shadow-lg group-focus-within:block group-hover:block"
      >
        {penjelasan}
      </span>
    </span>
  );
}

// Tombol "i" kecil dengan penjelasan, untuk judul kolom tabel. Beda dengan Penanda: penjelasannya memakai posisi `fixed`
// (dihitung dari tombol), jadi tidak terpotong oleh wadah tabel yang bisa digulir ke samping. Muncul saat disorot atau difokus
// keyboard, hilang dengan Escape (WCAG 1.4.13). Teksnya selalu ada di DOM (tersembunyi secara visual) sehingga pembaca layar
// membacanya lewat aria-describedby. `label` = nama kolom, dipakai untuk nama tombol.
export function Petunjuk({ label, children }) {
  const id = useId();
  const tombol = useRef(null);
  const [posisi, setPosisi] = useState(null);

  const buka = useCallback(() => {
    const r = tombol.current?.getBoundingClientRect();
    if (!r) return;
    const lebar = 256; // = w-64
    const tinggi = 160;
    const kiri = Math.max(8, Math.min(r.left - 8, window.innerWidth - lebar - 8));
    const atas = r.bottom + tinggi + 8 > window.innerHeight ? Math.max(8, r.top - tinggi - 6) : r.bottom + 6;
    setPosisi({ top: atas, left: kiri });
  }, []);

  useEffect(() => {
    if (!posisi) return undefined;
    const perbarui = () => buka();
    window.addEventListener("scroll", perbarui, true);
    window.addEventListener("resize", perbarui);
    return () => {
      window.removeEventListener("scroll", perbarui, true);
      window.removeEventListener("resize", perbarui);
    };
  }, [posisi, buka]);

  return (
    <span className="ml-1 inline-block align-middle">
      <button
        ref={tombol}
        type="button"
        aria-label={`Penjelasan kolom ${label}`}
        aria-describedby={id}
        onMouseEnter={buka}
        onMouseLeave={() => setPosisi(null)}
        onFocus={buka}
        onBlur={() => setPosisi(null)}
        onKeyDown={(e) => e.key === "Escape" && setPosisi(null)}
        className="inline-flex h-11 w-11 shrink-0 cursor-help items-center justify-center rounded-full border border-quaternary/40 text-xs leading-none font-bold text-quaternary outline-none hover:bg-tertiary/30 focus-visible:ring-2 focus-visible:ring-secondary/40"
      >
        <span aria-hidden="true">i</span>
      </button>
      <span
        id={id}
        role="tooltip"
        style={posisi ?? undefined}
        className={
          posisi
            ? "pointer-events-none fixed z-50 w-64 rounded-lg bg-accentThrd p-2 text-xs font-normal whitespace-normal text-white shadow-lg"
            : "sr-only"
        }
      >
        {children}
      </span>
    </span>
  );
}
