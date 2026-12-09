import test from "node:test";
import assert from "node:assert/strict";
import { formatUkuranMedia, jenisDokumen } from "../src/admin/components/mediaUtils.js";
import { pilihanUnduhanSertifikat, labelJenisDokumen } from "../src/lib/dokumen.js";

test("jenis dokumen berdasarkan MIME", () => {
  assert.equal(jenisDokumen("application/pdf"), "PDF");
  assert.equal(jenisDokumen("image/png"), "PNG");
  assert.equal(jenisDokumen("image/jpeg"), "JPG");
  assert.equal(jenisDokumen("image/webp"), "WebP");
});

test("format ukuran file dokumen", () => {
  assert.equal(formatUkuranMedia(0), "0 B");
  assert.equal(formatUkuranMedia(2048), "2 KB");
  assert.equal(formatUkuranMedia(1258291), "1.2 MB");
});

test("tautan dokumen unggahan mengutamakan file baru", () => {
  assert.deepEqual(pilihanUnduhanSertifikat({ dokumen_url: "/api/dokumen/7/unduh", data: { unduh_url: "https://lama.test/a.pdf" } }), {
    downloadUrl: "/api/dokumen/7/unduh", downloadLegacy: false,
  });
});

test("tautan lama tetap menjadi cadangan bila dokumen baru kosong", () => {
  assert.deepEqual(pilihanUnduhanSertifikat({ dokumen_url: null, data: { unduh_url: "https://lama.test/a.pdf" } }), {
    downloadUrl: "https://lama.test/a.pdf", downloadLegacy: true,
  });
  assert.deepEqual(pilihanUnduhanSertifikat({ data: {} }), { downloadUrl: null, downloadLegacy: false });
});

test("label dokumen mengikuti tipe yang ditampilkan", () => {
  assert.equal(labelJenisDokumen("image/jpeg"), "JPG");
  assert.equal(labelJenisDokumen("application/pdf"), "PDF");
});
