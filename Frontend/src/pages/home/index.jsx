// Halaman Beranda (/). Dipecah per bagian supaya tiap file mudah dibaca dan diubah:
//   Hero.jsx, Product.jsx, Advantages.jsx, About.jsx, Certificate.jsx, Review.jsx, dan ../components/order-section.jsx.
//
// PENTING: teks dan foto di bagian-bagian ini TIDAK ditulis di kode. Semuanya dibaca dari database lewat
// useKonten("home") dan diedit admin di panel (Konten Halaman). Mengubah kata di file .jsx tidak mengubah tampilan situs.
// Untuk mengubah isi BAWAAN: edit backend/app/konten_bawaan.json lalu jalankan
//   python manage.py konten-bawaan --timpa home/hero --ya
// (lihat docs/KONTEN-SITUS.md). Tanpa --timpa, isi yang sudah ada di database tidak pernah diubah.
import Navbar from "../components/navbar.jsx";
import Footer from "../components/footer.jsx";
import Order from "../components/order-section.jsx";
import Hero from "./Hero.jsx";
import Product from "./Product.jsx";
import Advantages from "./Advantages.jsx";
import About from "./About.jsx";
import Certificate from "./Certificate.jsx";
import Review from "./Review.jsx";

export default function Home() {
  return (
    <div className="app">
      <Navbar />
      <Hero />
      <Product />
      <Advantages />
      <About />
      <Certificate />
      <Review />
      <Order />
      <Footer />
    </div>
  );
}
