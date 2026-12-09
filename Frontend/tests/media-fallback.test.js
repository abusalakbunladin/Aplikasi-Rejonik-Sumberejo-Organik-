import test from "node:test";
import assert from "node:assert/strict";
import { daftarSumberGambar, sumberGambarPadaTahap } from "../src/lib/mediaFallback.js";

test("daftar sumber mengabaikan nilai kosong dan tipe yang bukan string", () => {
  assert.deepEqual(daftarSumberGambar(null, undefined, "", "   ", 12, "utama.jpg"), ["utama.jpg"]);
});

test("daftar sumber memangkas spasi dan menghapus URL duplikat", () => {
  assert.deepEqual(daftarSumberGambar(" utama.jpg ", "cadangan.jpg", "utama.jpg"), ["utama.jpg", "cadangan.jpg"]);
});

test("tahap gambar memilih sumber utama kemudian foto cadangan", () => {
  const sumber = daftarSumberGambar("utama.jpg", "cadangan.jpg");
  assert.equal(sumberGambarPadaTahap(sumber, 0), "utama.jpg");
  assert.equal(sumberGambarPadaTahap(sumber, 1), "cadangan.jpg");
});

test("tahap setelah semua sumber gagal menghasilkan null untuk placeholder", () => {
  const sumber = daftarSumberGambar("utama.jpg", "cadangan.jpg");
  assert.equal(sumberGambarPadaTahap(sumber, 2), null);
  assert.equal(sumberGambarPadaTahap([], 0), null);
});

test("indeks tahap tidak valid tidak menghasilkan sumber gambar", () => {
  assert.equal(sumberGambarPadaTahap(["utama.jpg"], -1), null);
  assert.equal(sumberGambarPadaTahap(["utama.jpg"], 0.5), null);
  assert.equal(sumberGambarPadaTahap(null, 0), null);
});
