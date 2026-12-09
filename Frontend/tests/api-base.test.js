import test from "node:test";
import assert from "node:assert/strict";
import { normalisasiUrlMedia } from "../src/lib/apiBase.js";

test("URL unggahan backend dengan prefix /api tetap memakai prefix saat API beda origin", () => {
  assert.equal(
    normalisasiUrlMedia("/api/uploads/beras.webp", "https://api.rejonik.test/api"),
    "https://api.rejonik.test/api/uploads/beras.webp",
  );
});

test("alamat relatif uploads diarahkan ke bawah prefix API, bukan akar host", () => {
  assert.equal(
    normalisasiUrlMedia("uploads/beras.webp", "https://api.rejonik.test/api"),
    "https://api.rejonik.test/api/uploads/beras.webp",
  );
  assert.equal(normalisasiUrlMedia("uploads/beras.webp", "/api"), "/api/uploads/beras.webp");
});

test("URL absolut CDN, protocol-relative, data, dan blob tidak diubah", () => {
  assert.equal(normalisasiUrlMedia("https://cdn.rejonik.test/beras.webp", "/api"), "https://cdn.rejonik.test/beras.webp");
  assert.equal(normalisasiUrlMedia("//cdn.rejonik.test/beras.webp", "/api"), "//cdn.rejonik.test/beras.webp");
  assert.equal(normalisasiUrlMedia("data:image/png;base64,AA==", "/api"), "data:image/png;base64,AA==");
  assert.equal(normalisasiUrlMedia("blob:https://site.test/id", "/api"), "blob:https://site.test/id");
});

test("path akar tetap dihormati, nilai kosong menghasilkan null", () => {
  assert.equal(normalisasiUrlMedia("/uploads/old.webp", "/api"), "/uploads/old.webp");
  assert.equal(normalisasiUrlMedia("   ", "/api"), null);
  assert.equal(normalisasiUrlMedia(null, "/api"), null);
});
