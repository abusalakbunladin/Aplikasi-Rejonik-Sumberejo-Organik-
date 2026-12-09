import { useEffect, useRef, useState } from "react";
import { motion, useInView } from "motion/react";
import { Link } from "react-router-dom";
import { animate, stagger } from "animejs";
import { useKonten, rupiah, ringkasProduk } from "../../lib/konten.js";
import { unikkanProdukUnggulan } from "../../lib/varianKatalog.js";
import { api } from "../../lib/api.js";
import { useMedia } from "../../lib/useMedia.js";
import { bukaPesan } from "./bukaPesan.js";
import { mulaiPollingTerlihat } from "../../lib/polling.js";
import KatalogGeser from "../components/katalog-geser.jsx";

function GambarProduk({ src, cadangan, alt, className = "" }) {
  const [tahap, setTahap] = useState(0);
  const sumberUtama = src || cadangan || null;
  const adaCadanganBerbeda = Boolean(src && cadangan && src !== cadangan);
  const sumber =
    tahap === 0
      ? sumberUtama
      : tahap === 1 && adaCadanganBerbeda
        ? cadangan
        : null;
  const saatGagal = () => setTahap((sebelumnya) => Math.min(sebelumnya + 1, 2));

  if (!sumber) {
    return (
      <div
        className={`flex items-center justify-center rounded-sm bg-slate-100 px-4 text-center text-xs font-medium text-slate-500 ${className}`}
        role="img"
        aria-label={
          alt ? `Gambar ${alt} tidak tersedia` : "Gambar produk tidak tersedia"
        }
      >
        Gambar produk tidak tersedia
      </div>
    );
  }

  return (
    <img
      src={sumber}
      alt={alt || "Foto produk"}
      loading="lazy"
      decoding="async"
      width="640"
      height="400"
      onError={saatGagal}
      className={className}
    />
  );
}

// Product //
export default function Product() {
  const { satu } = useKonten("home");
  const [produkBeranda, setProdukBeranda] = useState([]);
  useEffect(() => {
    let batal = false;
    const muatUnggulan = async () => {
      try {
        const data = await api("/produk/unggulan");
        if (batal || !Array.isArray(data)) return;
        const unik = unikkanProdukUnggulan(data);
        setProdukBeranda(
          unik
            .slice(0, 3)
            .map((p) => ({ ...p, ...ringkasProduk(p, "beranda") })),
        );
      } catch {
        // Pertahankan hasil terakhir yang valid; gangguan polling tidak boleh mengosongkan kartu unggulan.
      }
    };
    const hentikanPolling = mulaiPollingTerlihat(muatUnggulan, 60000);
    return () => {
      batal = true;
      hentikanPolling();
    };
  }, []);
  const fotoCadangan = satu("produk_bawaan", 0, "umum").gambar_url;
  // Nama produk memakai satu warna tema (hijau tua = primary) di semua kartu, sama dengan halaman Produk.
  // HP/tablet (< lg): kartu jadi bagian carousel (KatalogGeser varian "beranda"); lebarnya diatur `.katalog-kartu-beranda`
  // (lebih sempit dari layar agar kartu berikutnya mengintip), `max-lg:w-full` membuat kartu mengisi pembungkusnya,
  // dan padding/jarak dirapatkan. Dari `lg` ke atas semua kelas `lg:` mengembalikan ukuran desktop semula.
  const proCard =
    "flex flex-col max-w-sm bg-tertiary border-accentThrd border-2 rounded-sm p-3 max-lg:w-full lg:p-4 lg:max-w-none";
  const proWrapper =
    "katalog-kartu-beranda relative flex w-fit lg:opacity-0 z-7"; // flex: kartu di dalamnya ikut setinggi baris

  const sectionRef = useRef(null);

  const isInView = useInView(sectionRef, {
    once: true,
    amount: "some",
    margin: "0px 0px -15% 0px",
  });

  // Sama dengan breakpoint `lg` Tailwind. Di bawahnya elemen tidak disembunyikan (`lg:opacity-0`), jadi tidak perlu animasi masuk.
  // Dipantau sebagai state (bukan dibaca sekali) karena lebar viewport berubah saat zoom peramban atau jendela diubah ukurannya.
  const layarLebar = useMedia("(min-width: 1024px)");

  // Waktu (performance.now) saat animasi judul/dekorasi dimulai; jadi patokan jadwal kemunculan kartu.
  // Sekaligus penanda bahwa animasi judul/dekorasi sudah pernah dijalankan (cukup sekali).
  const mulaiRef = useRef(null);

  // Kunci daftar kartu yang sedang tampil. Berubah hanya bila produknya berganti, bukan tiap polling 60 detik.
  const kunciKartu = produkBeranda.map((p) => p.id).join(",");

  // Judul dan dekorasi: elemennya sudah ada sejak render pertama, jadi aman dijalankan begitu section terlihat.
  useEffect(() => {
    if (!sectionRef.current) return;
    if (!isInView || !layarLebar || mulaiRef.current !== null) return;
    mulaiRef.current = performance.now();

    // Title //
    animate(sectionRef.current.querySelector(".s-title"), {
      opacity: [0, 1],
      scaleX: [0, 1],
      delay: 300,
      duration: 600,
      ease: "outElastic(1,1)",
    });

    animate(sectionRef.current.querySelectorAll(".s-t-deco"), {
      opacity: [0, 1],
      scaleY: [0, 1],
      scaleX: [2, 1],
      delay: 600,
      duration: 700,
      ease: "outElastic(1.19,0.66)",
    });

    animate(sectionRef.current.querySelector(".s-t-main"), {
      opacity: [0, 1],
      scaleX: [0, 1],
      scaleY: [1.2, 1],
      delay: 800,
      duration: 600,
      ease: "outElastic(1,1)",
    });

    animate(sectionRef.current.querySelectorAll(".s-t-m-deco"), {
      opacity: [0, 1],
      scaleX: [0, 1],
      delay: 1200,
      duration: 600,
      ease: "outElastic(1,1)",
    });

    animate(sectionRef.current.querySelector(".deco-p1"), {
      x: [-100, 0],
      delay: 1500,
      duration: 600,
      ease: "outBounce",
    });
    animate(sectionRef.current.querySelector(".deco-p2"), {
      x: [100, 0],
      delay: 1500,
      duration: 600,
      ease: "outBounce",
    });
    // Title //

    // Product //
    // (Kartu produk dianimasikan di efek terpisah di bawah, karena datanya dimuat dari server dan bisa tiba kapan saja.)
    animate(sectionRef.current.querySelectorAll(".pro-bg"), {
      opacity: [0, 1],
      scaleY: [0, 1],
      scaleX: [1.5, 1],
      delay: stagger(100, { start: 1600 }),
      duration: 600,
      ease: "outElastic(1,1)",
    });

    // Deco 1 //
    animate(sectionRef.current.querySelectorAll(".deco1"), {
      opacity: [0, 1],
      scaleY: [0, 1],
      scaleX: [2, 1],
      delay: 2600,
      duration: 700,
      ease: "outElastic(1,1)",
    });

    animate(sectionRef.current.querySelectorAll(".deco1"), {
      rotate: "1turn",
      duration: 5000,
      loop: true,
      ease: "linear",
    });
    // Deco 1 //
    // Deco 2 //
    animate(sectionRef.current.querySelectorAll(".deco2"), {
      opacity: [0, 1],
      scaleX: [0, 1],
      scaleY: [2, 1],
      delay: 2700,
      duration: 900,
      ease: "outElastic(1,1)",

      onComplete: () => {
        animate(sectionRef.current.querySelectorAll(".deco2"), {
          keyframes: [
            { scaleX: 2.3, duration: 800 },
            { scaleX: 1, duration: 800 },
            { scaleY: 1.5, duration: 800 },
            { scaleY: 1, duration: 800 },
          ],
          delay: stagger(500),
          loop: true,
          ease: "outElastic(1,1)",
        });
      },
    });
    // Deco 2 //
    // Product //
  }, [isInView, layarLebar]);

  // Kartu produk. Di layar lebar kartu disembunyikan CSS (`lg:opacity-0`) dan baru dimunculkan oleh animasi ini,
  // padahal kartunya baru ada di DOM setelah /produk/unggulan dijawab. Bila section sudah terlihat saat halaman dimuat
  // (viewport tinggi, mis. zoom 80%), pengamat "terlihat" selesai lebih dulu daripada data; kalau animasi hanya
  // dijalankan sekali pada saat itu, kartu yang datang kemudian tidak pernah dimunculkan dan tetap transparan.
  // Karena itu efek ini juga bergantung pada daftar kartu, dan hanya menganimasikan kartu yang belum pernah dimunculkan.
  useEffect(() => {
    if (!sectionRef.current) return;
    if (!isInView || !layarLebar || mulaiRef.current === null) return;

    const baru = [
      ...sectionRef.current.querySelectorAll(".procard:not([data-muncul])"),
    ];
    if (baru.length === 0) return;
    baru.forEach((el) => {
      el.dataset.muncul = "true";
    });

    // Jadwal asli (kartu muncul 1,3 detik setelah judul) dipertahankan bila data datang cepat;
    // bila data datang terlambat, kartu langsung dimunculkan tanpa menunggu lagi.
    const sisa = Math.max(0, 1300 - (performance.now() - mulaiRef.current));
    animate(baru, {
      opacity: [0, 1],
      scaleX: [0, 1],
      scaleY: [1.5, 1],
      delay: stagger(300, { start: sisa, from: "center" }),
      duration: 700,
      ease: "outElastic(1,1)",
    });
  }, [isInView, layarLebar, kunciKartu]);

  return (
    <div className="product" ref={sectionRef}>
      <section id="produk" className="pt-36 pb-60">
        <div className="container mx-auto">
          <div className="relative w-full px-4">
            <div className="mx-auto mb-15 select-none lg:mb-30">
              <div className="mb-3 flex items-center justify-center gap-3">
                <div className="s-t-deco h-0.5 w-5 rounded-lg bg-side lg:opacity-0"></div>
                <h3 className="s-title text-sm font-light text-side uppercase lg:text-lg lg:opacity-0">
                  {satu("produk_kepala").subjudul}
                </h3>
                <div className="s-t-deco h-0.5 w-5 rounded-lg bg-side lg:opacity-0"></div>
              </div>

              <div className="flex items-center justify-center gap-7">
                <div className="hidden md:block">
                  <div className="s-t-m-deco deco-p1 flex gap-2 lg:opacity-0">
                    <div className="h-1 w-2.5 rounded-lg bg-side"></div>
                    <div className="h-1 w-5 rounded-lg bg-side"></div>
                    <div className="h-1 w-10 rounded-lg bg-side"></div>
                  </div>
                </div>

                <h2 className="s-t-main max-w-lg text-3xl font-extrabold text-quaternary lg:text-5xl lg:opacity-0">
                  Produk Unggulan
                </h2>

                <div className="hidden md:block">
                  <div className="s-t-m-deco deco-p2 flex gap-2 lg:opacity-0">
                    <div className="h-1 w-10 rounded-lg bg-side"></div>
                    <div className="h-1 w-5 rounded-lg bg-side"></div>
                    <div className="h-1 w-2.5 rounded-lg bg-side"></div>
                  </div>
                </div>
              </div>
            </div>

            <div className="mx-auto flex flex-col items-center justify-center gap-2 lg:flex-row lg:items-stretch lg:gap-5">
              <div className="deco2 absolute top-1/7 left-1/9 z-5 hidden h-60 w-50 rounded-sm bg-tertiary/70 lg:opacity-0 xl:block"></div>

              <div className="deco1 absolute top-1/6 right-1/8 z-5 hidden h-60 w-60 rounded-sm bg-primary/70 lg:opacity-0 xl:block"></div>

              {/* HP/tablet: carousel geser otomatis pelan + swipe + titik penanda. Desktop: pembungkusnya tidak membuat kotak (display: contents). */}
              {produkBeranda.length > 0 && (
                <KatalogGeser
                  varian="beranda"
                  jumlah={produkBeranda.length}
                  label="Produk unggulan"
                >
                  {produkBeranda.map((p, i) => {
                    return (
                      <div key={p.id} className={`procard ${proWrapper}`}>
                        <div id={`pro${i + 1}`} className={`${proCard}`}>
                          <GambarProduk
                            key={`${p.id}-${p.gambar_url || ""}-${fotoCadangan || ""}`}
                            src={p.gambar_url}
                            cadangan={fotoCadangan}
                            alt={p.gambar_alt || p.nama}
                            className="mb-3 aspect-16/10 w-full rounded-sm object-cover outline-2 outline-accentThrd select-none lg:mb-5 lg:aspect-auto lg:h-56 lg:w-56 xl:h-70 xl:w-70"
                          />

                          {/* Kartu menampilkan varian terlaris; pembeli tetap dapat memilih ukuran lain saat memesan. */}
                          <div className="mb-2 flex w-full flex-wrap gap-2 select-none lg:mb-3">
                            <span className="rounded-full bg-primary px-3 py-1 text-xs font-bold text-white">
                              Organik
                            </span>
                            <span
                              className={`rounded-full bg-side px-3 py-1 text-xs font-bold text-white ${{}}`}
                            >
                              {p.status === "habis"
                                ? "Stok habis"
                                : p.status === "terbatas"
                                  ? "Stok terbatas"
                                  : "Stok tersedia"}
                            </span>
                          </div>

                          <div className="flex flex-col gap-1">
                            <h3
                              title={p.nama}
                              className="w-full text-lg font-extrabold text-primary text-shadow-lg lg:text-xl"
                            >
                              {p.nama}
                            </h3>

                            <p className="text-xs font-medium text-accentThrd select-none">
                              {p.labelBerat
                                ? `Kemasan ${p.labelBerat}`
                                : "Ukuran kemasan belum tersedia"}
                              {p.labelBerat
                                ? p.berdasarkanPesanan
                                  ? " · Paling sering dipesan"
                                  : p.pilihanAwal
                                    ? " · Pilihan awal"
                                    : ""
                                : ""}
                            </p>
                          </div>

                          <div className="mt-auto flex flex-col gap-2 pt-2 lg:pt-3">
                            <div className="flex items-center justify-between gap-3">
                              <div className="select-none">
                                <p className="text-lg font-bold text-accentThrd lg:text-xl">
                                  {p.harga != null
                                    ? rupiah(p.harga)
                                    : p.pesanHarga ||
                                      "Harga kemasan belum tersedia; silakan hubungi pengelola toko."}
                                </p>
                              </div>
                              <Link to="/pesan">
                                <motion.button
                                  initial="rest"
                                  whileHover="hover"
                                  whileTap="tap"
                                  animate="rest"
                                  onClick={bukaPesan}
                                  variants={{
                                    rest: {
                                      backgroundColor: "#ffffff",
                                      borderColor: "var(--color-accentThrd)",
                                    },
                                    tap: {
                                      backgroundColor: "var(--color-side)",
                                      borderColor: "var(--color-side)",
                                    },
                                  }}
                                  className="relative flex items-center justify-center overflow-hidden rounded-full border p-2 px-5 font-medium select-none"
                                >
                                  <motion.span
                                    variants={{
                                      rest: {
                                        color: "var(--color-accentThrd)",
                                      },
                                      hover: { color: "#ffffff" },
                                      tap: { color: "#ffffff" },
                                    }}
                                    className="relative z-1"
                                  >
                                    {satu("produk_kepala").data.tombol_pesan}
                                  </motion.span>
                                  <motion.div
                                    variants={{
                                      rest: {
                                        scale: 0,
                                      },
                                      hover: {
                                        scale: 2.4,
                                      },
                                      tap: {
                                        scale: 0,
                                      },
                                    }}
                                    transition={{
                                      duration: 0.1,
                                    }}
                                    className="absolute h-10 w-10 rounded-full bg-accentThrd"
                                  />
                                </motion.button>
                              </Link>
                            </div>
                          </div>
                        </div>

                        <div className="absolute top-0 -z-1 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary lg:hidden lg:translate-x-0 lg:translate-y-0" />
                      </div>
                    );
                  })}
                </KatalogGeser>
              )}

              {produkBeranda.length === 0 && (
                <p className="w-full text-center text-sm text-quaternary">
                  Produk unggulan akan tampil setelah terdapat pesanan yang
                  pembayarannya dikonfirmasi.
                </p>
              )}

              <div className="deco2 absolute right-1/7 -bottom-1/4 z-5 hidden h-50 w-50 rounded-sm bg-tertiary/70 lg:opacity-0 xl:block"></div>

              <div className="deco1 absolute -bottom-1/3 left-1/7 z-5 hidden h-55 w-55 -translate-y-15 rounded-sm bg-primary/70 lg:opacity-0 xl:block"></div>

              <div className="pro-bg absolute top-1/5 right-1/2 hidden h-80 w-150 translate-x-20 scale-80 rounded-sm bg-linear-to-tr from-primary/70 to-side/70 lg:block lg:opacity-0 xl:scale-100"></div>
              <div className="pro-bg absolute top-2/3 left-1/2 hidden h-80 w-150 -translate-x-20 scale-80 rounded-sm bg-linear-to-tr from-side/70 to-primary/70 lg:block lg:opacity-0 xl:scale-100"></div>
              <div className="pro-bg absolute right-1/7 hidden h-80 w-80 -translate-y-10 scale-80 rounded-sm bg-accentThrd/70 lg:block lg:opacity-0 xl:scale-100"></div>
              <div className="pro-bg absolute bottom-0 left-1/5 hidden h-80 w-80 translate-y-20 scale-80 rounded-sm bg-accentThrd/70 lg:block lg:opacity-0 xl:scale-100"></div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
// Product //
