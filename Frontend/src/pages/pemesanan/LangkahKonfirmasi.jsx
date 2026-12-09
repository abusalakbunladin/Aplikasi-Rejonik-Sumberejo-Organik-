import { useState } from "react";
import { motion } from "motion/react";
import Ikon from "./ikon.jsx";
import { KonfirmasiPesananBaru, Lencana } from "./ui.jsx";
import { beratLabel, gabungAlamat, rp } from "./util.js";
import { useKontak } from "../../lib/konten.js";

const seksi =
  "flex flex-col gap-4 rounded-md border-2 border-primary bg-white p-5 sm:p-6";

function Bidang({ label, children }) {
  return (
    <div className="">
      <p className="w-fit rounded-t-md border-2 border-accentThrd bg-accentThrd p-1 px-3 text-xs font-bold tracking-[0.04em] text-white uppercase">
        {label}
      </p>
      <p className="wrap-break-words rounded-tr-md rounded-b-md border-2 border-accentThrd bg-[#ffe6c1] p-1 px-3 text-lg leading-7 font-medium text-accentThrd">
        {children}
      </p>
    </div>
  );
}

function Kepala({ judul, sub, lencana }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="space-y-1">
        <h3 className="text-xl font-semibold text-primary sm:text-3xl">
          {judul}
        </h3>
        <p className="text-sm font-medium text-quaternary">{sub}</p>
      </div>
      <Lencana>{lencana}</Lencana>
    </div>
  );
}

const Centang = ({ children }) => (
  <div className="flex items-center gap-3 rounded-md bg-[#ffe6c1] p-2 px-3 outline-2 outline-accentThrd">
    <span className="grid size-6.5 shrink-0 place-items-center rounded-full bg-side text-white">
      <Ikon nama="check" className="size-4" tebal={2.5} />
    </span>
    <p className="flex-1 text-base font-medium text-accentThrd">{children}</p>
  </div>
);

// Langkah 3: alamat sudah disetujui admin. WhatsApp dipakai untuk mengirim bukti/konfirmasi pembayaran;
// halaman Selesai hanya ditampilkan setelah status pembayaran diverifikasi admin.
// Satu-satunya jalan keluar lain adalah "Buat pesanan baru", supaya pembeli yang membuka tab baru atau berubah pikiran
// tidak terkunci di langkah ini.
export default function LangkahKonfirmasi({
  order,
  baris,
  setuju,
  onSetuju,
  onKonfirmasi,
  onBaru,
}) {
  const { alamatAmbil: ALAMAT_AMBIL } = useKontak();
  const [tanyaBaru, setTanyaBaru] = useState(false);
  const kirim = order.metode === "kirim";
  const adaWA = Boolean(order.wa_link);
  const ongkir = order.ongkir ?? 0;
  const petunjuk = !setuju
    ? "Centang kotak persetujuan untuk mengaktifkan tombol konfirmasi."
    : adaWA
      ? "WhatsApp akan terbuka. Pesanan tetap menunggu sampai admin memverifikasi pembayaran."
      : "Hubungi admin untuk konfirmasi pembayaran.";
  const kelasTombol = setuju
    ? "cursor-pointer"
    : "cursor-not-allowed grayscale";

  return (
    <div className="grid items-start gap-8 select-none lg:grid-cols-[minmax(0,1fr)_360px] xl:grid-cols-[minmax(0,1fr)_460px] xl:gap-12 2xl:grid-cols-[minmax(0,1fr)_592px]">
      <section className="relative h-fit w-fit">
        <div className="relative z-1 flex flex-col gap-7 rounded-sm border-2 border-accentThrd bg-tertiary p-4">
          <header className="space-y-3.5">
            <h2 className="w-fit rounded-lg bg-primary p-2 px-4 text-3xl font-bold text-white sm:text-4xl">
              Konfirmasi Akhir
            </h2>
            <p className="text-base leading-6.5 font-medium text-accentThrd">
              {kirim
                ? "Ini merupakan proses terakhir sebelum pengiriman barang, tolong periksa kembali data anda sebelum melakukan pembayaran."
                : "Ini merupakan proses terakhir sebelum pengambilan barang, tolong periksa kembali data anda sebelum melanjutkan."}
            </p>
          </header>

          <div className={seksi}>
            <Kepala
              judul="Data pemesan"
              sub={
                kirim
                  ? "Informasi penerima dan pengiriman"
                  : "Informasi pemesan dan pengambilan"
              }
              lencana={kirim ? "Siap dikirim" : "Siap diambil"}
            />
            <div className="space-y-3.5">
              <Bidang label="Nama penerima">{order.nama_pembeli}</Bidang>
              <Bidang label="Nomor telepon">{order.no_telepon}</Bidang>
              <Bidang
                label={kirim ? "Alamat pengiriman" : "Alamat pengambilan"}
              >
                {kirim ? gabungAlamat(order) : ALAMAT_AMBIL}
              </Bidang>
              {order.detail_lainnya && (
                <Bidang label={kirim ? "Detail lokasi" : "Catatan pengambilan"}>
                  {order.detail_lainnya}
                </Bidang>
              )}
            </div>
          </div>

          <div className={seksi}>
            <Kepala
              judul={kirim ? "Konfirmasi pengiriman" : "Konfirmasi pengambilan"}
              sub={
                kirim
                  ? "Alamat sudah siap digunakan"
                  : "Alamat pengambilan sudah siap"
              }
              lencana="Alamat valid"
            />
            <div className="space-y-3">
              <Centang>
                {kirim
                  ? "Dikirim ke alamat pelanggan"
                  : "Diambil di alamat kami"}
              </Centang>
              <Centang>
                {kirim
                  ? "Alamat sudah dikonfirmasi dan siap digunakan"
                  : "Alamat pengambilan sudah dikonfirmasi dan siap digunakan"}
              </Centang>
            </div>
          </div>

          <div className={`${seksi} border-2 border-[#446c31]`}>
            <Kepala
              judul="Konfirmasi pembayaran"
              sub="Kirim bukti pembayaran melalui WhatsApp"
              lencana="Menunggu admin"
            />
            <div className="space-y-2.5 rounded-md border-2 border-accentThrd bg-[#ffe6c1] p-4">
              <p className="text-base leading-6.5 font-bold text-accentThrd">
                Alamat telah dikonfirmasi. Pembayaran belum dianggap selesai.
              </p>
              <p className="text-sm leading-6 font-medium text-quaternary">
                Silakan hubungi admin melalui WhatsApp dan kirim bukti
                pembayaran. Pesanan akan tetap berstatus Menunggu Pembayaran
                sampai admin memverifikasi transaksi.
              </p>
            </div>

            <label className="flex cursor-pointer items-center gap-3.5 rounded-md border-2 border-accentThrd bg-[#ffe6c1] p-4">
              <input
                type="checkbox"
                checked={setuju}
                onChange={(e) => onSetuju(e.target.checked)}
                className="size-6 cursor-pointer rounded-md accent-primary hover:accent-primary/90"
              />
              <span className="flex-1 text-xs leading-6.5 font-medium text-accentThrd">
                Saya sudah memeriksa produk, jumlah,{" "}
                {kirim ? "alamat pengiriman" : "alamat pengambilan"}, biaya, dan
                metode pembayaran/pemesanan.
              </span>
            </label>

            {!adaWA && (
              <p
                role="alert"
                className="rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm font-medium text-amber-900"
              >
                Nomor WhatsApp admin belum diatur di server. Catat nomor
                pesananmu (#{order.id}) dan hubungi admin langsung untuk
                pembayaran.
              </p>
            )}

            <div className="space-y-2">
              <motion.button
                type="button"
                disabled={!setuju}
                onClick={onKonfirmasi}
                aria-describedby="petunjuk-konfirmasi"
                className="h-fit w-full"
                initial="rest"
                whileTap="tap"
                animate="rest"
              >
                <motion.div
                  className={`flex items-center justify-center gap-3 rounded-full border p-2.5 px-4 ${kelasTombol}`}
                  variants={{
                    rest: {
                      backgroundColor: "#25D366",
                      borderColor: "#25D366",
                      color: "#ffffff",
                    },
                    tap: {
                      backgroundColor: "#ffffff",
                      color: "#25D366",
                    },
                  }}
                  transition={{
                    duration: 0,
                  }}
                >
                  <span className="">
                    <svg
                      role="img"
                      viewBox="0 0 24 24"
                      xmlns="http://www.w3.org/2000/svg"
                      className="size-6"
                    >
                      <title>WhatsApp</title>
                      <path
                        fill="currentColor"
                        d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413Z"
                      />
                    </svg>
                  </span>
                  <span className="flex-1 text-left text-base font-bold">
                    {adaWA ? "Kirim konfirmasi pembayaran" : "Hubungi admin"}
                  </span>
                  <Ikon nama="arrow-right" className="size-4.5" />
                </motion.div>
              </motion.button>

              <p
                id="petunjuk-konfirmasi"
                className="text-center text-xs font-medium text-quaternary"
              >
                {petunjuk}
              </p>
              <p
                role="status"
                className={`mx-auto w-fit rounded-full border-2 p-0.5 px-3 text-center text-sm font-semibold ${order.status_pembayaran === "ditolak" ? "border-red-600 bg-red-100 text-red-600" : "border-yellow-500 bg-yellow-50 text-yellow-600"}`}
              >
                Status pembayaran:{" "}
                {order.status_pembayaran === "ditolak"
                  ? "Ditolak admin — silakan hubungi admin"
                  : "Menunggu verifikasi admin"}
              </p>
            </div>
          </div>

          {tanyaBaru ? (
            <KonfirmasiPesananBaru
              order={order}
              onYa={onBaru}
              onTidak={() => setTanyaBaru(false)}
            />
          ) : (
            <p className="text-center text-sm font-medium text-accentThrd">
              Bukan pesananmu, atau ingin memesan lagi?{" "}
              <button
                type="button"
                onClick={() => setTanyaBaru(true)}
                className="cursor-pointer font-bold text-primary underline underline-offset-4"
              >
                Buat pesanan baru
              </button>
            </p>
          )}
        </div>

        <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
      </section>

      <aside className="relative lg:sticky lg:top-30">
        <div className="relative z-1 space-y-5 rounded-sm border-2 border-accentThrd bg-tertiary p-4">
          <div className="space-y-2">
            <h2 className="w-fit rounded-lg bg-primary p-2 px-4 text-3xl font-semibold text-white sm:text-[34px]">
              Ringkasan Akhir
            </h2>
            <p className="text-sm font-medium text-accentThrd">
              {kirim
                ? "Periksa kembali item, subtotal, ongkir, dan total pembayaran sebelum konfirmasi."
                : "Periksa kembali item, subtotal, dan total pembayaran sebelum konfirmasi."}
            </p>
          </div>

          <div className="space-y-5">
            <div className="space-y-3.5">
              {baris.map((b) => (
                <div
                  key={b.id}
                  className="flex items-center justify-between gap-4 rounded-md border-2 border-primary bg-white p-4"
                >
                  <p className="text-lg font-semibold text-accentThrd">
                    {b.nama} · {beratLabel(b.berat)}
                    {b.qty > 1 && (
                      <span className="text-primary"> × {b.qty}</span>
                    )}
                  </p>
                  <p className="text-2xl font-bold whitespace-nowrap text-primary">
                    {rp(b.qty * b.harga)}
                  </p>
                </div>
              ))}

              <div className="flex items-center justify-between gap-4 rounded-md border-2 border-primary bg-white p-4">
                <p className="text-lg font-semibold text-accentThrd">
                  Subtotal
                </p>
                <p className="text-2xl font-bold text-primary">
                  {rp(order.total)}
                </p>
              </div>

              <div className="flex items-center justify-between gap-4 rounded-md border-2 border-primary bg-white p-4">
                <p className="text-lg font-semibold text-accentThrd">
                  Pengiriman
                </p>
                <p className="text-2xl font-bold text-primary">
                  {kirim ? rp(ongkir) : "Gratis"}
                </p>
              </div>
            </div>

            <div className="flex flex-col justify-center font-bold">
              <p className="w-fit rounded-t-md bg-primary p-1 px-3 text-center text-2xl text-white">
                Total
              </p>

              <div className="rounded-tr-md rounded-b-md border-2 border-primary bg-white p-4">
                <p className="text-right text-2xl font-bold tracking-wide whitespace-nowrap text-primary sm:text-3xl">
                  {rp(order.total + ongkir)}
                </p>
              </div>
            </div>
          </div>
        </div>

        <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
      </aside>
    </div>
  );
}
