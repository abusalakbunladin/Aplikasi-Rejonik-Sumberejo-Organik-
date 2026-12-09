import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import DataTable, { StatusBadge } from "./dataTable.jsx";
import { Button, Input, Notice, Petunjuk } from "./ui.jsx";
import {
  FILTER_STOK,
  TEKS,
  adaSaran,
  bacaIsianBatas,
  hitungStok,
  ketPerkiraanHabis,
  saringStok,
  teksCurah,
  teksPerkiraanHabis,
} from "../stokUtil.js";
import { cx, formatAngka, formatBerat, jamWib } from "../utils.js";
import * as api from "../api.js";

const kelasPil = (aktif) =>
  cx(
    "cursor-pointer rounded-full px-3 py-1.5 text-sm font-medium",
    aktif ? "bg-primary text-white" : "border border-quaternary/20 bg-white text-accentThrd hover:bg-tertiary/20",
  );

const kelasTautan = "text-sm font-medium text-primary hover:underline focus-visible:outline-2 focus-visible:outline-secondary";

// Baris status di atas tab (sama tempatnya dengan tab Penjualan): kapan data dimuat dan tombol muat ulang.
// Jam yang tampil adalah saat data diterima (dalam WIB); hari ini dan jendela 30 hari dihitung server dalam WIB.
export function BarisStatusStok({ data }) {
  const { memuat, galat, dimuatPada, muatUlang } = data;
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2 text-sm text-quaternary">
      <span aria-live="polite">
        {memuat ? "Memuat…" : dimuatPada ? `Dimuat ${jamWib(dimuatPada)}` : galat ? "Gagal memuat" : "Belum dimuat"}
      </span>
      <Button type="button" variant="ghost" onClick={muatUlang} disabled={memuat} className="px-3 py-1">
        Muat ulang
      </Button>
    </div>
  );
}

// Batas stok satu varian, diubah langsung di tabel. Tersimpan saat Enter atau saat fokus pergi; Escape membatalkan isian;
// kosong = kembali ke batas bawaan. Isian yang belum disimpan ada di `draft` (null = tidak sedang diedit); selain itu nilai
// yang tampil selalu nilai tersimpan dari server, jadi tidak ada salinan yang bisa basi.
function SelBatas({ baris, onSimpan }) {
  const [draft, setDraft] = useState(null);
  const [kabar, setKabar] = useState({ jenis: "", pesan: "" }); // jenis: menyimpan | tersimpan | galat
  const sedangSimpan = useRef(false);
  const tersimpan = baris.batas_stok === null ? "" : String(baris.batas_stok);
  const nilaiTampil = draft ?? tersimpan;
  const namaVarian = `${baris.nama} ${formatBerat(baris.berat)}`;

  useEffect(() => {
    if (kabar.jenis !== "tersimpan") return undefined;
    const waktu = setTimeout(() => setKabar({ jenis: "", pesan: "" }), 2500);
    return () => clearTimeout(waktu);
  }, [kabar]);

  async function simpan(teks) {
    if (sedangSimpan.current) return;
    const { nilai, galat } = bacaIsianBatas(teks);
    if (galat) {
      setKabar({ jenis: "galat", pesan: galat });
      return;
    }
    if (nilai === baris.batas_stok) {
      setDraft(null); // tidak ada yang berubah: tidak perlu menghubungi server
      setKabar({ jenis: "", pesan: "" });
      return;
    }
    sedangSimpan.current = true;
    setKabar({ jenis: "menyimpan", pesan: "Menyimpan…" });
    try {
      await onSimpan(baris.id, nilai);
      setDraft(null);
      setKabar({ jenis: "tersimpan", pesan: "Tersimpan" });
    } catch (err) {
      setKabar({ jenis: "galat", pesan: err.message || "Gagal menyimpan batas." });
    } finally {
      sedangSimpan.current = false;
    }
  }

  return (
    <div className="flex min-w-32 flex-col items-end gap-1">
      <Input
        type="text"
        inputMode="numeric"
        autoComplete="off"
        aria-label={`Batas stok ${namaVarian}`}
        aria-invalid={kabar.jenis === "galat" ? true : undefined}
        placeholder={String(baris.batas)}
        value={nilaiTampil}
        onChange={(e) => {
          setDraft(e.target.value);
          if (kabar.jenis === "galat") setKabar({ jenis: "", pesan: "" });
        }}
        onBlur={() => {
          if (draft !== null) simpan(draft);
        }}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            simpan(draft ?? tersimpan);
          } else if (e.key === "Escape") {
            setDraft(null);
            setKabar({ jenis: "", pesan: "" });
          }
        }}
        className="w-20 px-2 py-1 text-right tabular-nums"
      />
      <span className="text-xs text-quaternary/80">{baris.batas_sumber === "varian" ? "diatur" : "bawaan"}</span>
      {adaSaran(baris) && (
        <button
          type="button"
          onClick={() => simpan(String(baris.saran_batas))}
          title={`Penjualan bersih 7 hari terakhir varian ini: ${formatAngka(baris.terjual_7_hari)} pcs`}
          className={cx(kelasTautan, "cursor-pointer text-xs")}
        >
          Pakai saran ({formatAngka(baris.saran_batas)})
        </button>
      )}
      {/* Dua wilayah pengumuman yang selalu ada (isinya yang berganti): pembaca layar mengumumkan perubahan isi pada wilayah
          yang sudah ada dengan andal, tidak pada elemen yang baru muncul atau berganti role. */}
      <div className="max-w-40 text-right text-xs">
        <span role="status" className="block text-secondary">
          {kabar.jenis === "galat" ? "" : kabar.pesan}
        </span>
        <span role="alert" className="block text-red-600">
          {kabar.jenis === "galat" ? kabar.pesan : ""}
        </span>
      </div>
    </div>
  );
}

function Judul({ children, penjelasan, label }) {
  return (
    <>
      {children}
      <Petunjuk label={label ?? children}>{penjelasan}</Petunjuk>
    </>
  );
}

const ANGKA = "text-right tabular-nums";

function kolomStok(simpanBatas) {
  return [
    { key: "nama", label: "Produk" },
    { key: "berat", label: "Varian", render: (r) => formatBerat(r.berat) },
    { key: "stok", label: "Stok siap jual", className: ANGKA, render: (r) => formatAngka(r.stok) },
    {
      key: "tertahan",
      label: <Judul penjelasan={TEKS.tertahan} label="Tertahan">Tertahan</Judul>,
      className: ANGKA,
      render: (r) => formatAngka(r.tertahan),
    },
    {
      key: "fisik_gudang",
      label: <Judul penjelasan={TEKS.fisik} label="Fisik di gudang">Fisik di gudang</Judul>,
      className: ANGKA,
      render: (r) => `≈ ${formatAngka(r.fisik_gudang)}`,
    },
    {
      key: "batas",
      label: <Judul penjelasan={TEKS.batas} label="Batas">Batas</Judul>,
      className: ANGKA,
      render: (r) => <SelBatas baris={r} onSimpan={simpanBatas} />,
    },
    { key: "status", label: "Status", render: (r) => <StatusBadge value={r.status} /> },
    {
      key: "terjual_30_hari",
      label: <Judul penjelasan={TEKS.terjual30} label="Terjual 30 hari">Terjual 30 hari</Judul>,
      className: ANGKA,
      render: (r) => (
        <>
          {formatAngka(r.terjual_30_hari)}
          <span className="block text-xs text-quaternary/80">{formatAngka(r.transaksi_30_hari)} transaksi</span>
        </>
      ),
    },
    {
      key: "perkiraan_habis",
      label: <Judul penjelasan={TEKS.perkiraanHabis} label="Perkiraan habis">Perkiraan habis</Judul>,
      className: ANGKA,
      render: (r) => {
        const ket = ketPerkiraanHabis(r);
        return (
          <span title={ket || undefined} className={cx(r.perkiraan_habis_status !== "ada" && "text-quaternary/80 italic")}>
            {teksPerkiraanHabis(r)}
            {ket && <span className="sr-only">. {ket}</span>}
          </span>
        );
      },
    },
    {
      key: "curah",
      label: <Judul penjelasan={TEKS.curah} label="Beras curah siap kemas">Beras curah siap kemas</Judul>,
      className: "whitespace-nowrap",
      render: (r) => (
        <>
          {teksCurah(r)}
          {r.curah_sisa_kg > 0 && <span className="block text-xs text-quaternary/80">dari {formatBerat(r.curah_sisa_kg)} curah</span>}
        </>
      ),
    },
    {
      key: "aksi",
      label: "Aksi",
      className: "whitespace-nowrap",
      render: (r) => (
        <div className="flex flex-col gap-1">
          {r.curah_siap_kemas_pcs > 0 ? (
            <Link to={`/admin/pengemasan?varian=${r.id}`} className={kelasTautan}>
              Kemas
            </Link>
          ) : (
            <span aria-disabled="true" title="Belum ada beras curah yang cukup untuk satu kemasan" className="text-sm text-quaternary/60">
              Kemas
            </span>
          )}
          <Link to={`/admin/penyesuaian-stok?varian=${r.id}`} className={kelasTautan}>
            Sesuaikan
          </Link>
        </div>
      ),
    },
  ];
}

const TEKS_KOSONG = {
  habis: "Tidak ada varian yang habis.",
  menipis: "Tidak ada varian yang menipis.",
  semua: "Belum ada varian produk.",
};


const LABEL_MUTASI = {
  saldo_awal: "Saldo awal",
  pesanan_dibuat: "Pesanan dibuat (stok ditahan)",
  pesanan_ditolak: "Pesanan ditolak",
  pesanan_kedaluwarsa: "Pesanan kedaluwarsa",
  pesanan_dibatalkan_pembeli: "Pesanan dibatalkan pembeli",
  penjualan_dibatalkan_stok_kembali: "Penjualan dibatalkan (stok kembali)",
  pesanan_dihapus: "Pesanan dihapus (stok kembali)",
  pengemasan: "Pengemasan",
  pengemasan_dihapus: "Pengemasan dihapus",
  penyesuaian: "Penyesuaian stok",
  varian_dihapus: "Varian dihapus",
};

function SelisihStok({ nilai }) {
  const angka = Number(nilai || 0);
  return (
    <span className={angka < 0 ? "font-medium text-red-700" : angka > 0 ? "font-medium text-emerald-700" : "text-secondary"}>
      {angka > 0 ? "+" : ""}{formatAngka(angka)} pcs
    </span>
  );
}

function RiwayatStok() {
  const [bulan, setBulan] = useState("");
  const [akhir, setAkhir] = useState(null);
  const [mutasi, setMutasi] = useState(null);
  const [varian, setVarian] = useState("");
  const [dari, setDari] = useState("");
  const [sampai, setSampai] = useState("");
  const [memuatAkhir, setMemuatAkhir] = useState(false);
  const [memuatMutasi, setMemuatMutasi] = useState(false);
  const [galatAkhir, setGalatAkhir] = useState("");
  const [galatMutasi, setGalatMutasi] = useState("");

  async function tampilkanAkhirBulan() {
    if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(bulan)) {
      setGalatAkhir("Pilih bulan yang valid terlebih dahulu.");
      return;
    }
    setMemuatAkhir(true);
    setGalatAkhir("");
    try {
      setAkhir(await api.getLaporanStokAkhirBulan(bulan));
    } catch (err) {
      setGalatAkhir(err.message || "Gagal memuat stok akhir bulan.");
    } finally {
      setMemuatAkhir(false);
    }
  }

  async function tampilkanMutasi() {
    if (Boolean(dari) !== Boolean(sampai)) {
      setGalatMutasi("Isi tanggal Dari dan Sampai bersama-sama.");
      return;
    }
    setMemuatMutasi(true);
    setGalatMutasi("");
    try {
      setMutasi(await api.getMutasiStok({ varian: varian.trim() || undefined, dari: dari || undefined, sampai: sampai || undefined }));
    } catch (err) {
      setGalatMutasi(err.message || "Gagal memuat riwayat mutasi.");
    } finally {
      setMemuatMutasi(false);
    }
  }

  return (
    <section className="mt-6 flex flex-col gap-4 border-t border-quaternary/15 pt-5" aria-labelledby="judul-riwayat-stok" role="region">
      <div>
        <h2 id="judul-riwayat-stok" className="text-base font-semibold text-accentThrd">Riwayat stok</h2>
        <p className="text-sm text-quaternary/80">
          Saldo dihitung dari buku mutasi yang hanya bertambah. Riwayat sebelum tanggal saldo awal P13 tidak tersedia.
          Stok tertahan pesanan berkurang saat pesanan dibuat; buku penjualan baru mencatat penjualan setelah pembayaran diverifikasi.
        </p>
      </div>

      <div className="rounded-xl border border-quaternary/15 p-3">
        <h3 className="text-sm font-semibold text-accentThrd">Stok akhir bulan</h3>
        <div className="mt-2 flex flex-wrap items-end gap-2">
          <label className="flex flex-col gap-1 text-xs text-quaternary">
            Bulan (WIB)
            <Input type="month" value={bulan} onChange={(e) => setBulan(e.target.value)} aria-label="Bulan stok akhir" />
          </label>
          <Button type="button" onClick={tampilkanAkhirBulan} disabled={memuatAkhir}>
            {memuatAkhir ? "Memuat…" : "Tampilkan saldo"}
          </Button>
        </div>
        {galatAkhir && <Notice>{galatAkhir}</Notice>}
        {akhir && (
          <div className="mt-3 flex flex-col gap-2">
            <p className="text-sm text-quaternary" role="status">
              {akhir.riwayat_tersedia
                ? `Saldo akhir ${akhir.bulan}: ${formatAngka(akhir.total_stok)} pcs dari ${formatAngka(akhir.jumlah_varian)} varian.`
                : `Belum ada riwayat mutasi sampai akhir ${akhir.bulan}.`}
            </p>
            {akhir.catatan && <p className="text-xs text-amber-700">{akhir.catatan}</p>}
            <div className="overflow-x-auto overscroll-contain">
              <table className="w-full min-w-[540px] text-sm">
                <thead><tr className="border-b border-quaternary/15 text-left text-xs text-quaternary">
                  <th className="py-2 pr-3">Varian</th><th className="py-2 pr-3">ID</th><th className="py-2 pr-3 text-right">Stok akhir</th><th className="py-2">Mutasi terakhir</th>
                </tr></thead>
                <tbody>{akhir.daftar.map((r) => (
                  <tr key={r.produk_varian_id} className="border-b border-quaternary/10">
                    <td className="py-2 pr-3">{r.nama_produk}{r.berat_kg ? ` ${formatBerat(r.berat_kg)}` : ""}</td>
                    <td className="py-2 pr-3">#{r.produk_varian_id}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatAngka(r.stok_akhir)} pcs</td>
                    <td className="py-2">{r.tanggal_mutasi_terakhir} · {LABEL_MUTASI[r.jenis_mutasi_terakhir] || r.jenis_mutasi_terakhir}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      <div className="rounded-xl border border-quaternary/15 p-3">
        <h3 className="text-sm font-semibold text-accentThrd">Daftar mutasi</h3>
        <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-4">
          <label className="flex flex-col gap-1 text-xs text-quaternary">ID varian (opsional)
            <Input type="number" min="1" value={varian} onChange={(e) => setVarian(e.target.value)} placeholder="Semua varian" />
          </label>
          <label className="flex flex-col gap-1 text-xs text-quaternary">Dari (WIB)
            <Input type="date" value={dari} onChange={(e) => setDari(e.target.value)} />
          </label>
          <label className="flex flex-col gap-1 text-xs text-quaternary">Sampai (WIB)
            <Input type="date" value={sampai} onChange={(e) => setSampai(e.target.value)} />
          </label>
          <div className="flex items-end"><Button type="button" onClick={tampilkanMutasi} disabled={memuatMutasi}>
            {memuatMutasi ? "Memuat…" : "Tampilkan mutasi"}
          </Button></div>
        </div>
        <p className="mt-1 text-xs text-quaternary/80">Tanpa tanggal, server memakai 30 hari kalender terakhir menurut WIB.</p>
        {galatMutasi && <Notice>{galatMutasi}</Notice>}
        {mutasi && (
          <div className="mt-3 flex flex-col gap-2">
            <p className="text-sm text-quaternary" role="status">
              {formatAngka(mutasi.total)} mutasi · {mutasi.dari} s.d. {mutasi.sampai}{mutasi.dibatasi ? " · menampilkan 500 baris pertama" : ""}
            </p>
            <div className="overflow-x-auto overscroll-contain">
              <table className="w-full min-w-[900px] text-sm">
                <thead><tr className="border-b border-quaternary/15 text-left text-xs text-quaternary">
                  <th className="py-2 pr-3">Waktu</th><th className="py-2 pr-3">Varian</th><th className="py-2 pr-3">Jenis</th><th className="py-2 pr-3 text-right">Perubahan</th><th className="py-2 pr-3 text-right">Stok sesudah</th><th className="py-2 pr-3">Rujukan</th><th className="py-2">Oleh</th>
                </tr></thead>
                <tbody>{mutasi.daftar.map((r) => (
                  <tr key={r.id} className="border-b border-quaternary/10">
                    <td className="py-2 pr-3 whitespace-nowrap">{r.tanggal_wib} {r.waktu.slice(11, 16)}</td>
                    <td className="py-2 pr-3">{r.nama_produk}{r.berat_kg ? ` ${formatBerat(r.berat_kg)}` : ""} <span className="text-xs text-quaternary">(#{r.produk_varian_id})</span></td>
                    <td className="py-2 pr-3">{LABEL_MUTASI[r.jenis] || r.jenis}</td>
                    <td className="py-2 pr-3 text-right"><SelisihStok nilai={r.jumlah} /></td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatAngka(r.stok_sesudah)} pcs</td>
                    <td className="py-2 pr-3">{r.rujukan_jenis || "—"}{r.rujukan_id ? ` #${r.rujukan_id}` : ""}</td>
                    <td className="py-2">{r.oleh}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}

export default function TabStok({ data, status, ubahFilter }) {
  const { baris, adaData, galat, memuat, simpanBatas } = data;
  const jumlah = hitungStok(baris);
  const tampil = saringStok(baris, status);

  return (
    <section className="flex flex-col gap-4">
      <div>
        <h2 className="text-base font-semibold text-accentThrd">Stok per varian</h2>
        <p className="text-sm text-quaternary/80">
          Paling mendesak di atas: yang habis dulu, lalu yang diperkirakan paling cepat habis. Batas stok bisa diubah langsung di
          tabel dan tersimpan.
        </p>
      </div>

      <div role="group" aria-label="Filter status stok" className="flex flex-wrap gap-2">
        {FILTER_STOK.map(([nama, label]) => (
          <button
            key={nama}
            type="button"
            aria-pressed={status === nama}
            onClick={() => ubahFilter({ status: nama })}
            className={kelasPil(status === nama)}
          >
            {label} ({formatAngka(jumlah[nama])})
          </button>
        ))}
      </div>

      {galat && adaData && <Notice>{`Gagal memuat ulang: ${galat} Angka di bawah mungkin sudah lama; tekan "Muat ulang".`}</Notice>}

      <DataTable
        ariaLabel="Stok per varian"
        loading={memuat && !adaData}
        error={!adaData ? galat : ""}
        rows={tampil}
        emptyText={TEKS_KOSONG[status]}
        columns={kolomStok(simpanBatas)}
      />

      <p className="text-xs text-quaternary/80">
        Stok siap jual sudah dikurangi pesanan yang belum dibayar (tertahan). Beras curah dipakai bersama semua varian dari produk
        yang sama, jadi angkanya tidak dijumlahkan antar varian. Perkiraan habis dan fisik di gudang hanya perkiraan.
      </p>
      <RiwayatStok />
    </section>
  );
}
