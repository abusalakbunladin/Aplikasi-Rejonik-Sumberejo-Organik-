import Ikon from "./ikon.jsx";
import { LINK_LACAK_PAKET, rpSpasi } from "./util.js";
import { motion } from "motion/react";

function Baris({ label, nilai }) {
  return (
    <div className="flex items-center justify-between bg-[#ffe6c1] text-base outline-2 outline-accentThrd sm:text-lg">
      <div className="w-full max-w-60 border-r border-accentThrd p-2.75 px-3">
        <p className="font-bold text-quaternary">{label}</p>
      </div>

      <div className="w-full border-l border-accentThrd p-2.75 px-3">
        <p className="text-right font-semibold text-accentThrd">{nilai}</p>
      </div>
    </div>
  );
}

// Langkah 4: pesanan sudah dikonfirmasi admin dan pelanggan sudah menyetujui ringkasan akhir.
export default function LangkahSelesai({ order, onBaru }) {
  const kirim = order.metode === "kirim";
  return (
    <div className="relative mx-auto h-fit w-full select-none">
      <div className="relative z-1 flex w-full flex-col gap-7 rounded-sm border-2 border-accentThrd bg-tertiary p-4">
        <div className="flex w-fit flex-row items-center gap-6 rounded-lg bg-primary p-2 px-4 text-center">
          <span className="grid place-items-center rounded-full border-2 border-side bg-white p-1 text-side">
            <Ikon nama="check" className="size-7" tebal={3} />
          </span>
          <h2 className="text-3xl leading-[1.2] font-semibold text-white sm:text-4xl">
            Pesanan Berhasil Dikonfirmasi
          </h2>
        </div>
        <p className="text-base leading-normal text-accentThrd sm:text-lg">
          {kirim
            ? "Terima kasih. Alamat dan pembayaran pesanan kamu sudah diverifikasi admin. Pesanan siap diproses."
            : "Terima kasih. Pembayaran pesanan kamu sudah diverifikasi admin. Pesanan siap diambil sesuai kesepakatan dengan admin."}
        </p>

        <div className="flex flex-col md:flex-row gap-3">
          <div className="w-full justify-center rounded-md border-2 border-primary bg-white p-4">
            <div className="flex flex-col justify-center overflow-hidden rounded-md border-2 border-accentThrd">
              <Baris label="Nama" nilai={order.nama_pembeli} />
              <Baris
                label={kirim ? "Metode pengiriman" : "Metode pengambilan"}
                nilai={kirim ? "Dikirim ke alamat" : "Ambil di alamat kami"}
              />
              <Baris label="Status pembayaran" nilai="Terverifikasi admin" />
            </div>
          </div>

          <div className="flex w-full flex-col gap-3">
            <div className="flex flex-col">
              <div className="flex w-full justify-between rounded-t-md border-2 border-b border-primary bg-white">
                <p className="h-fit w-fit rounded-br-md bg-primary p-0.5 px-2 text-center text-sm font-bold text-white">
                  Total Pesanan
                </p>

                <div className="p-2">
                  <p className="text-right text-1xl font-bold tracking-wide whitespace-nowrap text-primary sm:text-2xl">
                    {rpSpasi(order.total).toUpperCase()}
                  </p>
                </div>
              </div>

              <div className="flex w-full justify-between rounded-b-md border-2 border-t border-primary bg-white">
                <p className="h-fit w-fit rounded-br-md bg-primary p-0.5 px-2 text-center text-sm font-bold text-white">
                  Biaya Pengiriman
                </p>

                <div className="p-2">
                  <p className="text-right text-1xl font-bold tracking-wide whitespace-nowrap text-primary sm:text-2xl">
                    {kirim ? rpSpasi(order.ongkir).toUpperCase() : "Gratis"}
                  </p>
                </div>
              </div>
            </div>

            <div className="w-full">
              <p className="w-fit rounded-t-md bg-primary p-0.5 px-2 text-center text-sm font-bold text-white">
                Total
              </p>

              <div className="rounded-tr-md rounded-b-md border-2 border-primary bg-white p-2">
                <p className="text-2xl text-right font-bold tracking-wide whitespace-nowrap text-primary">
                  {rpSpasi(order.total + (order.ongkir ?? 0)).toUpperCase()}
                </p>
              </div>
            </div>
          </div>
        </div>

        <div className="space-y-2 rounded-md border-2 border-primary bg-white p-4">
          <p className="text-xl font-bold text-primary">Simpan informasi ini</p>
          <p className="text-[15px] leading-normal text-slate-700">
            {kirim
              ? "Disarankan untuk screenshot atau menyimpan nomor pesanan ini di tempat yang aman agar mudah ditemukan saat melakukan konfirmasi atau mengecek status pengiriman."
              : "Disarankan untuk screenshot atau menyimpan nomor pesanan ini di tempat yang aman agar mudah ditemukan saat diperlukan."}
          </p>
        </div>

        <div className="flex flex-col items-stretch justify-center gap-4 sm:flex-row">
          {kirim && (
            <motion.a
              href={LINK_LACAK_PAKET}
              target="_blank"
              rel="noopener noreferrer"
              className="h-fit w-full"
              initial="rest"
              whileTap="tap"
              animate="rest"
            >
              <motion.div
                className="rounded-full border p-2.5 px-4"
                variants={{
                  rest: {
                    color: "#ffffff",
                    backgroundColor: "var(--color-side)",
                    borderColor: "var(--color-side)",
                  },
                  tap: {
                    color: "var(--color-side)",
                    backgroundColor: "#ffffff",
                  },
                }}
                transition={{
                  duration: 0,
                }}
              >
                <span className="flex items-center justify-center gap-2.5 text-lg font-bold">
                  <Ikon nama="package" className="size-5" />
                  Tempat melihat paket anda
                </span>
              </motion.div>
            </motion.a>
          )}
          <motion.button
            type="button"
            onClick={onBaru}
            className="h-fit w-full cursor-pointer"
            initial="rest"
            whileTap="tap"
            animate="rest"
          >
            <motion.div
              className="rounded-full border p-2.5 px-4"
              variants={{
                rest: {
                  color: "var(--color-side)",
                  backgroundColor: "#ffffff",
                  borderColor: "var(--color-side)",
                },
                tap: {
                  color: "#ffffff",
                  backgroundColor: "var(--color-side)",
                },
              }}
              transition={{
                duration: 0,
              }}
            >
              <span className="flex items-center justify-center gap-2.5 text-lg font-bold">
                <Ikon nama="plus" className="size-5" />
                Pesanan Baru
              </span>
            </motion.div>
          </motion.button>
        </div>
      </div>

      <div className="absolute w-full h-full bg-primary rounded-sm top-0 -translate-x-3 translate-y-3" />
    </div>
  );
}
