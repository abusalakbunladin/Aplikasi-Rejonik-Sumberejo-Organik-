import test from "node:test";
import assert from "node:assert/strict";
import { adaTokenPesananLokal, labelTahapPesanan } from "../src/pages/pemesanan/util.js";

test("label tahap mengikuti istilah backend dan tahap tak dikenal apa adanya", () => {
  assert.deepEqual(
    ["menunggu_alamat", "menunggu_pembayaran", "dikonfirmasi", "ditolak", "dibatalkan", "kedaluwarsa"].map(labelTahapPesanan),
    ["Menunggu Konfirmasi", "Menunggu Pembayaran", "Dikonfirmasi", "Ditolak", "Dibatalkan", "Kedaluwarsa"],
  );
  assert.equal(labelTahapPesanan("tahap_baru"), "tahap_baru");
});

function storagePalsu() {
  const data = new Map();
  return {
    getItem: (k) => data.has(k) ? data.get(k) : null,
    setItem: (k, v) => data.set(k, String(v)),
    removeItem: (k) => data.delete(k),
    keys: () => [...data.keys()],
  };
}

test("pemeriksaan token pesanan hanya membaca storage dan tidak menyalin ID ke sessionStorage", () => {
  const deskriptorLokal = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
  const deskriptorSesi = Object.getOwnPropertyDescriptor(globalThis, "sessionStorage");
  const lokal = storagePalsu();
  const sesi = storagePalsu();
  Object.defineProperty(globalThis, "localStorage", { configurable: true, value: lokal });
  Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: sesi });
  try {
    lokal.setItem("rejonik_pesanan", JSON.stringify({ id: 128, token: "a".repeat(32) }));
    assert.equal(adaTokenPesananLokal(128), true);
    assert.equal(adaTokenPesananLokal(129), false);
    assert.deepEqual(sesi.keys(), []);

    sesi.setItem("rejonik_pesanan_tab", "129");
    sesi.setItem("rejonik_pesanan_tab_token", JSON.stringify({ id: "129", token: "b".repeat(32) }));
    assert.equal(adaTokenPesananLokal(129), true);
    assert.deepEqual(lokal.keys(), ["rejonik_pesanan"]);
  } finally {
    if (deskriptorLokal) Object.defineProperty(globalThis, "localStorage", deskriptorLokal);
    else delete globalThis.localStorage;
    if (deskriptorSesi) Object.defineProperty(globalThis, "sessionStorage", deskriptorSesi);
    else delete globalThis.sessionStorage;
  }
});
