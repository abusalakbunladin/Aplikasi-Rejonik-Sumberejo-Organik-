import { formatRupiah, formatTanggal } from "../utils.js";

// Daftar "Perlu diingatkan" di halaman Pesanan: pesanan yang alamatnya sudah disetujui tetapi belum dibayar lebih dari
// `jam_pengingat` jam (bawaan 24). Aplikasi tidak mengirim WhatsApp sendiri: admin menekan tautan wa.me yang sudah berisi
// teks pengingat (dibuat server, lihat GET /api/order/perlu-diingatkan). Setelah `jam_kedaluwarsa` jam sejak alamat disetujui
// (bawaan 48) pesanan dibatalkan otomatis dan stoknya dikembalikan.
//
// Pesanan yang disetujui sebelum riwayat tahap ada (`perlu_ditinjau`) tidak punya catatan waktu persetujuan, jadi tidak
// ikut dibatalkan otomatis: admin yang memutuskan setelah menghubungi pembeli.
export default function PengingatPembayaran({ data, galat, onBuka }) {
  if (galat && !data) {
    return (
      <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600">
        Daftar &quot;Perlu diingatkan&quot; gagal dimuat: {galat}
      </p>
    );
  }
  const daftar = data?.daftar ?? [];
  if (daftar.length === 0) return null;

  return (
    <section aria-labelledby="judul-pengingat" className="rounded-lg border border-amber-300 bg-amber-50">
      <div className="border-b border-amber-200 px-4 py-3">
        <h2 id="judul-pengingat" className="font-semibold text-amber-900">
          Perlu diingatkan ({daftar.length})
        </h2>
        <p className="mt-1 text-sm text-amber-900">
          Alamat sudah disetujui tetapi belum dibayar lebih dari {data.jam_pengingat} jam. Pesanan yang belum dibayar{" "}
          {data.jam_kedaluwarsa} jam sejak alamat disetujui dibatalkan otomatis dan stoknya dikembalikan.
        </p>
      </div>
      <ul className="divide-y divide-amber-200">
        {daftar.map((p) => (
          <li key={p.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
            <div className="min-w-0 text-sm">
              <p className="font-semibold text-accentThrd">
                #{p.id} — {p.nama_pembeli}
                <span className="ml-2 font-normal text-quaternary">{formatRupiah(p.total_dibayar)}</span>
                {p.perlu_ditinjau && (
                  <span className="ml-2 rounded-full bg-red-100 px-2 py-0.5 text-xs font-medium text-red-800">Perlu ditinjau</span>
                )}
              </p>
              {p.perlu_ditinjau ? (
                <p className="text-amber-900">
                  Dibuat {p.jam_menunggu} jam lalu. Waktu persetujuan alamat tidak tercatat (pesanan lama), jadi tidak dibatalkan
                  otomatis: hubungi pembeli, lalu tolak pembayaran atau hapus bila tidak jadi.
                </p>
              ) : (
                <p className="text-amber-900">
                  Menunggu {p.jam_menunggu} jam sejak alamat disetujui. Dibatalkan otomatis {formatTanggal(p.batas_bayar)}.
                </p>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => onBuka?.()}
                className="cursor-pointer rounded-lg border border-primary/30 bg-white px-3 py-2 text-sm font-semibold text-primary hover:bg-primary/5"
              >
                Buka tab pembayaran
              </button>
              {p.wa_link ? (
                <a
                  href={p.wa_link}
                  target="_blank"
                  rel="noreferrer"
                  className="rounded-lg bg-primary px-3 py-2 text-sm font-semibold text-white hover:bg-secondary"
                >
                  Ingatkan lewat WhatsApp
                </a>
              ) : (
                <span className="text-sm text-red-700">Nomor WhatsApp pembeli tidak valid</span>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
