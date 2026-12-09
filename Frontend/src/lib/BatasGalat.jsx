import { Component } from "react";

// Pengaman layar putih. Tanpa ini, satu galat saat render (mis. ReferenceError di satu halaman, atau berkas
// halaman gagal dimuat setelah deploy baru) membuat React mencabut SELURUH aplikasi: sidebar, judul, semuanya
// hilang dan tidak ada pesan apa pun. Dengan pembatas ini, yang diganti pesan hanya bagian di dalamnya.
//
// Dua cara pakai:
//  - varian="halaman" : dipasang di dalam layout admin, membungkus isi halaman. Sidebar dan header tetap
//                       tampil, menu lain tetap bisa diklik. Pembatas ikut pulih sendiri saat `resetKey`
//                       berubah (diisi alamat halaman), jadi pindah menu otomatis menghapus pesan galat.
//  - varian="penuh"   : dipasang di puncak aplikasi sebagai jaring terakhir (mis. bila layout-nya sendiri rusak).
//
// Pembatas ini sengaja tidak memakai komponen UI lain (ui.jsx, router, dsb.) supaya tetap tampil walaupun
// penyebab galatnya ada di sana. Tautan memakai <a href> biasa (muat ulang penuh) karena itu pilihan paling aman
// setelah terjadi galat.
export default class BatasGalat extends Component {
  state = { galat: null };

  static getDerivedStateFromError(galat) {
    return { galat };
  }

  componentDidCatch(galat, info) {
    // Konsol tetap menampilkan galat lengkap + tumpukan komponen, untuk developer.
    console.error("[BatasGalat] Halaman gagal ditampilkan:", galat, info?.componentStack);
  }

  componentDidUpdate(sebelumnya) {
    if (this.state.galat && sebelumnya.resetKey !== this.props.resetKey) {
      this.setState({ galat: null });
    }
  }

  coba = () => this.setState({ galat: null });

  render() {
    const { galat } = this.state;
    if (!galat) return this.props.children;

    const { varian = "halaman", kembaliHref = "/", kembaliLabel = "Kembali ke beranda", detail = import.meta.env.DEV } = this.props;
    const penuh = varian === "penuh";
    const pesan = galat?.message || String(galat);

    const tombol = "cursor-pointer rounded-lg px-4 py-2 text-sm font-semibold";

    return (
      <div className={penuh ? "flex min-h-screen min-h-dvh items-center justify-center bg-neutral-50 p-4" : "mx-auto max-w-2xl py-6"}>
        <div role="alert" className="w-full rounded-xl border border-red-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold text-accentThrd">
            {penuh ? "Aplikasi mengalami masalah" : "Halaman ini mengalami masalah"}
          </h2>
          <p className="mt-2 text-sm text-quaternary">
            {penuh
              ? "Terjadi galat saat menampilkan halaman. Silakan muat ulang atau kembali ke halaman utama."
              : "Terjadi galat saat menampilkan halaman ini. Menu di samping tetap bisa dipakai. Anda juga bisa mencoba lagi, atau muat ulang halaman."}{" "}
            Bila masalah berulang, hubungi pengembang dan sertakan pesan di bawah.
          </p>

          {detail && (
            <details className="mt-3 rounded-lg bg-neutral-50 p-3 text-xs text-quaternary" open>
              <summary className="cursor-pointer font-medium">Detail teknis</summary>
              <pre className="mt-2 break-words whitespace-pre-wrap">{pesan}</pre>
            </details>
          )}

          <div className="mt-5 flex flex-wrap gap-2">
            {!penuh && (
              <button type="button" onClick={this.coba} className={`${tombol} bg-primary text-white hover:bg-secondary`}>
                Coba lagi
              </button>
            )}
            <button
              type="button"
              onClick={() => window.location.reload()}
              className={`${tombol} border border-primary/30 text-primary hover:bg-primary/5`}
            >
              Muat ulang halaman
            </button>
            <a href={kembaliHref} className={`${tombol} border border-primary/30 text-primary hover:bg-primary/5`}>
              {kembaliLabel}
            </a>
          </div>
        </div>
      </div>
    );
  }
}
