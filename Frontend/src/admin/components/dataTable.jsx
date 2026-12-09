import { useMemo, useState } from "react";
import { cx, LABEL_TAHAP } from "../utils.js";

// Pembanding teks untuk pengurutan: "2 kg" sebelum "10 kg", huruf besar/kecil dianggap sama.
const pembandingTeks = new Intl.Collator("id", {
  numeric: true,
  sensitivity: "base",
});

function urutkanBaris(rows, urut, kolom) {
  if (!urut || !kolom) return rows;
  const ambil = kolom.sortValue ?? ((r) => r[kolom.key]);
  const arah = urut.arah === "desc" ? -1 : 1;
  return rows
    .map((row, indeks) => ({ row, indeks, nilai: ambil(row) }))
    .sort((a, b) => {
      const kosongA = a.nilai === null || a.nilai === undefined;
      const kosongB = b.nilai === null || b.nilai === undefined;
      if (kosongA || kosongB) {
        if (kosongA && kosongB) return a.indeks - b.indeks;
        return kosongA ? 1 : -1; // yang kosong selalu di bawah, apa pun arahnya
      }
      const banding =
        typeof a.nilai === "number" && typeof b.nilai === "number"
          ? a.nilai - b.nilai
          : pembandingTeks.compare(String(a.nilai), String(b.nilai));
      return banding * arah || a.indeks - b.indeks; // sama nilai: urutan semula (stabil)
    })
    .map((x) => x.row);
}

// Tabel generik: tinggal kasih daftar kolom + baris data.
// columns: [{ key, label, render?: (row) => node, className?, sortable?, sortValue?: (row) => number | string }]
//   className dipakai di <th> dan <td> (mis. "text-right tabular-nums" untuk kolom angka).
//   sortable: header menjadi tombol pengurut (aria-sort di <th>). Klik pertama pada kolom angka = terbesar dulu.
// onRowClick(row): baris bisa difokus dan dibuka dengan Enter atau Spasi.
// footer: { [key kolom]: node } -> satu baris total di bawah (hanya tampil bila ada baris data).
// defaultSort: { key, arah: "asc" | "desc" } · wadahClassName: mis. "max-h-96" agar header lengket saat isi bergulir.
// emptyText boleh berupa node (mis. teks + tombol).
export default function DataTable({
  columns,
  rows,
  loading,
  error,
  emptyText = "Belum ada data.",
  rowKey = "id",
  onRowClick,
  footer,
  defaultSort,
  wadahClassName,
  ariaLabel,
}) {
  const kolomTotal = columns.length;
  const [urut, setUrut] = useState(defaultSort ?? null);
  const kolomUrut = columns.find((c) => c.key === urut?.key && c.sortable);
  const baris = useMemo(
    () => urutkanBaris(rows, urut, kolomUrut),
    [rows, urut, kolomUrut],
  );
  const klik = typeof onRowClick === "function";
  const adaData = !loading && !error && rows.length > 0;

  function urutkanDengan(kolom) {
    setUrut((sekarang) => {
      if (sekarang?.key === kolom.key)
        return {
          key: kolom.key,
          arah: sekarang.arah === "asc" ? "desc" : "asc",
        };
      const contoh = rows
        .map(kolom.sortValue ?? ((r) => r[kolom.key]))
        .find((v) => v !== null && v !== undefined);
      return {
        key: kolom.key,
        arah: typeof contoh === "number" ? "desc" : "asc",
      };
    });
  }

  function ariaSort(kolom) {
    if (!kolom.sortable) return undefined;
    if (urut?.key !== kolom.key) return "none";
    return urut.arah === "asc" ? "ascending" : "descending";
  }

  return (
    <div
      className={cx(
        "w-full overflow-x-auto overscroll-contain rounded-lg border border-quaternary/15 bg-white",
        wadahClassName,
      )}
    >
      <table
        className="w-full min-w-max text-left text-sm"
        aria-label={ariaLabel}
        aria-busy={loading ? true : undefined}
      >
        <thead>
          <tr>
            {columns.map((col) => {
              const aktif = urut?.key === col.key;
              return (
                <th
                  key={col.key}
                  scope="col"
                  aria-sort={ariaSort(col)}
                  // Latar berlapis (putih + rona) menggantikan bg-tertiary/30 pada <tr>: tampilannya sama, tetapi tidak tembus
                  // pandang saat header lengket. Garis bawah memakai bayangan karena border sel tidak ikut lengket.
                  className={cx(
                    "sticky top-0 z-10 bg-white bg-linear-to-b from-tertiary/30 to-tertiary/30 px-4 py-3 font-semibold whitespace-nowrap text-accentThrd shadow-[inset_0_-1px_0_rgb(87_70_52/0.15)]",
                    col.className,
                  )}
                >
                  {col.sortable ? (
                    <button
                      type="button"
                      onClick={() => urutkanDengan(col)}
                      className="inline-flex min-h-11 cursor-pointer items-center gap-1 rounded px-1 font-semibold whitespace-nowrap hover:underline focus-visible:outline-2 focus-visible:outline-secondary"
                    >
                      {col.label}
                      <span
                        aria-hidden="true"
                        className={cx("text-xs", !aktif && "opacity-40")}
                      >
                        {aktif ? (urut.arah === "asc" ? "▲" : "▼") : "↕"}
                      </span>
                    </button>
                  ) : (
                    col.label
                  )}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {loading && (
            <tr>
              <td
                colSpan={kolomTotal}
                className="px-4 py-6 text-center text-quaternary/70"
              >
                Memuat data…
              </td>
            </tr>
          )}

          {!loading && error && (
            <tr>
              <td
                colSpan={kolomTotal}
                className="px-4 py-6 text-center text-red-600"
              >
                <span role="alert">{error}</span>
              </td>
            </tr>
          )}

          {!loading && !error && rows.length === 0 && (
            <tr>
              <td
                colSpan={kolomTotal}
                className="px-4 py-6 text-center text-quaternary/70"
              >
                {emptyText}
              </td>
            </tr>
          )}

          {adaData &&
            baris.map((row, i) => (
              <tr
                key={row[rowKey] ?? i}
                tabIndex={klik ? 0 : undefined}
                onClick={klik ? () => onRowClick(row) : undefined}
                onKeyDown={
                  klik
                    ? (e) => {
                        if (e.target !== e.currentTarget) return; // tombol/tautan di dalam baris mengurus dirinya sendiri
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault(); // Spasi tidak boleh menggulir halaman
                          onRowClick(row);
                        }
                      }
                    : undefined
                }
                className={cx(
                  "border-b border-quaternary/10 last:border-0 hover:bg-tertiary/15",
                  klik &&
                    "cursor-pointer focus-visible:bg-tertiary/25 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-secondary",
                )}
              >
                {columns.map((col) => (
                  <td
                    key={col.key}
                    className={cx(
                      "px-4 py-3 text-accentThrd",
                      col.className,
                    )}
                  >
                    {col.render ? col.render(row) : (row[col.key] ?? "-")}
                  </td>
                ))}
              </tr>
            ))}
        </tbody>
        {footer && adaData && (
          <tfoot>
            <tr className="border-t border-quaternary/25 bg-tertiary/20 font-semibold">
              {columns.map((col) => (
                <td
                  key={col.key}
                  className={cx("px-4 py-3 text-accentThrd", col.className)}
                >
                  {footer[col.key] ?? ""}
                </td>
              ))}
            </tr>
          </tfoot>
        )}
      </table>
    </div>
  );
}

const GAYA_STATUS = {
  menunggu: "bg-amber-100 text-amber-700",
  menunggu_alamat: "bg-amber-100 text-amber-700",
  menunggu_pembayaran: "bg-sky-100 text-sky-700",
  dikonfirmasi: "bg-secondary/15 text-secondary",
  ditolak: "bg-red-100 text-red-700",
  kedaluwarsa: "bg-slate-200 text-slate-700",
  dibatalkan: "bg-slate-200 text-slate-700",
  aktif: "bg-secondary/15 text-secondary",
  lolos: "bg-secondary/15 text-secondary",
  retur: "bg-red-100 text-red-700",
  habis: "bg-red-100 text-red-700",
  rendah: "bg-amber-100 text-amber-700",
  aman: "bg-secondary/15 text-secondary",
};

export function StatusBadge({ value }) {
  const gaya = GAYA_STATUS[value] || "bg-quaternary/10 text-quaternary";
  return (
    <span
      className={cx(
        "inline-block rounded-full px-2.5 py-1 text-xs font-medium capitalize",
        gaya,
      )}
    >
      {LABEL_TAHAP[value] ?? value}
    </span>
  );
}
