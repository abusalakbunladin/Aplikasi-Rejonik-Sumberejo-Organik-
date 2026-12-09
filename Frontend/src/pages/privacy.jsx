import Navbar from "./components/navbar.jsx";
import Footer from "./components/footer.jsx";
import { useKonten } from "../lib/konten.js";

const Bagian = ({ judul, children }) => (
  <section className="space-y-3">
    <h2 className="text-xl font-bold text-[#1e4800] sm:text-2xl">{judul}</h2>
    <div className="space-y-3 text-sm leading-7 text-[#3b2f2a] sm:text-base">
      {children}
    </div>
  </section>
);

export default function KebijakanPrivasi() {
  const { satu } = useKonten("umum");
  const kontak = satu("kontak").data ?? {};
  const email = kontak.email || "[ISI: alamat email untuk permintaan privasi]";
  const whatsapp = kontak.whatsapp || "[ISI: nomor WhatsApp resmi]";

  return (
    <div className="app min-h-dvh min-h-screen bg-[#f7f9f4]">
      <Navbar />
      <main className="mx-auto max-w-5xl px-4 pt-32 pb-20 sm:px-8">
        <header className="mb-10 rounded-2xl bg-[#1A3800] p-7 text-white sm:p-10">
          <p className="mb-2 text-xs font-bold tracking-[0.2em] text-[#cfe6b9] uppercase">
            Informasi pelanggan
          </p>
          <h1 className="text-3xl font-extrabold sm:text-4xl">
            Kebijakan Privasi
          </h1>
          <p className="mt-3 max-w-3xl text-sm leading-6 text-white/85">
            Penjelasan mengenai data yang digunakan saat Anda memesan produk
            atau mengirim pesan kepada Sumberejo Organik.
          </p>
          <p className="mt-4 text-xs text-white/70">
            Diperbarui: [ISI: tanggal persetujuan dan penerbitan kebijakan]
          </p>
        </header>

        <div className="mb-8 rounded-xl border-2 border-amber-300 bg-amber-50 p-4 text-sm leading-6 text-amber-950">
          <strong>Catatan penyelesaian:</strong> halaman ini adalah draf
          operasional. Pemilik perlu mengisi identitas pengelola, kontak
          permintaan privasi, dan masa simpan final, lalu meminta peninjauan
          konsultan hukum/pajak sebelum menyatakan kebijakan ini sebagai dokumen
          final.
        </div>

        <article className="space-y-9 rounded-2xl border border-[#d8e0d0] bg-white p-6 shadow-sm sm:p-10">
          <Bagian judul="1. Siapa yang mengelola data">
            <p>
              Data pada situs ini dikelola oleh Sumberejo Organik. Identitas
              pemilik/pengelola secara hukum:
              <strong>
                {" "}
                [ISI: nama lengkap atau nama badan usaha, bentuk usaha, dan
                alamat korespondensi]
              </strong>
              . Penentuan peran dan kewajiban hukum perlu ditinjau berdasarkan
              kegiatan usaha yang sebenarnya.
            </p>
          </Bagian>

          <Bagian judul="2. Data yang kami kumpulkan">
            <p>
              <strong>Formulir pemesanan:</strong> nama pembeli, nomor
              telepon/WhatsApp, pilihan produk dan jumlah, metode pengiriman
              atau pengambilan, serta alamat yang relevan untuk pengiriman
              (provinsi, kota/kabupaten, kecamatan, kode pos, nama jalan, dan
              petunjuk lokasi).
            </p>
            <p>
              <strong>Formulir kontak:</strong> nama, alamat email atau nomor
              telepon/WhatsApp, subjek, dan isi pesan yang Anda kirim.
            </p>
            <p>
              <strong>Catatan transaksi:</strong> nomor pesanan, tanggal,
              rincian barang, nilai pesanan, ongkir, dan status
              pemrosesan/pembayaran. Catatan transaksi dapat tetap dipertahankan
              setelah data identitas dianonimkan apabila diperlukan untuk
              pembukuan atau kewajiban lain yang berlaku.
            </p>
            <p>
              <strong>Akun pelanggan:</strong> nama, nomor WhatsApp, dan kata
              sandi yang disimpan dalam bentuk hash untuk masuk ke situs. Akun
              digunakan untuk menghubungkan pesanan baru dengan pemilik akun dan
              menampilkan status pesanannya.
            </p>
            <p>
              <strong>Keamanan situs:</strong> alamat IP digunakan sementara
              oleh pembatas laju untuk mencegah spam dan penyalahgunaan layanan.
            </p>
          </Bagian>

          <Bagian judul="3. Tujuan penggunaan">
            <ul className="list-disc space-y-1 pl-6">
              <li>
                Menerima dan memproses pesanan, mengonfirmasi ketersediaan,
                pembayaran, pengiriman, atau pengambilan.
              </li>
              <li>
                Menghubungi pembeli mengenai status pesanan dan menjawab
                pertanyaan atau keluhan.
              </li>
              <li>
                Mengirimkan informasi yang diperlukan kepada kurir untuk
                mengantarkan pesanan.
              </li>
              <li>
                Mencegah spam, bot, penyalahgunaan, dan menjaga keamanan
                layanan.
              </li>
              <li>
                Menyimpan catatan transaksi dan aktivitas administrasi untuk
                rekonsiliasi serta kewajiban usaha yang berlaku.
              </li>
            </ul>
          </Bagian>

          <Bagian judul="4. Pihak yang dapat menerima data">
            <p>
              Data hanya dibagikan sejauh diperlukan kepada petugas/pemilik yang
              menangani pesanan, kurir atau penyedia pengiriman (untuk nama
              penerima, nomor kontak, dan alamat yang diperlukan), penyedia
              infrastruktur/hosting yang menjalankan sistem, serta penyedia
              infrastruktur/hosting yang menjalankan sistem.
            </p>
            <p>
              Jika Anda memilih menghubungi kami melalui WhatsApp, komunikasi
              tersebut diproses pula oleh WhatsApp/Meta sesuai kebijakan layanan
              mereka. Tautan WhatsApp merupakan layanan pihak ketiga.
            </p>
            <p>
              Penempatan server, subprosesor, dan kemungkinan transfer data
              lintas negara:
              <strong>
                {" "}
                [ISI: nama penyedia hosting, lokasi server, subprosesor, dan
                hasil pemeriksaan transfer lintas negara]
              </strong>
              .
            </p>
          </Bagian>

          <Bagian judul="5. Masa simpan">
            <p>
              Rencana operasional sementara adalah menyimpan data identitas
              pesanan selama <strong>12 bulan setelah pesanan selesai</strong>,
              lalu menganonimkan data identitas pada catatan pesanan. Jangka ini
              belum menjadi keputusan hukum final dan menunggu tinjauan
              konsultan pajak/hukum. Dokumen pembukuan atau transaksi yang wajib
              disimpan lebih lama akan dipisahkan dari identitas pembeli sejauh
              memungkinkan.
            </p>
            <p>
              Pesan kontak disimpan selama diperlukan untuk menindaklanjuti
              pertanyaan dan administrasi. Masa simpan final:
              <strong> [ISI: masa simpan pesan kontak dan log keamanan]</strong>
              . Cadangan dapat memuat data sebelum anonimisasi; prosedur
              pemulihan harus menerapkan kembali catatan anonimisasi terbaru.
            </p>
          </Bagian>

          <Bagian judul="6. Hak dan permintaan Anda">
            <p>
              Anda dapat mengajukan permintaan untuk mengetahui data yang
              diproses, meminta salinan atau koreksi, serta meminta penghapusan,
              pembatasan, atau penanganan lain sesuai ketentuan yang berlaku.
              Kami dapat meminta informasi yang wajar untuk memverifikasi bahwa
              permintaan berasal dari pihak yang berhak. Permintaan dapat
              dibatasi apabila data tertentu perlu dipertahankan untuk
              pembukuan, sengketa, keamanan, atau kewajiban hukum; keputusan
              setiap permintaan akan ditinjau berdasarkan keadaan dan aturan
              yang berlaku.
            </p>
            <p>
              Kontak permintaan akses/koreksi/anonimisasi:{" "}
              <strong>{email}</strong> atau WhatsApp <strong>{whatsapp}</strong>
              . Waktu tanggapan dan prosedur verifikasi identitas:{" "}
              <strong>[ISI: SLA dan tata cara permintaan]</strong>.
            </p>
          </Bagian>

          <Bagian judul="7. Verifikasi anti-robot">
            <p>
              Jika diaktifkan, verifikasi anti-robot menggunakan soal hitung
              sederhana yang gambarnya dibuat oleh server kami sendiri dan
              jawabannya diperiksa langsung di server yang sama. Fitur ini tidak
              memuat skrip, font, atau layanan CAPTCHA pihak ketiga.
            </p>
            <p>
              Server menyimpan sementara kode unik tantangan dan waktu
              kedaluwarsanya untuk mencegah satu soal digunakan berulang kali.
              Data tantangan tersebut tidak berisi data pribadi. Alamat IP hanya
              digunakan untuk pembatasan laju permintaan.
            </p>
          </Bagian>

          <Bagian judul="8. Keamanan dan perubahan kebijakan">
            <p>
              Kami membatasi akses administratif berdasarkan peran, menggunakan
              pengamanan sesi, dan mencadangkan data sesuai prosedur internal.
              Tidak ada sistem yang dapat menjamin keamanan mutlak. Jika
              kebijakan berubah, versi terbaru akan diterbitkan pada halaman
              ini.
            </p>
            <p>
              Kontak umum: {email}. Permintaan privasi dapat disampaikan melalui
              kontak tersebut dengan subjek “Permintaan Privasi”.
            </p>
          </Bagian>

          <Bagian judul="9. Rujukan dan peninjauan hukum">
            <p>
              Kebijakan ini disusun sebagai draf operasional dengan
              memperhatikan UU Nomor 27 Tahun 2022 tentang Pelindungan Data
              Pribadi. Penerapan pada kegiatan usaha, dasar pemrosesan, masa
              simpan dokumen transaksi, dan kewajiban lain harus ditinjau
              konsultan hukum/pajak.
            </p>
            <p>
              Peraturan Pemerintah Nomor 33 Tahun 2026 yang disebut sebagai
              aturan pelaksana masih perlu dicocokkan dengan naskah dan metadata
              pada JDIH resmi sebelum dicantumkan sebagai dasar final. Jangan
              mengandalkan tanggal berlaku atau ringkasan pemberitaan tanpa
              verifikasi tersebut.
            </p>
            <p>
              <a
                className="font-semibold text-[#28752a] underline"
                href="https://peraturan.bpk.go.id/Details/229798/uu-no-27-tahun-2022"
                target="_blank"
                rel="noopener noreferrer"
              >
                Lihat metadata UU 27/2022 pada JDIH BPK
              </a>
              .
            </p>
          </Bagian>
        </article>
      </main>
      <Footer />
    </div>
  );
}
