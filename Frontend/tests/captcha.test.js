import assert from "node:assert/strict";
import test from "node:test";
import { headerCaptcha, normalisasiJawabanCaptcha, pesanGalatCaptcha } from "../src/lib/captcha.js";

test("normalisasi jawaban hanya mengirim maksimal empat digit", () => {
  assert.equal(normalisasiJawabanCaptcha(" 1a2 3 4 5 "), "1234");
  assert.equal(normalisasiJawabanCaptcha(null), "");
});

test("header CAPTCHA menggunakan ID dan jawaban, bukan token lama", () => {
  assert.deepEqual(headerCaptcha({ id: "abc.def", jawaban: " 12 " }), {
    "X-Captcha-Id": "abc.def",
    "X-Captcha-Jawaban": "12",
  });
  assert.deepEqual(headerCaptcha({ id: "", jawaban: "12" }), {});
});

test("pesan galat CAPTCHA mempertahankan detail server dan fallback status", () => {
  assert.equal(pesanGalatCaptcha(400, "Soal sudah digunakan."), "Soal sudah digunakan.");
  assert.match(pesanGalatCaptcha(503), /sedang bermasalah/);
  assert.match(pesanGalatCaptcha(429), /Terlalu banyak/);
  assert.match(pesanGalatCaptcha(400), /tidak berhasil/);
});
