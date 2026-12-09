import assert from "node:assert/strict";
import test from "node:test";
import {
  KEY,
  KEY_TAB,
  KEY_TOKEN_TAB,
  bacaTersimpan,
  bacaTokenPesanan,
  hapusPesanan,
  idPesananValid,
  simpanPesanan,
  tautanPelacakan,
  tokenDariHash,
} from "../src/pages/pemesanan/util.js";

const TOKEN_12 = "12abcdef12abcdef12abcdef12abcdef";
const TOKEN_13 = "13abcdef13abcdef13abcdef13abcdef";

function buatStorage() {
  const data = new Map();
  return {
    getItem: (k) => data.get(k) ?? null,
    setItem: (k, v) => data.set(k, String(v)),
    removeItem: (k) => data.delete(k),
    snapshot: () => new Map(data),
    pulihkan: (isi) => {
      data.clear();
      for (const [k, v] of isi) data.set(k, v);
    },
  };
}

function pakaiStorage(t) {
  const localLama = globalThis.localStorage;
  const sessionLama = globalThis.sessionStorage;
  const lokal = buatStorage();
  const sesi = buatStorage();
  globalThis.localStorage = lokal;
  globalThis.sessionStorage = sesi;
  t.after(() => {
    if (localLama === undefined) delete globalThis.localStorage;
    else globalThis.localStorage = localLama;
    if (sessionLama === undefined) delete globalThis.sessionStorage;
    else globalThis.sessionStorage = sessionLama;
  });
  return { lokal, sesi, gantiSesi: (baru) => { globalThis.sessionStorage = baru; } };
}

test("validasi ID menerima bilangan positif dalam batas kolom orders.id", () => {
  assert.equal(idPesananValid("1"), true);
  assert.equal(idPesananValid("128"), true);
  assert.equal(idPesananValid(2147483647), true);
});

test("validasi ID menolak format yang tidak wajar tanpa konversi parsial", () => {
  for (const id of ["abc", "0", "-1", "99999999999", "1.5", "01", "", " 12 ", null, undefined]) {
    assert.equal(idPesananValid(id), false, `ID ${String(id)} seharusnya ditolak`);
  }
});

test("token hanya dibaca dari fragment #t= dengan format HMAC 32 heksadesimal", () => {
  assert.equal(tokenDariHash(`#t=${TOKEN_12}`), TOKEN_12);
  assert.equal(tokenDariHash(`#t=${TOKEN_12}&lain=abaikan`), TOKEN_12);
  assert.equal(tokenDariHash(`?t=${TOKEN_12}`), null);
  assert.equal(tokenDariHash("#t=token-rahasia"), null);
  assert.equal(tokenDariHash("#bagian-lain"), null);
});

test("tautan pelacakan menaruh token hanya pada fragment, bukan path atau query", () => {
  const tautan = tautanPelacakan(128, TOKEN_12, "https://rejonik.test/");
  const url = new URL(tautan);
  assert.equal(url.pathname, "/pesan/128");
  assert.equal(url.search, "");
  assert.equal(url.hash, `#t=${TOKEN_12}`);
  assert.equal(tautanPelacakan("abc", TOKEN_12, "https://rejonik.test"), null);
});

test("token tersimpan harus tetap berupa 32 karakter heksadesimal", (t) => {
  const { lokal, sesi } = pakaiStorage(t);
  simpanPesanan({ id: 12, token: "token-yang-rusak" });
  assert.equal(lokal.getItem(KEY), null);
  assert.equal(sesi.getItem(KEY_TAB), null);
  assert.equal(sesi.getItem(KEY_TOKEN_TAB), null);
  lokal.setItem(KEY, JSON.stringify({ id: 12, token: "token-yang-rusak" }));
  sesi.setItem(KEY_TAB, "12");
  sesi.setItem(KEY_TOKEN_TAB, JSON.stringify({ id: "12", token: "token-yang-rusak" }));
  assert.equal(bacaTokenPesanan(12), null);
});

test("token per tab tetap dapat dibaca saat localStorage dimenangkan pesanan dengan ID lebih besar", (t) => {
  const { lokal, sesi, gantiSesi } = pakaiStorage(t);
  simpanPesanan({ id: 12, token: TOKEN_12 });
  const sesiTabA = sesi.snapshot();

  const sesiTabB = buatStorage();
  gantiSesi(sesiTabB);
  simpanPesanan({ id: 13, token: TOKEN_13 });
  assert.equal(JSON.parse(lokal.getItem(KEY)).id, 13);

  gantiSesi(sesi);
  sesi.pulihkan(sesiTabA);
  assert.equal(bacaTokenPesanan(12), TOKEN_12);
  assert.equal(JSON.parse(lokal.getItem(KEY)).id, 13);

  gantiSesi(sesiTabB);
  assert.equal(bacaTokenPesanan(13), TOKEN_13);
  assert.equal(bacaTokenPesanan(12), null);
});

test("/pesan hanya memulihkan catatan yang belum selesai", (t) => {
  pakaiStorage(t);
  simpanPesanan({ id: 12, token: TOKEN_12 });
  assert.deepEqual(bacaTersimpan(), { id: 12, token: TOKEN_12 });

  simpanPesanan({ id: 12, token: TOKEN_12, akhir: true });
  assert.equal(bacaTersimpan(), null);
});

test("menghapus tab lama tidak menghapus catatan localStorage milik ID lebih besar", (t) => {
  const { lokal, sesi, gantiSesi } = pakaiStorage(t);
  simpanPesanan({ id: 12, token: TOKEN_12 });
  const sesiTabA = sesi.snapshot();
  gantiSesi(buatStorage());
  simpanPesanan({ id: 13, token: TOKEN_13 });
  gantiSesi(sesi);
  sesi.pulihkan(sesiTabA);

  hapusPesanan(12);
  assert.equal(sesi.getItem(KEY_TAB), null);
  assert.equal(sesi.getItem(KEY_TOKEN_TAB), null);
  assert.equal(JSON.parse(lokal.getItem(KEY)).id, 13);
});
