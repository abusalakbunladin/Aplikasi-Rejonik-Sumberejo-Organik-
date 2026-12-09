import { useState } from "react";
import { motion } from "motion/react";
import { nomorPesanan, tautanPelacakan } from "./util.js";

async function salinTeks(teks) {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(teks);
    return;
  }

  const bidang = document.createElement("textarea");
  bidang.value = teks;
  bidang.setAttribute("readonly", "");
  bidang.style.position = "fixed";
  bidang.style.opacity = "0";
  document.body.appendChild(bidang);
  bidang.select();
  const berhasil = document.execCommand("copy");
  bidang.remove();
  if (!berhasil) throw new Error("Fitur salin tidak tersedia di peramban ini.");
}

// Nomor pesanan memakai ID asli dari orders.id. Token hanya dibagikan lewat fragment URL.
export default function HeaderNomorPesanan({ id, token }) {
  const [pesanSalin, setPesanSalin] = useState("");
  const tautan = tautanPelacakan(id, token, window.location.origin);

  const salin = async (teks, label) => {
    try {
      await salinTeks(teks);
      setPesanSalin(`${label} berhasil disalin.`);
    } catch {
      setPesanSalin(`Tidak dapat menyalin ${label.toLowerCase()}.`);
    }
  };

  return (
    <section className="relative h-fit w-full">
      <div
        aria-label="Informasi nomor pesanan"
        className="relative z-1 rounded-sm border-2 border-accentThrd bg-tertiary p-4 select-none"
      >
        <div className="flex flex-col space-y-5">
          <p className="w-fit rounded-lg bg-primary p-2 px-4 text-xl font-bold text-white">
            Nomor Pesanan{" "}
            <span className="whitespace-nowrap">{nomorPesanan(id)}</span>
          </p>

          <div className="flex w-full flex-col items-center justify-center gap-5 xl:flex-row">
            <div className="flex w-full flex-col items-center justify-center gap-2 xl:w-1/2 xl:flex-row">
              <motion.button
                type="button"
                onClick={() => salin(nomorPesanan(id), "Nomor pesanan")}
                className="h-fit w-full cursor-pointer"
                initial="rest"
                whileTap="tap"
                animate="rest"
              >
                <motion.div
                  className="rounded-full border border-side p-2 px-4"
                  variants={{
                    rest: {
                      backgroundColor: "var(--color-side)",
                      color: "#ffffff",
                    },
                    tap: {
                      backgroundColor: "#ffffff",
                      color: "var(--color-side)",
                    },
                  }}
                  transition={{
                    duration: 0,
                  }}
                >
                  <span className="font-bold">Salin nomor</span>
                </motion.div>
              </motion.button>
              {tautan && (
                <motion.button
                  type="button"
                  onClick={() => salin(tautan, "Tautan pelacakan")}
                  className="h-fit w-full cursor-pointer"
                  initial="rest"
                  whileTap="tap"
                  animate="rest"
                >
                  <motion.div
                    className="rounded-full border border-side p-2 px-4"
                    variants={{
                      rest: {
                        backgroundColor: "var(--color-side)",
                        color: "#ffffff",
                      },
                      tap: {
                        backgroundColor: "#ffffff",
                        color: "var(--color-side)",
                      },
                    }}
                    transition={{
                      duration: 0,
                    }}
                  >
                    <span className="font-bold">Salin tautan pelacakan</span>
                  </motion.div>
                </motion.button>
              )}
            </div>

            <p className="rounded-md border-2 border-primary bg-white p-1 px-3 text-center text-sm leading-5 text-accentThrd sm:order-3 xl:w-1/2 xl:text-left">
              <span className="font-bold">Peringatan:</span> siapa pun yang
              memegang tautan pelacakan dapat melihat nama, nomor HP, dan alamat
              pesanan.
            </p>
          </div>

          {pesanSalin && (
            <p
              role="status"
              aria-live="polite"
              className="mx-auto w-fit rounded-full border-2 border-side bg-white p-1 px-4 text-center text-xs font-semibold text-side"
            >
              {pesanSalin}
            </p>
          )}
        </div>
      </div>

      <div className="absolute top-0 h-full w-full -translate-x-3 translate-y-3 rounded-sm bg-primary" />
    </section>
  );
}
