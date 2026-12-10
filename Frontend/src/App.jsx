import { lazy, Suspense } from "react";
import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
  Outlet,
} from "react-router-dom";

import BatasGalat from "./lib/BatasGalat.jsx";
import { KontenProvider, GerbangKonten } from "./lib/KontenProvider.jsx";
import { AuthProvider, ProtectedRoute } from "./admin/authContext.jsx";
import { PelangganProvider, GerbangPelanggan } from "./lib/pelanggan.jsx";

// Halaman publik dimuat sesuai rute yang dibuka. Data kecamatan ikut dimuat hanya pada alur pemesanan.
const Home = lazy(() => import("./pages/home/index.jsx"));
const Product = lazy(() => import("./pages/product.jsx"));
const Advantages = lazy(() => import("./pages/advantages.jsx"));
const About = lazy(() => import("./pages/about.jsx"));
const Certificate = lazy(() => import("./pages/certificate.jsx"));
const Contact = lazy(() => import("./pages/contact.jsx"));
const FAQ = lazy(() => import("./pages/faq.jsx"));
const Pesan = lazy(() => import("./pages/order.jsx"));
const KebijakanPrivasi = lazy(() => import("./pages/privacy.jsx"));
const MasukPelanggan = lazy(() => import("./pages/masuk.jsx"));
const AkunPelanggan = lazy(() => import("./pages/akun.jsx"));

// Panel admin dimuat hanya saat dibuka, supaya pengunjung situs tidak ikut mengunduhnya.
const AdminLayout = lazy(() => import("./admin/components/adminLayout.jsx"));
const Login = lazy(() => import("./admin/pages/login.jsx"));
const Dashboard = lazy(() => import("./admin/pages/dashboard.jsx"));
const Kategori = lazy(() => import("./admin/pages/kategori.jsx"));
const Produk = lazy(() => import("./admin/pages/produk.jsx"));
const Pemasok = lazy(() => import("./admin/pages/pemasok.jsx"));
const Penerimaan = lazy(() => import("./admin/pages/penerimaan.jsx"));
const Penggilingan = lazy(() => import("./admin/pages/penggilingan.jsx"));
const HasilGiling = lazy(() => import("./admin/pages/hasilGiling.jsx"));
const Pengemasan = lazy(() => import("./admin/pages/pengemasan.jsx"));
const Order = lazy(() => import("./admin/pages/order.jsx"));
const PenyesuaianStok = lazy(() => import("./admin/pages/penyesuaianStok.jsx"));
const Media = lazy(() => import("./admin/pages/media.jsx"));
const Konten = lazy(() => import("./admin/pages/konten.jsx"));
const PesanMasuk = lazy(() => import("./admin/pages/pesanMasuk.jsx"));
const Laporan = lazy(() => import("./admin/pages/laporan.jsx"));
const PenangananPembeliAdmin = lazy(() => import("./admin/pages/privasi.jsx"));

const Memuat = () => (
  <div
    className="flex min-h-dvh min-h-screen items-center justify-center"
    role="status"
    aria-label="Memuat"
  >
    <div className="h-10 w-10 animate-spin rounded-full border-4 border-[#4AAB00]/30 border-t-[#4AAB00]" />
  </div>
);

// Semua halaman publik berbagi satu kali pengambilan konten dari backend.
const LayoutPublik = () => (
  <KontenProvider>
    <PelangganProvider><Outlet /></PelangganProvider>
  </KontenProvider>
);

// Halaman pemasaran menunggu konten siap (agar animasi masuk berjalan pada elemen yang sudah ada).
const GerbangPemasaran = () => (
  <GerbangKonten>
    <Outlet />
  </GerbangKonten>
);

// Sesi login admin hanya diperiksa di area /admin. Halaman publik tidak boleh ikut memanggil /api/sesi
// (jawabannya 401 untuk pengunjung biasa: permintaan sia-sia dan galat di konsol).
const AreaAdmin = () => (
  <AuthProvider>
    <Outlet />
  </AuthProvider>
);

export default function App() {
  return (
    <BrowserRouter>
      {/* Jaring terakhir: galat di luar isi halaman admin (mis. layout rusak, berkas halaman gagal dimuat, halaman publik) tidak lagi berujung layar putih. */}
      <BatasGalat varian="penuh">
          <Suspense fallback={<Memuat />}>
            <Routes>
              <Route element={<LayoutPublik />}>
                <Route element={<GerbangPemasaran />}>
                  <Route path="/" element={<Home />} />
                  <Route path="/produk" element={<Product />} />
                  <Route path="/keunggulan" element={<Advantages />} />
                  <Route path="/tentang" element={<About />} />
                  <Route path="/sertifikat" element={<Certificate />} />
                  <Route path="/kontak" element={<Contact />} />
                  <Route path="/FAQ" element={<FAQ />} />
                </Route>
                <Route path="/masuk" element={<MasukPelanggan />} />
                <Route path="/akun" element={<AkunPelanggan />} />
                <Route path="/cek-pesanan" element={<Navigate to="/akun" replace />} />
                <Route path="/pesan" element={<GerbangPelanggan><Pesan /></GerbangPelanggan>} />
                <Route path="/pesan/:id" element={<GerbangPelanggan><Pesan /></GerbangPelanggan>} />
                <Route
                  path="/kebijakan-privasi"
                  element={<KebijakanPrivasi />}
                />
              </Route>

              <Route element={<AreaAdmin />}>
                <Route path="/admin/login" element={<Login />} />
                <Route path="/admin" element={<ProtectedRoute><AdminLayout /></ProtectedRoute>}>
                <Route index element={<Dashboard />} />
                <Route path="kategori" element={<Kategori />} />
                <Route path="produk" element={<Produk />} />
                <Route path="pemasok" element={<Pemasok />} />
                <Route path="penerimaan" element={<Penerimaan />} />
                <Route path="penggilingan" element={<Penggilingan />} />
                <Route path="hasil-giling" element={<HasilGiling />} />
                <Route path="pengemasan" element={<Pengemasan />} />
                <Route path="order" element={<Order />} />
                <Route path="penyesuaian-stok" element={<PenyesuaianStok />} />
                <Route path="media" element={<Media />} />
                <Route path="konten" element={<Konten />} />
                <Route path="pesan-masuk" element={<PesanMasuk />} />
                <Route path="laporan" element={<Laporan />} />
                <Route path="penanganan-pembeli" element={<PenangananPembeliAdmin />} />
                <Route path="penanganan-user" element={<Navigate to="/admin/penanganan-pembeli" replace />} />
                <Route path="privasi" element={<Navigate to="/admin/penanganan-pembeli" replace />} />
                </Route>
              </Route>

              {/* Alamat yang tidak dikenal kembali ke beranda, bukan layar kosong */}
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
      </BatasGalat>
    </BrowserRouter>
  );
}
