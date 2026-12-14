import { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import * as api from "../api.js";
import BatasGalat from "../../lib/BatasGalat.jsx";
import { useAuth } from "../useAuth.js";
import { mulaiPollingTerlihat } from "../../lib/polling.js";
import { cx } from "../utils.js";

const NAV_GROUPS = [
  {
    label: "Ringkasan",
    items: [{ to: "/admin", label: "Dashboard", end: true }],
  },
  {
    label: "Katalog",
    items: [
      { to: "/admin/kategori", label: "Kategori" },
      { to: "/admin/produk", label: "Produk & Varian" },
    ],
  },
  {
    label: "Produksi",
    items: [
      { to: "/admin/pemasok", label: "Pemasok" },
      { to: "/admin/penerimaan", label: "Penerimaan Bahan Baku" },
      { to: "/admin/penggilingan", label: "Penggilingan" },
      { to: "/admin/hasil-giling", label: "Hasil Giling" },
      { to: "/admin/pengemasan", label: "Pengemasan" },
    ],
  },
  {
    label: "Penjualan",
    items: [
      { to: "/admin/order", label: "Pesanan" },
      { to: "/admin/penyesuaian-stok", label: "Penyesuaian Stok" },
    ],
  },
  {
    label: "Konten Situs",
    items: [
      { to: "/admin/media", label: "Media (Gambar)" },
      { to: "/admin/konten", label: "Konten Halaman" },
      { to: "/admin/pesan-masuk", label: "Pesan Masuk" },
    ],
  },
  {
    label: "Laporan",
    items: [{ to: "/admin/laporan", label: "Laporan" }],
  },
  {
    label: "Penanganan Pembeli",
    ownerOnly: true,
    items: [{ to: "/admin/penanganan-pembeli", label: "Pengatur Akun Pembeli" }],
  },
  {
    label: "Keamanan Akun",
    items: [{ to: "/admin/reset-kata-sandi", label: "Permintaan Lupa Kata Sandi" }],
  },
];

function judulHalamanAktif(pathname) {
  for (const grup of NAV_GROUPS) {
    for (const item of grup.items) {
      if (item.end ? pathname === item.to : pathname.startsWith(item.to)) {
        return item.label;
      }
    }
  }
  return "Panel Admin";
}

// Jumlah pesanan yang masih menunggu alamat dikonfirmasi (dicek tiap 30 detik), supaya pesanan baru
// dari halaman /pesan langsung terlihat di menu tanpa harus membuka halaman Pesanan.
function useJumlahMenunggu() {
  const [jumlah, setJumlah] = useState(0);
  useEffect(() => {
    let batal = false;
    const hentikanPolling = mulaiPollingTerlihat(async () => {
      try {
        const ringkasan = await api.getOrderRingkasan();
        if (!batal) setJumlah(ringkasan.per_tahap?.menunggu_alamat ?? 0);
      } catch {
        /* kegagalan ditampilkan di halaman Pesanan, di sini cukup diabaikan */
      }
    }, 30000);
    return () => {
      batal = true;
      hentikanPolling();
    };
  }, []);
  return jumlah;
}

// Jumlah pesan dari formulir Kontak yang belum dibaca (dicek tiap 60 detik).
function useJumlahPesanBaru() {
  const [jumlah, setJumlah] = useState(0);
  useEffect(() => {
    let batal = false;
    const hentikanPolling = mulaiPollingTerlihat(async () => {
      try {
        const r = await api.getRingkasanPesanKontak();
        if (!batal) setJumlah(r.belum_dibaca);
      } catch {
        /* kegagalan ditampilkan di halaman Pesan Masuk, di sini cukup diabaikan */
      }
    }, 60000);
    return () => {
      batal = true;
      hentikanPolling();
    };
  }, []);
  return jumlah;
}

// Versi backend yang sedang berjalan (dari /konfigurasi), supaya terlihat bila backend belum di-restart setelah update.
function useVersiBackend() {
  const [versi, setVersi] = useState(null);
  useEffect(() => {
    let batal = false;
    (async () => {
      try {
        const k = await api.getKonfigurasi();
        if (!batal) setVersi(k.versi);
      } catch {
        /* tidak penting: hanya info */
      }
    })();
    return () => {
      batal = true;
    };
  }, []);
  return versi;
}

export default function AdminLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const shellRef = useRef(null);

  // Browser yang belum mendukung overflow:clip dapat menggulir elemen shell
  // secara programatik. Kembalikan ke nol; gulir sah hanya ada di nav dan main.
  useEffect(() => {
    const shell = shellRef.current;
    const dukungClipDvh = globalThis.CSS?.supports?.("overflow", "clip") && globalThis.CSS?.supports?.("height", "100dvh");
    if (!shell || dukungClipDvh) return undefined;
    const jagaPosisi = (event) => {
      if (event.target === shell && shell.scrollTop !== 0) shell.scrollTop = 0;
    };
    shell.addEventListener("scroll", jagaPosisi, { passive: true });
    return () => shell.removeEventListener("scroll", jagaPosisi);
  }, []);
  const menunggu = useJumlahMenunggu();
  const pesanBaru = useJumlahPesanBaru();
  const versiBackend = useVersiBackend();

  useEffect(() => {
    const awal = document.title;
    document.title = menunggu ? `(${menunggu}) Pesanan baru · Panel Admin` : "Panel Admin";
    return () => {
      document.title = awal;
    };
  }, [menunggu]);
  const { logout, adalahPemilik } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  function handleLogout() {
    logout();
    navigate("/admin/login", { replace: true });
  }

  return (
    <div ref={shellRef} className="admin-shell flex min-h-0 bg-neutral-50">
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside
        className={cx(
          "fixed inset-y-0 left-0 z-50 flex h-full min-h-0 w-64 flex-col bg-primary transition-transform lg:static lg:translate-x-0",
          sidebarOpen ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="shrink-0 border-b border-white/10 px-5 py-5">
          <p className="text-lg font-extrabold text-white">Sumberejo Organik</p>
          <p className="text-sm text-white/60">Panel Admin</p>
        </div>

        <nav className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-3 py-4">
          {NAV_GROUPS.filter((grup) => !grup.ownerOnly || adalahPemilik).map((grup) => (
            <div key={grup.label} className="mb-5">
              <p className="mb-1.5 px-3 text-xs text-white/45">{grup.label}</p>
              <div className="flex flex-col gap-0.5">
                {grup.items.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    onClick={() => setSidebarOpen(false)}
                    className={({ isActive }) =>
                      cx(
                        "flex items-center justify-between rounded-lg px-3 py-2 text-sm text-white/80 hover:bg-white/10",
                        isActive && "bg-white/15 font-semibold text-white",
                      )
                    }
                  >
                    {item.label}
                    {item.to === "/admin/order" && menunggu > 0 && (
                      <span
                        aria-label={`${menunggu} pesanan menunggu alamat`}
                        className="rounded-full bg-accent px-2 py-0.5 text-xs font-bold text-accentThrd"
                      >
                        {menunggu}
                      </span>
                    )}
                    {item.to === "/admin/pesan-masuk" && pesanBaru > 0 && (
                      <span
                        aria-label={`${pesanBaru} pesan belum dibaca`}
                        className="rounded-full bg-accent px-2 py-0.5 text-xs font-bold text-accentThrd"
                      >
                        {pesanBaru}
                      </span>
                    )}
                  </NavLink>
                ))}
              </div>
            </div>
          ))}
        </nav>
        <p className="shrink-0 border-t border-white/10 px-5 py-3 text-xs text-white/45">
          Frontend v{import.meta.env.VITE_APP_VERSION ?? "?"} · Backend v{versiBackend ?? "…"}
        </p>
      </aside>

      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        <header className="flex shrink-0 items-center justify-between border-b border-quaternary/15 bg-white px-4 py-4 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Buka menu"
              className="flex h-9 w-9 flex-col items-center justify-center gap-1 rounded-lg border border-quaternary/20 lg:hidden"
            >
              <span className="block h-0.5 w-4.5 rounded-full bg-accentThrd" />
              <span className="block h-0.5 w-4.5 rounded-full bg-accentThrd" />
              <span className="block h-0.5 w-4.5 rounded-full bg-accentThrd" />
            </button>
            <h1 className="text-lg font-semibold text-accentThrd">
              {judulHalamanAktif(location.pathname)}
            </h1>
          </div>

          <div className="flex items-center gap-4">
            <a href="/" className="hidden text-sm text-quaternary hover:text-primary sm:inline">
              Lihat situs
            </a>
            <button
              type="button"
              onClick={handleLogout}
              className="cursor-pointer rounded-lg border border-primary/30 px-3 py-1.5 text-sm font-medium text-primary hover:bg-primary/5"
            >
              Keluar
            </button>
          </div>
        </header>

        <main data-admin-scroll-root className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-4 lg:p-8">
          {/* Bila satu halaman admin error, sidebar dan header tetap tampil; pesan galat hanya mengganti isi halaman. */}
          <BatasGalat resetKey={location.pathname} detail kembaliHref="/admin" kembaliLabel="Kembali ke Dashboard">
            <Outlet />
          </BatasGalat>
        </main>
      </div>
    </div>
  );
}
