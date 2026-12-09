import test from "node:test";
import assert from "node:assert/strict";
import { bacaFilterHalaman, susunQuery } from "../src/admin/laporanUtil.js";

test("alamat tab Per bulan memulihkan tahun dan bulan secara persis", () => {
  const filter = bacaFilterHalaman(new URLSearchParams("tab=bulanan&tahun=2026&bulan=2026-11"));
  assert.equal(filter.tab, "bulanan");
  assert.equal(filter.tahun, "2026");
  assert.equal(filter.bulan, "2026-11");
  assert.equal(susunQuery(filter).toString(), "tab=bulanan&tahun=2026&bulan=2026-11");
});

test("mode analisis Per bulan disimpan dan dapat dipulihkan dari URL", () => {
  const filter = bacaFilterHalaman(new URLSearchParams("tab=bulanan&tahun=2026&bulan=2026-11&kembalikan_ke_asal=true"));
  assert.equal(filter.kembalikanKeAsal, true);
  assert.equal(susunQuery(filter).toString(), "tab=bulanan&tahun=2026&bulan=2026-11&kembalikan_ke_asal=true");
});

test("alamat tab Pembatalan bawaan tetap ringkas dan filter tanggal tetap tersimpan", () => {
  const dasar = bacaFilterHalaman(new URLSearchParams("tab=pembatalan"));
  assert.equal(susunQuery(dasar).toString(), "tab=pembatalan");
  const kustom = bacaFilterHalaman(new URLSearchParams("tab=pembatalan&periode=kustom&dari=2026-10-01&sampai=2026-10-31"));
  assert.equal(susunQuery(kustom).toString(), "tab=pembatalan&periode=kustom&dari=2026-10-01&sampai=2026-10-31");
});

test("kalender bawaan Per bulan menunggu tahun dan bulan dari server WIB", () => {
  const filter = bacaFilterHalaman(new URLSearchParams("tab=bulanan"));
  assert.equal(filter.tahun, "");
  assert.equal(filter.bulan, "");
  assert.equal(susunQuery(filter).toString(), "tab=bulanan");
});

test("bulan eksplisit tanpa tahun tetap memulihkan tahun dari URL bulan", () => {
  const filter = bacaFilterHalaman(new URLSearchParams("tab=bulanan&bulan=2026-11"));
  assert.equal(filter.tahun, "2026");
  assert.equal(filter.bulan, "2026-11");
  assert.equal(susunQuery(filter).toString(), "tab=bulanan&tahun=2026&bulan=2026-11");
});
