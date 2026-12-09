import { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { pulihkanFokus, useKunciGulir } from "../useKunciGulir.js";

const MODAL_AKTIF = [];
const PEMILIH_FOKUS = [
  "a[href]",
  "area[href]",
  'input:not([disabled]):not([type="hidden"])',
  "select:not([disabled])",
  "textarea:not([disabled])",
  "button:not([disabled])",
  '[tabindex]:not([tabindex="-1"])',
].join(",");

function daftarFokus(dialog) {
  return [...(dialog?.querySelectorAll(PEMILIH_FOKUS) ?? [])].filter((elemen) =>
    !elemen.hasAttribute("hidden") && elemen.getAttribute("aria-hidden") !== "true" &&
    elemen.getClientRects().length > 0,
  );
}

export default function ModalDasar({
  terbuka,
  onTutup,
  sibuk = false,
  judulId,
  label,
  fokusAwalRef,
  header,
  footer,
  children,
  lebar = "max-w-2xl",
  kelasDialog = "",
  kelasBadan = "",
  kelasOverlay = "",
  zIndex = "z-[70]",
  onKeyDown,
  tutupKlikLatar = true,
}) {
  const dialogRef = useRef(null);
  const tokenRef = useRef(null);
  const onTutupRef = useRef(onTutup);
  const onKeyDownRef = useRef(onKeyDown);
  const sibukRef = useRef(sibuk);
  useEffect(() => {
    onTutupRef.current = onTutup;
    onKeyDownRef.current = onKeyDown;
    sibukRef.current = sibuk;
  }, [onTutup, onKeyDown, sibuk]);
  useKunciGulir(terbuka);

  useEffect(() => {
    if (!terbuka) return undefined;
    const fokusSebelumnya = document.activeElement;
    const token = Symbol("modal");
    tokenRef.current = token;
    MODAL_AKTIF.push(token);

    const timer = window.setTimeout(() => {
      if (MODAL_AKTIF.at(-1) !== token) return;
      const tujuan = fokusAwalRef?.current || daftarFokus(dialogRef.current)[0] || dialogRef.current;
      pulihkanFokus(tujuan);
    }, 0);

    function tanganiKeydown(event) {
      if (MODAL_AKTIF.at(-1) !== token) return;
      onKeyDownRef.current?.(event);
      if (event.defaultPrevented) return;
      if (event.key === "Escape") {
        event.preventDefault();
        if (!sibukRef.current) onTutupRef.current?.();
        return;
      }
      if (event.key !== "Tab") return;
      const fokus = daftarFokus(dialogRef.current);
      if (!fokus.length) {
        event.preventDefault();
        pulihkanFokus(dialogRef.current);
        return;
      }
      const pertama = fokus[0];
      const terakhir = fokus[fokus.length - 1];
      if (event.shiftKey && (document.activeElement === pertama || !dialogRef.current.contains(document.activeElement))) {
        event.preventDefault();
        pulihkanFokus(terakhir);
      } else if (!event.shiftKey && (document.activeElement === terakhir || !dialogRef.current.contains(document.activeElement))) {
        event.preventDefault();
        pulihkanFokus(pertama);
      }
    }

    window.addEventListener("keydown", tanganiKeydown, true);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("keydown", tanganiKeydown, true);
      const indeks = MODAL_AKTIF.lastIndexOf(token);
      if (indeks >= 0) MODAL_AKTIF.splice(indeks, 1);
      if (tokenRef.current === token) tokenRef.current = null;
      pulihkanFokus(fokusSebelumnya);
    };
  }, [terbuka, fokusAwalRef]);

  if (!terbuka) return null;

  return createPortal(
    <div
      className={`modal-dasar-overlay fixed inset-0 ${zIndex} flex items-center justify-center overflow-y-auto overscroll-contain bg-black/55 p-2 sm:p-4 ${kelasOverlay}`}
      role="presentation"
      onMouseDown={(event) => {
        if (tutupKlikLatar && event.target === event.currentTarget && !sibuk) onTutup?.();
      }}
    >
      <section
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={judulId}
        aria-label={!judulId ? label : undefined}
        tabIndex={-1}
        className={`modal-dasar-dialog flex w-full ${lebar} flex-col overflow-hidden rounded-xl bg-white shadow-2xl outline-none ${kelasDialog}`}
        onMouseDown={(event) => event.stopPropagation()}
      >
        {header && <header className="shrink-0 border-b border-quaternary/15 bg-white">{header}</header>}
        <div className={`modal-dasar-badan min-h-0 flex-1 overflow-y-auto overscroll-contain ${kelasBadan || "p-4"}`}>{children}</div>
        {footer && <footer className="shrink-0 border-t border-quaternary/15 bg-white">{footer}</footer>}
      </section>
    </div>,
    document.body,
  );
}
