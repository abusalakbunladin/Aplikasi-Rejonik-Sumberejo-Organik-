import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import "./katalog-geser.css";

// ===== Pengaturan carousel katalog (ubah angka di sini) =====
const AMBANG_DESKTOP = 3; // layar >= 1024px: geser otomatis aktif bila produk lebih dari 3
const AMBANG_MOBILE = 1; // layar < 1024px: geser otomatis aktif bila produk lebih dari 1
const KECEPATAN = 30; // piksel per detik; makin kecil makin pelan
const RAMP = 500; // ms: kenaikan kecepatan bertahap saat mulai/berlanjut
const JEDA_MASUK = 800; // ms: tunggu setelah carousel terlihat sebelum mulai bergeser
const JEDA_SENTUH = 400; // ms: jeda setelah sentuhan selesai agar momentum swipe tidak dilawan
const JEDA_SCROLL_LUAR = 700; // ms: jeda setelah scroll manual, trackpad, atau tombol navigasi
const JEDA_TITIK = 2000; // ms: jeda setelah pengunjung mengetuk titik penanda
const JEDA_UJUNG = 1500; // ms: jeda di ujung sebelum arah otomatis dibalik
const AMBANG_DRAG = 5; // px: gerakan minimum sebelum dianggap drag
const PERILAKU_UJUNG = "bolak-balik"; // "bolak-balik" atau "berhenti"

const MQ_DESKTOP = "(min-width: 1024px)";
// Produk Unggulan mengikuti breakpoint `lg` Tailwind agar susunan desktop lama tetap sama.
const MQ_LG_TAILWIND = "(min-width: 64rem)";
const MQ_KURANGI_GERAK = "(prefers-reduced-motion: reduce)";

// Dibaca hanya ketika ada interaksi; simpan pembacaan jam di luar render React.
function waktuSekarang() {
  return performance.now();
}

function useMedia(query) {
  return useSyncExternalStore(
    (cb) => {
      const m = window.matchMedia(query);
      m.addEventListener("change", cb);
      return () => m.removeEventListener("change", cb);
    },
    () => window.matchMedia(query).matches,
    () => false,
  );
}

/**
 * Carousel kartu produk untuk halaman Produk dan Produk Unggulan di Beranda.
 * - Katalog: HP satu kartu penuh per layar; desktop tiga kartu.
 * - Geser otomatis tidak memakai scroll-snap dan berhenti saat pengguna berinteraksi.
 * - Sentuhan ditangani sebagai drag horizontal; touch-action: pan-y tetap membebaskan gulir vertikal halaman.
 * - Produk Unggulan hanya menjadi carousel di bawah breakpoint `lg`; susunan desktop tetap display: contents.
 */
export default function KatalogGeser({ jumlah, label = "Daftar produk", varian = "katalog", children }) {
  const beranda = varian === "beranda";
  const desktop = useMedia(beranda ? MQ_LG_TAILWIND : MQ_DESKTOP);
  const kurangiGerak = useMedia(MQ_KURANGI_GERAK);
  const geserRef = useRef(null);
  const jalurRef = useRef(null);
  const [meluap, setMeluap] = useState(false);
  const [indeks, setIndeks] = useState(0);
  const [ujung, setUjung] = useState({ kiri: true, kanan: false });

  // Status per-frame disimpan di ref agar animasi tidak memicu render setiap frame.
  const st = useRef({
    pos: 0,
    terlihat: false,
    tabAktif: true,
    ditekan: false,
    fokus: false,
    jedaSampai: 0,
    jedaUjung: 0,
    arah: 1,
    drag: null,
    habisDrag: false,
  });

  const ambang = desktop ? (beranda ? Infinity : AMBANG_DESKTOP) : AMBANG_MOBILE;
  const bisaGeser = jumlah > ambang && meluap;
  const autoAktif = bisaGeser && !kurangiGerak;

  const perbaruiUjung = useCallback(() => {
    const el = geserRef.current;
    if (!el) return;
    const maks = Math.max(0, el.scrollWidth - el.clientWidth);
    const berikut = { kiri: el.scrollLeft <= 2, kanan: el.scrollLeft >= maks - 2 };
    setUjung((sebelumnya) =>
      sebelumnya.kiri === berikut.kiri && sebelumnya.kanan === berikut.kanan ? sebelumnya : berikut,
    );
  }, []);

  // Kartu yang paling dekat ke tepi kiri, untuk titik penanda Beranda.
  const hitungIndeks = useCallback(() => {
    const el = geserRef.current;
    const jalur = jalurRef.current;
    if (!el || !jalur || jalur.children.length === 0) return;
    const maks = el.scrollWidth - el.clientWidth;
    if (maks > 1 && el.scrollLeft >= maks - 2) {
      setIndeks(jalur.children.length - 1);
      perbaruiUjung();
      return;
    }
    const tepi = el.getBoundingClientRect().left + (parseFloat(getComputedStyle(jalur).paddingLeft) || 0);
    let terdekat = 0;
    let selisih = Infinity;
    for (let i = 0; i < jalur.children.length; i += 1) {
      const beda = Math.abs(jalur.children[i].getBoundingClientRect().left - tepi);
      if (beda < selisih) {
        selisih = beda;
        terdekat = i;
      }
    }
    setIndeks((sebelumnya) => (sebelumnya === terdekat ? sebelumnya : terdekat));
    perbaruiUjung();
  }, [perbaruiUjung]);

  const geserKe = (arah) => {
    const el = geserRef.current;
    if (!el) return;
    const jalur = jalurRef.current;
    const kartu = jalur?.children[0];
    const jarakKartu = kartu ? kartu.getBoundingClientRect().width : el.clientWidth;
    const jarak = jarakKartu + 16; // satu kartu per langkah agar produk tidak terlewati
    const tujuan = Math.min(Math.max(el.scrollLeft + arah * jarak, 0), el.scrollWidth - el.clientWidth);
    st.current.arah = arah;
    st.current.pos = el.scrollLeft;
    st.current.jedaUjung = 0;
    st.current.jedaSampai = waktuSekarang() + JEDA_SCROLL_LUAR;
    el.scrollTo({ left: tujuan, behavior: kurangiGerak ? "auto" : "smooth" });
  };

  // Titik penanda di Beranda menggeser kartu dengan transisi browser yang halus.
  const keKartu = (i) => {
    const el = geserRef.current;
    const jalur = jalurRef.current;
    const kartu = jalur?.children[i];
    if (!el || !kartu) return;
    const tepi = el.getBoundingClientRect().left + (parseFloat(getComputedStyle(jalur).paddingLeft) || 0);
    const maks = el.scrollWidth - el.clientWidth;
    const tujuan = Math.min(Math.max(el.scrollLeft + (kartu.getBoundingClientRect().left - tepi), 0), maks);
    st.current.pos = el.scrollLeft;
    st.current.jedaUjung = 0;
    st.current.jedaSampai = waktuSekarang() + JEDA_TITIK;
    el.scrollTo({ left: tujuan, behavior: kurangiGerak ? "auto" : "smooth" });
  };

  // Ukur ulang jika viewport atau ukuran kartu berubah.
  useEffect(() => {
    const el = geserRef.current;
    const jalur = jalurRef.current;
    if (!el || !jalur) return undefined;
    const ukur = () => {
      setMeluap(el.scrollWidth - el.clientWidth > 1);
      perbaruiUjung();
      hitungIndeks();
    };
    ukur();
    const ro = new ResizeObserver(ukur);
    ro.observe(el);
    ro.observe(jalur);
    return () => ro.disconnect();
  }, [jumlah, hitungIndeks, perbaruiUjung]);

  // Mesin animasi. Tab tersembunyi, fokus keyboard, sentuhan, dan reduced-motion semuanya menghentikan gerak otomatis.
  useEffect(() => {
    const el = geserRef.current;
    if (!el || !autoAktif) return undefined;
    const s = st.current;
    s.pos = el.scrollLeft;
    s.tabAktif = document.visibilityState !== "hidden";

    const saatVisibilitasBerubah = () => {
      s.tabAktif = document.visibilityState === "visible";
      if (s.tabAktif) s.jedaSampai = Math.max(s.jedaSampai, performance.now() + JEDA_SCROLL_LUAR);
    };
    document.addEventListener("visibilitychange", saatVisibilitasBerubah);

    const io = new IntersectionObserver(
      ([entri]) => {
        s.terlihat = entri.isIntersecting;
        if (entri.isIntersecting) s.jedaSampai = Math.max(s.jedaSampai, performance.now() + JEDA_MASUK);
      },
      { threshold: 0.35 },
    );
    io.observe(el);

    let raf = 0;
    let terakhir = 0;
    let laju = 0;
    const tick = (waktu) => {
      raf = requestAnimationFrame(tick);
      const dt = terakhir ? Math.min(waktu - terakhir, 64) : 16;
      terakhir = waktu;

      // Perubahan dari swipe, trackpad, atau scroll manual: sinkronkan posisi dan arah tanpa menarik balik pengguna.
      const bedaManual = el.scrollLeft - s.pos;
      if (Math.abs(bedaManual) > 1.5) {
        s.pos = el.scrollLeft;
        s.arah = bedaManual > 0 ? 1 : -1;
        s.jedaUjung = 0;
        s.jedaSampai = Math.max(s.jedaSampai, waktu + JEDA_SCROLL_LUAR);
      }

      if (!s.tabAktif || !s.terlihat || s.ditekan || s.fokus || waktu < s.jedaSampai) {
        laju = 0;
        return;
      }

      const maks = Math.max(0, el.scrollWidth - el.clientWidth);
      if (maks <= 1) return;
      if (s.jedaUjung > waktu) {
        laju = 0;
        return;
      }
      if (s.jedaUjung && waktu >= s.jedaUjung) s.jedaUjung = 0;

      if (s.arah > 0 && s.pos >= maks - 0.5) {
        s.pos = maks;
        el.scrollLeft = maks;
        laju = 0;
        if (PERILAKU_UJUNG === "bolak-balik") {
          s.arah = -1;
          s.jedaUjung = waktu + JEDA_UJUNG;
        }
        return;
      }
      if (s.arah < 0 && s.pos <= 0.5) {
        s.pos = 0;
        el.scrollLeft = 0;
        laju = 0;
        if (PERILAKU_UJUNG === "bolak-balik") {
          s.arah = 1;
          s.jedaUjung = waktu + JEDA_UJUNG;
        }
        return;
      }

      laju = Math.min(1, laju + dt / RAMP);
      s.pos = Math.min(maks, Math.max(0, s.pos + (s.arah * KECEPATAN * laju * dt) / 1000));
      el.scrollLeft = s.pos;
    };
    raf = requestAnimationFrame(tick);

    return () => {
      cancelAnimationFrame(raf);
      io.disconnect();
      document.removeEventListener("visibilitychange", saatVisibilitasBerubah);
    };
  }, [autoAktif]);

  // Mouse / stylus / sentuhan. Sentuhan horizontal ditangani di JS agar touch-action: pan-y
  // tetap mengizinkan halaman bergerak vertikal pada HP.
  const mulaiDrag = (e) => {
    if (!bisaGeser) return;
    if (e.pointerType === "mouse" && e.button !== 0) return;
    const s = st.current;
    s.habisDrag = false;
    s.drag = {
      id: e.pointerId,
      x: e.clientX,
      y: e.clientY,
      kiri: geserRef.current.scrollLeft,
      tipe: e.pointerType,
      pindah: false,
    };
    s.ditekan = true;
  };

  const gerakDrag = (e) => {
    const s = st.current;
    const d = s.drag;
    if (!d || e.pointerId !== d.id) return;
    const el = geserRef.current;
    const dx = e.clientX - d.x;
    const dy = e.clientY - d.y;

    if (!d.pindah) {
      // Gerakan vertikal tetap menjadi milik browser agar halaman tetap bisa digulir.
      if (d.tipe !== "mouse" && Math.abs(dy) > Math.abs(dx) && Math.abs(dy) > 8) {
        s.drag = null;
        s.ditekan = false;
        s.jedaSampai = Math.max(s.jedaSampai, performance.now() + JEDA_SENTUH);
        return;
      }
      if (Math.abs(dx) < AMBANG_DRAG) return;
      if (d.tipe !== "mouse" && Math.abs(dy) > Math.abs(dx)) return;
      d.pindah = true;
      el.setPointerCapture(e.pointerId);
      el.dataset.menggeser = "true";
    }

    el.scrollLeft = d.kiri - dx;
    s.pos = el.scrollLeft;
    s.arah = dx < 0 ? 1 : -1;
  };

  const akhiriDrag = (e) => {
    const s = st.current;
    const d = s.drag;
    if (!d || (e.pointerId != null && e.pointerId !== d.id)) return;
    const el = geserRef.current;
    if (d.pindah) {
      s.habisDrag = true;
      if (el) delete el.dataset.menggeser;
    }
    s.drag = null;
    s.ditekan = false;
    s.pos = el?.scrollLeft ?? s.pos;
    s.jedaSampai = Math.max(s.jedaSampai, performance.now() + JEDA_SENTUH);
  };

  const cegahKlikSetelahDrag = (e) => {
    const s = st.current;
    if (s.habisDrag) {
      e.preventDefault();
      e.stopPropagation();
    }
    s.habisDrag = false;
  };

  const saatFokus = (e) => {
    if (e.target.matches?.(":focus-visible")) st.current.fokus = true;
  };
  const saatLepasFokus = (e) => {
    if (!e.currentTarget.contains(e.relatedTarget)) st.current.fokus = false;
  };

  return (
    <div
      className={`katalog-bingkai${beranda ? " katalog-bingkai--beranda" : ""}`}
      onFocusCapture={saatFokus}
      onBlurCapture={saatLepasFokus}
    >
      <div
        ref={geserRef}
        className={`katalog-geser${beranda ? " katalog-geser--beranda" : ""}`}
        role="region"
        aria-label={label}
        tabIndex={bisaGeser ? 0 : -1}
        data-bisa-geser={bisaGeser ? "true" : "false"}
        onPointerDown={mulaiDrag}
        onPointerMove={gerakDrag}
        onPointerUp={akhiriDrag}
        onPointerCancel={akhiriDrag}
        onPointerLeave={akhiriDrag}
        onLostPointerCapture={akhiriDrag}
        onClickCapture={cegahKlikSetelahDrag}
        onDragStart={(e) => e.preventDefault()}
        onScroll={beranda ? hitungIndeks : perbaruiUjung}
        onKeyDown={(e) => {
          if (e.target !== e.currentTarget) return;
          if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
            e.preventDefault();
            geserKe(e.key === "ArrowRight" ? 1 : -1);
          }
        }}
      >
        <div ref={jalurRef} className={`katalog-jalur${beranda ? " katalog-jalur--beranda" : ""}`}>
          {children}
        </div>
      </div>

      {!beranda && bisaGeser && (
        <>
          <button
            type="button"
            className="katalog-panah katalog-panah--kiri"
            aria-label="Geser katalog ke kiri"
            onClick={() => geserKe(-1)}
            disabled={ujung.kiri}
          >
            <span aria-hidden="true">‹</span>
          </button>
          <button
            type="button"
            className="katalog-panah katalog-panah--kanan"
            aria-label="Geser katalog ke kanan"
            onClick={() => geserKe(1)}
            disabled={ujung.kanan}
          >
            <span aria-hidden="true">›</span>
          </button>
        </>
      )}

      {beranda && bisaGeser && (
        <div className="katalog-titik" role="group" aria-label={`Pilih ${label.toLowerCase()}`}>
          {Array.from({ length: jumlah }, (_, i) => (
            <button
              key={i}
              type="button"
              className="katalog-titik__tombol"
              aria-label={`Tampilkan produk ${i + 1} dari ${jumlah}`}
              aria-current={i === indeks ? "true" : undefined}
              onClick={() => keKartu(i)}
            >
              <span />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
