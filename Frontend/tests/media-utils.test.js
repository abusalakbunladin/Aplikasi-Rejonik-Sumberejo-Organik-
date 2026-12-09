import test from "node:test";
import assert from "node:assert/strict";
import { filterUrutMedia, formatUkuranMedia, jenisMedia } from "../src/admin/components/mediaUtils.js";

const media = [
  { id: 1, nama_asli: "Beras.webp", mime: "image/webp", ukuran_byte: 2048, tanggal: "2026-01-01", jumlah_dipakai: 2, alt_text: "Beras putih" },
  { id: 2, nama_asli: "logo.svg", mime: "image/svg+xml", ukuran_byte: 500, tanggal: "2026-02-01", jumlah_dipakai: 0, alt_text: "Logo" },
  { id: 3, nama_asli: "Produk.png", mime: "image/png", ukuran_byte: 4000, tanggal: "2026-03-01", jumlah_dipakai: 0, alt_text: "Kemasan" },
];

test("jenisMedia mengenali SVG, PNG, dan WebP", () => {
  assert.equal(jenisMedia(media[0]), "WebP");
  assert.equal(jenisMedia(media[1]), "SVG");
  assert.equal(jenisMedia(media[2]), "PNG");
});

test("formatUkuranMedia memformat byte, KB, dan MB", () => {
  assert.equal(formatUkuranMedia(500), "500 B");
  assert.equal(formatUkuranMedia(2048), "2 KB");
  assert.equal(formatUkuranMedia(2 * 1024 * 1024), "2.0 MB");
});

test("filter mencari nama/alt, menyaring jenis dan media belum dipakai", () => {
  assert.deepEqual(filterUrutMedia(media, { pencarian: "putih" }).map((item) => item.id), [1]);
  assert.deepEqual(filterUrutMedia(media, { jenis: "SVG" }).map((item) => item.id), [2]);
  assert.deepEqual(filterUrutMedia(media, { belumDipakai: true }).map((item) => item.id).sort(), [2, 3]);
});

test("urutan nama dan ukuran bekerja", () => {
  assert.deepEqual(filterUrutMedia(media, { urutan: "nama" }).map((item) => item.nama_asli), ["Beras.webp", "logo.svg", "Produk.png"]);
  assert.deepEqual(filterUrutMedia(media, { urutan: "ukuran" }).map((item) => item.id), [3, 1, 2]);
});
