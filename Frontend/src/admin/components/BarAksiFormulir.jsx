/** Bilah aksi yang tetap terjangkau pada formulir panjang di area gulir admin. */
export default function BarAksiFormulir({ galat, status, children, className = "" }) {
  return (
    <div className={`sticky bottom-0 z-20 -mx-1 mt-2 flex flex-wrap items-center gap-3 border-t border-quaternary/15 bg-white/95 px-3 py-3 shadow-[0_-8px_18px_rgba(0,0,0,0.06)] backdrop-blur-sm ${className}`}>
      <div className="mr-auto min-w-0 flex-1 basis-full sm:basis-auto" aria-live="polite">
        {galat ? <p role="alert" className="text-sm text-red-700">{galat}</p> : null}
        {!galat && status ? <p role="status" className="text-sm text-secondary">{status}</p> : null}
      </div>
      <div className="flex flex-wrap items-center justify-end gap-2">{children}</div>
    </div>
  );
}
