import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import * as api from "../api.js";
import { mulaiPollingTerlihat } from "../../lib/polling.js";
import { StatusBadge } from "../components/dataTable.jsx";
import PengingatPembayaran from "../components/pengingatPembayaran.jsx";
import { Button, Input, Select, Textarea } from "../components/ui.jsx";
import ModalDasar from "../components/ModalDasar.jsx";
import { useAuth } from "../useAuth.js";
import { flattenVarian, formatRupiah, formatTanggal, tahapOrder, tabOrder } from "../utils.js";

// Urutan tab mengikuti alur pesanan: Menunggu Alamat -> Menunggu Pembayaran -> Dikonfirmasi (pembayaran terverifikasi).
// Pesanan yang ditolak admin (alamat atau pembayaran) ikut di tab Dibatalkan; kartunya tetap berlabel Ditolak.
const UKURAN_HALAMAN = 20;
const TAB = [
  ["menunggu_alamat", "Menunggu Alamat"],
  ["menunggu_pembayaran", "Menunggu Pembayaran"],
  ["dikonfirmasi", "Dikonfirmasi"],
  ["dibatalkan", "Dibatalkan"],
  ["kedaluwarsa", "Kedaluwarsa"],
  ["semua", "Semua"],
];
const alamat = (o) => [o.nama_jalan, o.kecamatan, o.kota, o.provinsi, o.kode_pos].filter(Boolean).join(", ");
const nomorWa = (n) => (n || "").replace(/\D/g, "").replace(/^0/, "62");

// Pilihan alasan pembatalan. Kode HARUS sama dengan backend/app/buku_penjualan.py (ALASAN_PEMBATALAN); server menolak kode lain.
const ALASAN_PEMBATALAN = [
  ["barang_rusak", "Barang rusak"],
  ["salah_kirim", "Salah kirim"],
  ["pembeli_membatalkan", "Pembeli membatalkan"],
  ["pembayaran_bermasalah", "Pembayaran bermasalah"],
  ["lainnya", "Lainnya"],
];

// Dialog "Batalkan penjualan": pilihan alasan (wajib), keterangan bebas, pilihan mengembalikan stok, dan penjelasan akibatnya.
// Penjualan yang sudah diverifikasi tidak dihapus; pembatalannya dicatat sebagai baris negatif di buku penjualan pada tanggal
// hari ini. Keterangan wajib (3-250 karakter) hanya untuk "Lainnya"; untuk pilihan lain boleh kosong, tetapi bila diisi
// harus 3-250 karakter.
function DialogBatalkanPenjualan({ order, onTutup, onKonfirmasi }) {
  const [alasanKode, setAlasanKode] = useState("");
  const [alasan, setAlasan] = useState("");
  const [kembalikanStok, setKembalikanStok] = useState(false);
  const [proses, setProses] = useState(false);
  const [error, setError] = useState("");
  const kolomKode = useRef(null);
  const alasanBersih = alasan.trim();
  const keteranganWajib = alasanKode === "lainnya";
  const keteranganValid = alasanBersih.length === 0 ? !keteranganWajib : alasanBersih.length >= 3 && alasanBersih.length <= 250;
  const alasanValid = alasanKode !== "" && keteranganValid;

  async function kirim(e) {
    e.preventDefault();
    if (!alasanValid || proses) return;
    setProses(true);
    setError("");
    try {
      await onKonfirmasi({ alasanKode, alasan: alasanBersih, kembalikanStok });
      onTutup();
    } catch (err) {
      setError(err.message || "Gagal membatalkan penjualan.");
      setProses(false);
    }
  }

  const idForm = `form-batal-${order.id}`;
  const idJudul = `judul-batal-${order.id}`;

  return (
    <ModalDasar
      terbuka
      onTutup={onTutup}
      sibuk={proses}
      judulId={idJudul}
      fokusAwalRef={kolomKode}
      lebar="max-w-lg"
      kelasBadan="p-5"
      header={(
        <div className="px-5 py-4">
          <h2 id={idJudul} className="text-lg font-semibold text-primary">Batalkan penjualan #{order.id}</h2>
        </div>
      )}
      footer={(
        <div className="px-5 py-3">
          {error && <p role="alert" className="mb-3 text-sm text-red-600">{error}</p>}
          <div className="flex flex-wrap justify-end gap-2">
            <Button type="button" variant="ghost" onClick={onTutup} disabled={proses}>Kembali</Button>
            <Button type="submit" form={idForm} variant="danger" disabled={!alasanValid || proses}>
              {proses ? "Memproses…" : "Batalkan penjualan"}
            </Button>
          </div>
        </div>
      )}
    >
      <form id={idForm} onSubmit={kirim} className="space-y-3">
        <p className="mt-1 text-sm text-quaternary">
          {order.nama_pembeli} · total diterima {formatRupiah(order.total + order.ongkir)}
        </p>
        <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-accentThrd">
          <li>Pesanan menjadi Dibatalkan dan tidak lagi dihitung sebagai penjualan.</li>
          <li>Laporan mencatat pembatalan sebagai angka negatif pada tanggal HARI INI; angka bulan yang sudah lewat tidak berubah.</li>
          <li>Catatan penjualan asli dan alasan di bawah tetap tersimpan di buku penjualan. Tindakan ini tidak bisa dibatalkan.</li>
        </ul>

        <label className="mt-4 flex flex-col gap-1 text-sm">
          <span className="font-medium text-accentThrd">Alasan pembatalan <span aria-hidden="true" className="text-red-600">*</span></span>
          <Select ref={kolomKode} value={alasanKode} onChange={(e) => setAlasanKode(e.target.value)} required>
            <option value="">— Pilih alasan —</option>
            {ALASAN_PEMBATALAN.map(([kode, label]) => (
              <option key={kode} value={kode}>{label}</option>
            ))}
          </Select>
        </label>

        <label className="mt-3 flex flex-col gap-1 text-sm">
          <span className="font-medium text-accentThrd">
            Keterangan {keteranganWajib ? "(wajib untuk \"Lainnya\", 3–250 karakter)" : "(opsional, 3–250 karakter bila diisi)"}
          </span>
          <Textarea
            rows={3}
            maxLength={250}
            value={alasan}
            onChange={(e) => setAlasan(e.target.value)}
            placeholder="Mis. pembeli minta pembatalan, barang rusak di perjalanan"
          />
          <span className="text-xs text-quaternary/70">{alasan.length}/250</span>
        </label>

        <label className="mt-3 flex items-start gap-2 text-sm text-accentThrd">
          <input type="checkbox" checked={kembalikanStok} onChange={(e) => setKembalikanStok(e.target.checked)} className="mt-0.5" />
          <span>
            <strong>Kembalikan stok ke varian.</strong> Centang bila barangnya kembali ke gudang. Tanpa centang, stok tetap
            berkurang (barang dianggap hilang atau sudah terpakai).
          </span>
        </label>

      </form>
    </ModalDasar>
  );
}

function KartuOrder({ order, labelVarian, onUbah, onPembayaran, onBatalkanPenjualan, onHapus }) {
  const { adalahPemilik } = useAuth(); // hanya pemilik yang boleh membatalkan penjualan; server yang menegakkan (403)
  const kirim = order.metode === "kirim";
  const tahap = tahapOrder(order);
  const [ongkir, setOngkir] = useState("");
  const [proses, setProses] = useState(false);
  const [error, setError] = useState("");
  const [dialogBatal, setDialogBatal] = useState(false);
  const total = order.total + order.ongkir;
  const pesan =
    `Halo ${order.nama_pembeli}, terkait pesanan #${order.id} di Sumberejo Organik.` +
    (order.status_konfirmasi === "dikonfirmasi" ? ` Total pembayaran ${formatRupiah(total)}.` : "");

  async function verifikasiPembayaran(status = "dikonfirmasi") {
    const label = status === "dikonfirmasi" ? "konfirmasi pembayaran" : "tolak pembayaran";
    if (!window.confirm(`Yakin ${label} pesanan #${order.id}?`)) return;
    if (typeof onPembayaran !== "function") {
      setError("Aksi verifikasi pembayaran belum tersedia. Muat ulang halaman admin.");
      return;
    }
    setProses(true);
    setError("");
    try {
      await onPembayaran(order.id, status);
    } catch (err) {
      setError(err.message || "Gagal memperbarui status pembayaran.");
    } finally {
      setProses(false);
    }
  }

  async function ubah(status) {
    if (status === "ditolak" && !window.confirm(`Tolak pesanan #${order.id}? Stok yang dipesan akan dikembalikan.`)) return;
    setProses(true);
    setError("");
    try {
      await onUbah(order.id, { status_konfirmasi: status, ongkir: status === "dikonfirmasi" && kirim ? Number(ongkir) : 0 });
    } catch (err) {
      setError(err.message || "Gagal memperbarui pesanan.");
    } finally {
      setProses(false);
    }
  }

  // Pesanan selain yang pembayarannya sudah terverifikasi bisa dihapus (yang terverifikasi memakai Batalkan penjualan).
  // Dampaknya berbeda per status (aturannya sama dengan server), jadi pesan konfirmasinya menjelaskan akibat pada stok.
  const AKIBAT_HAPUS = {
    menunggu_alamat: "Pesanan ini belum dikonfirmasi: stok yang ditahannya akan DIKEMBALIKAN. Pembeli yang sedang menunggu akan melihat pesanannya hilang.",
    menunggu_pembayaran:
      "Alamat sudah disetujui tetapi pembayaran belum diverifikasi: stok yang ditahan akan DIKEMBALIKAN. Pembeli yang sedang menunggu akan melihat pesanannya hilang.",
    ditolak: "Pesanan ini ditolak dan stoknya sudah dikembalikan, jadi stok tidak berubah.",
    kedaluwarsa: "Pesanan ini sudah kedaluwarsa dan stoknya sudah dikembalikan, jadi stok tidak berubah.",
    dibatalkan: "Pesanan ini sudah dibatalkan, jadi stok tidak berubah saat dihapus. Pembatalan penjualan oleh admin tetap tercatat di buku penjualan (Laporan).",
  };
  async function hapus() {
    if (!window.confirm(`Hapus pesanan #${order.id} (${order.nama_pembeli}) secara permanen?\n\n${AKIBAT_HAPUS[tahap] ?? ""}\n\nTindakan ini tidak bisa dibatalkan.`)) return;
    setProses(true);
    setError("");
    try {
      await onHapus(order.id);
    } catch (err) {
      setError(err.message || "Gagal menghapus pesanan.");
    } finally {
      setProses(false);
    }
  }

  return (
    <div className="rounded-lg border border-quaternary/15 bg-white">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-quaternary/15 px-4 py-3">
        <div>
          <p className="font-semibold text-accentThrd">#{order.id} — {order.nama_pembeli}</p>
          <p className="text-xs text-quaternary">{formatTanggal(order.tanggal)}</p>
        </div>
        <div className="flex items-center gap-2">
          <span className="rounded-full bg-tertiary/60 px-2.5 py-1 text-xs font-medium text-accentThrd">
            {kirim ? "Dikirim" : "Ambil sendiri"}
          </span>
          <StatusBadge value={tahap} />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 px-4 py-3 sm:grid-cols-2">
        <div className="text-sm text-quaternary">
          <p className="mb-1">No. WhatsApp: {order.no_telepon || "-"}</p>
          {kirim ? (
            <>
              <p>Alamat: {alamat(order) || "-"}</p>
              {order.detail_lainnya && <p className="mt-1">Petunjuk lokasi: {order.detail_lainnya}</p>}
            </>
          ) : (
            <p>Diambil sendiri oleh pembeli, tanpa ongkos kirim.</p>
          )}
        </div>
        <div className="text-sm text-accentThrd">
          {order.items.map((it) => (
            <div key={it.id} className="flex justify-between gap-3">
              <span>{labelVarian(it.produk_varian_id)} × {it.jumlah}</span>
              <span>{formatRupiah(it.harga_saat_itu * it.jumlah)}</span>
            </div>
          ))}
          <div className="mt-2 flex justify-between border-t border-quaternary/10 pt-2">
            <span>Subtotal produk</span>
            <span>{formatRupiah(order.total)}</span>
          </div>
          {kirim && (
            <div className="flex justify-between">
              <span>Ongkos kirim</span>
              <span>{order.status_konfirmasi === "dikonfirmasi" ? formatRupiah(order.ongkir) : "Belum dihitung"}</span>
            </div>
          )}
          <div className="flex justify-between font-semibold text-primary">
            <span>Total</span>
            <span>{formatRupiah(total)}</span>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-end gap-3 border-t border-quaternary/15 px-4 py-3">
        {error && <p className="w-full text-sm text-red-600">{error}</p>}
        {tahap === "menunggu_alamat" && (
          <>
            <p className="w-full text-sm text-amber-800">
              {kirim
                ? "Hubungi pembeli lewat WhatsApp untuk memastikan alamat pengiriman. Setelah alamat sesuai, isi ongkos kirim lalu setujui: pesanan pindah ke Menunggu Pembayaran."
                : "Hubungi pembeli lewat WhatsApp untuk memastikan pengambilan di tempat. Setelah disetujui, pesanan pindah ke Menunggu Pembayaran."}
            </p>
            {kirim && (
              <label className="flex flex-col gap-1 text-sm">
                <span className="font-medium text-accentThrd">Ongkos kirim (Rp)</span>
                <Input type="number" min="0" max="10000000" step="1" value={ongkir} onChange={(e) => setOngkir(e.target.value)} className="w-40" />
              </label>
            )}
            <Button onClick={() => ubah("dikonfirmasi")} disabled={proses || (kirim && ongkir === "")}>
              {proses ? "Memproses…" : kirim ? "Konfirmasi alamat" : "Setujui ambil di tempat"}
            </Button>
            <Button variant="danger" onClick={() => ubah("ditolak")} disabled={proses}>Tolak</Button>
          </>
        )}
        {tahap === "menunggu_pembayaran" && (
          <>
            <p className="w-full text-sm text-amber-800">
              {kirim ? "Alamat telah disetujui." : "Pengambilan di tempat telah disetujui."} Pesanan belum dihitung sebagai penjualan. Verifikasi pembayaran setelah bukti transaksi diterima melalui WhatsApp.
            </p>
            <Button onClick={() => verifikasiPembayaran("dikonfirmasi")} disabled={proses}>
              {proses ? "Memproses…" : "Konfirmasi pembayaran"}
            </Button>
            <Button variant="danger" onClick={() => verifikasiPembayaran("ditolak")} disabled={proses}>Tolak pembayaran</Button>
          </>
        )}
        {tahap === "dikonfirmasi" && (
          <p className="w-full text-sm font-medium text-green-700">
            Pembayaran sudah diverifikasi. Penjualan tercatat di buku penjualan (Laporan) dan tidak bisa dihapus; bila perlu
            dikoreksi, gunakan Batalkan penjualan.
          </p>
        )}
        {tahap === "ditolak" && (
          <p className="w-full text-sm font-medium text-red-700">
            {order.status_konfirmasi === "ditolak" ? "Pesanan ditolak oleh admin" : "Pembayaran ditolak oleh admin"}; stok sudah dikembalikan.
          </p>
        )}
        {tahap === "dibatalkan" && (
          <p className="w-full text-sm text-quaternary">
            Pesanan dibatalkan. Bila ini penjualan terverifikasi yang dibatalkan admin, jejaknya (alasan dan angka negatif) tetap
            tersimpan di buku penjualan.
          </p>
        )}
        {tahap === "kedaluwarsa" && (
          <p className="w-full text-sm text-quaternary">
            Dibatalkan otomatis karena melewati batas waktu (alamat belum disetujui atau pembayaran belum diverifikasi); stok sudah
            dikembalikan. Pembayaran pesanan ini tidak bisa diverifikasi lagi: minta pembeli membuat pesanan baru.
          </p>
        )}
        <a
          href={`https://wa.me/${nomorWa(order.no_telepon)}?text=${encodeURIComponent(pesan)}`}
          target="_blank"
          rel="noreferrer"
          className="rounded-lg border border-primary/30 px-4 py-2 text-sm font-semibold text-primary hover:bg-primary/5"
        >
          Chat pembeli
        </a>
        {tahap === "dikonfirmasi" ? (
          adalahPemilik ? (
            <Button variant="danger" className="ml-auto" onClick={() => setDialogBatal(true)} disabled={proses}>
              Batalkan penjualan
            </Button>
          ) : (
            <p className="ml-auto max-w-xs text-right text-sm text-quaternary" data-testid="info-hanya-pemilik">
              Hanya pemilik usaha yang dapat membatalkan penjualan.
            </p>
          )
        ) : (
          <Button variant="danger" className="ml-auto" onClick={hapus} disabled={proses}>
            {proses ? "Menghapus…" : "Hapus"}
          </Button>
        )}
      </div>
      {dialogBatal && (
        <DialogBatalkanPenjualan
          order={order}
          onTutup={() => setDialogBatal(false)}
          onKonfirmasi={(data) => onBatalkanPenjualan(order.id, data)}
        />
      )}
    </div>
  );
}

export default function Order() {
  const [rows, setRows] = useState([]);
  const [ringkasanOrder, setRingkasanOrder] = useState(null);
  const [produkList, setProdukList] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("menunggu_alamat");
  const [cari, setCari] = useState("");
  const [cariServer, setCariServer] = useState("");
  const [offset, setOffset] = useState(0);
  const [totalHasil, setTotalHasil] = useState(0);
  const [menghapus, setMenghapus] = useState(false);
  const [info, setInfo] = useState("");
  const [galatHapus, setGalatHapus] = useState("");
  // Daftar "Perlu diingatkan" dimuat terpisah: kegagalannya tidak boleh menghilangkan daftar pesanan.
  const [pengingat, setPengingat] = useState(null);
  const [galatPengingat, setGalatPengingat] = useState("");
  const terpasangRef = useRef(false);
  const revisiDataRef = useRef(0);

  const daftarVarian = useMemo(() => flattenVarian(produkList), [produkList]);
  const labelVarian = (id) => daftarVarian.find((v) => v.id === id)?.label || `Varian #${id}`;

  // Debounce pencarian agar tidak mengirim permintaan pada setiap ketukan tombol.
  useEffect(() => {
    const timer = window.setTimeout(() => { setOffset(0); setCariServer(cari.trim()); }, 300);
    return () => window.clearTimeout(timer);
  }, [cari]);

  // Pemuatan pertama menampilkan "Memuat…"; refresh berikutnya hanya memuat halaman aktif.
  const muat = useCallback(async () => {
    const revisiSaatMulai = revisiDataRef.current;
    try {
      const [orders, produk, ringkasan, ping] = await Promise.all([
        api.getOrdersPage({ tahap: filter, cari: cariServer, limit: UKURAN_HALAMAN, offset }),
        api.getProduk(),
        api.getOrderRingkasan().then((data) => ({ data }), (err) => ({ err })),
        api.getPesananPerluDiingatkan().then(
          (data) => ({ data }),
          (err) => ({ err }),
        ),
      ]);
      if (!terpasangRef.current || revisiSaatMulai !== revisiDataRef.current) return;
      setRows(orders.items || []);
      setTotalHasil(orders.total);
      setProdukList(produk);
      setError("");
      // Bila endpoint ringkasan gagal (mis. backend belum diperbarui), daftar tetap berfungsi
      // dan hitungan tab sementara dihitung dari data pesanan yang sudah dimuat.
      setRingkasanOrder(ringkasan.err ? null : ringkasan.data);
      if (ping.err) setGalatPengingat(ping.err.message || "terjadi kesalahan");
      else {
        setPengingat(ping.data);
        setGalatPengingat("");
      }
    } catch (err) {
      if (terpasangRef.current && revisiSaatMulai === revisiDataRef.current) {
        setError(err.message || "Gagal memuat pesanan.");
      }
    } finally {
      if (terpasangRef.current && revisiSaatMulai === revisiDataRef.current) setLoading(false);
    }
  }, [filter, cariServer, offset]);

  useEffect(() => {
    terpasangRef.current = true;
    const hentikanPolling = mulaiPollingTerlihat(muat, 15000);
    return () => {
      terpasangRef.current = false;
      hentikanPolling();
    };
  }, [muat]);

  // Hubungkan aksi di kartu pesanan ke endpoint verifikasi pembayaran admin.
  // Respons server langsung dipakai untuk memperbarui kartu tanpa menunggu polling 15 detik.
  const ubahPembayaran = useCallback(async (id, status) => {
    const terbaru = await api.confirmPayment(id, status);
    revisiDataRef.current += 1;
    setRows((sebelumnya) => sebelumnya.map((o) => (o.id === id ? { ...o, ...terbaru } : o)));
    await muat();
    // Dibayar atau ditolak: pesanan tidak lagi menunggu pembayaran, jadi keluar dari daftar pengingat tanpa menunggu polling.
    setPengingat((p) => (p ? { ...p, daftar: p.daftar.filter((x) => x.id !== id) } : p));
    return terbaru;
  }, [muat]);

  // Batalkan penjualan terverifikasi (alasan wajib). Respons server langsung dipakai memperbarui kartu.
  const batalkanPenjualan = useCallback(async (id, data) => {
    const terbaru = await api.batalkanPenjualan(id, data);
    revisiDataRef.current += 1;
    setRows((sebelumnya) => sebelumnya.map((o) => (o.id === id ? { ...o, ...terbaru } : o)));
    await muat();
    return terbaru;
  }, [muat]);

  const jumlah = (k) => {
    if (!ringkasanOrder) return k === "semua" ? rows.length : rows.filter((r) => tabOrder(r) === k).length;
    const perTahap = ringkasanOrder.per_tahap || {};
    if (k === "semua") return ringkasanOrder.total ?? rows.length;
    if (k === "dibatalkan") return (perTahap.dibatalkan || 0) + (perTahap.ditolak || 0);
    return perTahap[k] ?? 0;
  };
  // Filter tahap dan pencarian dikerjakan backend; rows hanya berisi satu halaman hasil.
  const kata = cariServer.toLowerCase();
  const tampil = rows;
  const halamanAktif = Math.floor(offset / UKURAN_HALAMAN) + 1;
  const jumlahHalaman = Math.max(1, Math.ceil(totalHasil / UKURAN_HALAMAN));

  // Pesanan dengan pembayaran terverifikasi (penjualan) tidak pernah ikut dihapus: server melewatinya, dan di sini pun
  // dikecualikan dari daftar. Mengoreksinya lewat Batalkan penjualan di kartu masing-masing.
  const dapatDihapus = tampil.filter((o) => tahapOrder(o) !== "dikonfirmasi");
  const terlindungi = tampil.length - dapatDihapus.length;

  // Menghapus PERSIS pesanan yang sedang tampil dan boleh dihapus (mengikuti tab dan pencarian), bukan "semua di database".
  // Dampak per status dijelaskan di dialog.
  async function hapusSemuaTampil() {
    if (dapatDihapus.length === 0) return;
    const ids = dapatDihapus.map((o) => o.id);
    const per = {};
    for (const o of dapatDihapus) {
      const t = tahapOrder(o);
      per[t] = (per[t] || 0) + 1;
    }
    const baris = [];
    if (per.menunggu_alamat) baris.push(`• ${per.menunggu_alamat} menunggu alamat: stok yang ditahan DIKEMBALIKAN; pembeli yang menunggu melihat pesanannya hilang.`);
    if (per.menunggu_pembayaran) baris.push(`• ${per.menunggu_pembayaran} menunggu pembayaran: stok yang ditahan DIKEMBALIKAN; pembeli yang menunggu melihat pesanannya hilang.`);
    const batal = (per.ditolak || 0) + (per.kedaluwarsa || 0) + (per.dibatalkan || 0);
    if (batal) baris.push(`• ${batal} ditolak/kedaluwarsa/dibatalkan: stok tidak berubah saat dihapus.`);
    if (terlindungi) baris.push(`• ${terlindungi} pesanan dengan pembayaran terverifikasi TIDAK ikut dihapus (gunakan Batalkan penjualan).`);
    if (!window.confirm(`Hapus ${ids.length} pesanan yang sedang tampil secara permanen?\n\n${baris.join("\n")}\n\nTindakan ini tidak bisa dibatalkan.`)) return;
    setMenghapus(true);
    setInfo("");
    setGalatHapus("");
    try {
      let terhapus = 0;
      let dilewati = 0;
      for (let i = 0; i < ids.length; i += 500) {
        const r = await api.deleteOrders(ids.slice(i, i + 500));
        revisiDataRef.current += 1;
        terhapus += r.terhapus;
        dilewati += r.dilewati_dikonfirmasi;
      }
      setInfo(`${terhapus} pesanan dihapus.${dilewati ? ` ${dilewati} dilewati karena sudah menjadi penjualan terverifikasi.` : ""}`);
    } catch (err) {
      setGalatHapus(err.message || "Gagal menghapus pesanan.");
    } finally {
      setMenghapus(false);
      await muat();
    }
  }

  // Dari daftar pengingat: pindah ke tab Menunggu Pembayaran. Pencarian sengaja dikosongkan, bukan diisi `#nomor`: pencarian
  // yang ada mencocokkan `#N` juga ke nomor telepon yang memuat angka N, jadi akan menampilkan pesanan lain.
  const bukaTabPembayaran = () => {
    setFilter("menunggu_pembayaran");
    setOffset(0);
    setCari("");
  };

  return (
    <div className="flex flex-col gap-4">
      <PengingatPembayaran data={pengingat} galat={galatPengingat} onBuka={bukaTabPembayaran} />
      <div className="flex flex-wrap items-center gap-2">
        {TAB.map(([k, label]) => (
          <button
            key={k}
            type="button"
            onClick={() => { setFilter(k); setOffset(0); }}
            className={`min-h-11 rounded-full px-4 py-2 text-sm font-medium focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-secondary ${
              filter === k ? "bg-primary text-white" : "border border-quaternary/20 bg-white text-accentThrd"
            }`}
          >
            {label} ({jumlah(k)})
          </button>
        ))}
        <Input
          type="search"
          value={cari}
          onChange={(e) => setCari(e.target.value)}
          placeholder="Cari nomor, nama, atau no. WhatsApp"
          aria-label="Cari pesanan"
          className="ml-auto w-full sm:w-72"
        />
      </div>

      {info && <p role="status" className="rounded-lg bg-green-50 px-3 py-2 text-sm text-green-800">{info}</p>}
      {galatHapus && <p role="alert" className="text-sm text-red-600">{galatHapus}</p>}
      {!loading && !error && tampil.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-quaternary">
          <span>
            {totalHasil} pesanan {kata ? "cocok dengan pencarian" : "di tab ini"} · menampilkan {tampil.length}
            {terlindungi > 0 && ` · ${terlindungi} dengan pembayaran terverifikasi tidak bisa dihapus (gunakan Batalkan penjualan)`}
          </span>
          {dapatDihapus.length > 0 && (
            <button
              type="button"
              onClick={hapusSemuaTampil}
              disabled={menghapus}
              className="cursor-pointer rounded-lg border border-red-300 px-3 py-1.5 text-sm font-semibold text-red-700 hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {menghapus ? "Menghapus…" : `Hapus semua yang tampil (${dapatDihapus.length})`}
            </button>
          )}
        </div>
      )}
      {loading && <p className="text-sm text-quaternary/70">Memuat pesanan…</p>}
      {!loading && error && <p className="text-sm text-red-600">{error}</p>}
      {!loading && !error && tampil.length === 0 && (
        <p className="text-sm text-quaternary/70">
          {kata ? "Tidak ada pesanan yang cocok dengan pencarian." : "Belum ada pesanan di tab ini."}
        </p>
      )}
      {!loading && tampil.map((o) => (
        <KartuOrder
          key={o.id}
          order={o}
          labelVarian={labelVarian}
          onUbah={async (id, data) => {
            await api.confirmOrder(id, data);
            revisiDataRef.current += 1;
            await muat();
          }}
          onPembayaran={ubahPembayaran}
          onBatalkanPenjualan={batalkanPenjualan}
          onHapus={async (id) => {
            await api.deleteOrder(id);
            revisiDataRef.current += 1;
            await muat();
          }}
        />
      ))}
      {!loading && !error && totalHasil > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-quaternary/15 pt-4">
          <span className="text-sm text-quaternary">Halaman {halamanAktif} dari {jumlahHalaman}</span>
          <div className="flex gap-2">
            <button type="button" onClick={() => setOffset(Math.max(0, offset - UKURAN_HALAMAN))} disabled={offset === 0 || loading} className="rounded-lg border border-quaternary/20 px-3 py-2 text-sm disabled:opacity-40">Sebelumnya</button>
            <button type="button" onClick={() => setOffset(offset + UKURAN_HALAMAN)} disabled={offset + UKURAN_HALAMAN >= totalHasil || loading} className="rounded-lg border border-quaternary/20 px-3 py-2 text-sm disabled:opacity-40">Berikutnya</button>
          </div>
        </div>
      )}
    </div>
  );
}
