import test from "node:test";
import assert from "node:assert/strict";
import { mulaiPollingTerlihat } from "../src/lib/polling.js";

function lingkunganPolling(awal = "visible") {
  const pendengar = new Map();
  const timer = new Map();
  let id = 0;
  const dokumen = {
    visibilityState: awal,
    addEventListener(nama, fungsi) { pendengar.set(nama, fungsi); },
    removeEventListener(nama, fungsi) {
      if (pendengar.get(nama) === fungsi) pendengar.delete(nama);
    },
    ubahVisibilitas(nilai) {
      this.visibilityState = nilai;
      pendengar.get("visibilitychange")?.();
    },
  };
  const jadwal = {
    setInterval(fungsi, ms) { id += 1; timer.set(id, { fungsi, ms }); return id; },
    clearInterval(kunci) { timer.delete(kunci); },
    panggilSemua() {
      return Promise.all([...timer.values()].map(({ fungsi }) => fungsi()));
    },
    async jalankanSemua() {
      await this.panggilSemua();
    },
    jumlahTimer() { return timer.size; },
  };
  return { dokumen, jadwal, jumlahPendengar: () => pendengar.size };
}

test("polling langsung berjalan pada tab terlihat dan menjadwalkan satu timer", async () => {
  const env = lingkunganPolling();
  let jumlah = 0;
  const stop = mulaiPollingTerlihat(() => { jumlah += 1; }, 15000, env);
  await Promise.resolve();
  assert.equal(jumlah, 1);
  assert.equal(env.jadwal.jumlahTimer(), 1);
  stop();
});

test("polling tidak berjalan atau membuat timer saat tab tersembunyi", async () => {
  const env = lingkunganPolling("hidden");
  let jumlah = 0;
  const stop = mulaiPollingTerlihat(() => { jumlah += 1; }, 15000, env);
  await env.jadwal.jalankanSemua();
  assert.equal(jumlah, 0);
  assert.equal(env.jadwal.jumlahTimer(), 0);
  env.dokumen.ubahVisibilitas("visible");
  await Promise.resolve();
  assert.equal(jumlah, 1);
  assert.equal(env.jadwal.jumlahTimer(), 1);
  stop();
});

test("request yang belum selesai tidak ditumpuk oleh tick timer", async () => {
  const env = lingkunganPolling();
  let selesai;
  let jumlah = 0;
  const stop = mulaiPollingTerlihat(() => {
    jumlah += 1;
    return new Promise((resolve) => { selesai = resolve; });
  }, 1000, env);
  await Promise.resolve();
  const tickSedang = env.jadwal.panggilSemua();
  await Promise.resolve();
  assert.equal(jumlah, 1);
  selesai();
  await tickSedang;
  const tickBerikutnya = env.jadwal.panggilSemua();
  await Promise.resolve();
  assert.equal(jumlah, 2);
  selesai();
  await tickBerikutnya;
  stop();
});

test("cleanup melepas listener dan timer serta mencegah polling berikutnya", async () => {
  const env = lingkunganPolling();
  let jumlah = 0;
  const stop = mulaiPollingTerlihat(() => { jumlah += 1; }, 1000, env);
  await Promise.resolve();
  stop();
  env.dokumen.ubahVisibilitas("hidden");
  env.dokumen.ubahVisibilitas("visible");
  await env.jadwal.jalankanSemua();
  assert.equal(jumlah, 1);
  assert.equal(env.jadwal.jumlahTimer(), 0);
  assert.equal(env.jumlahPendengar(), 0);
});

test("interval tidak valid ditolak", () => {
  const env = lingkunganPolling();
  assert.throws(() => mulaiPollingTerlihat(() => {}, 0, env), RangeError);
});

test("opsi tanpa pemeriksaan awal tetap menjadwalkan polling berkala", async () => {
  const env = lingkunganPolling();
  let jumlah = 0;
  const stop = mulaiPollingTerlihat(() => { jumlah += 1; }, 60000, { ...env, jalankanSaatMulai: false });
  await Promise.resolve();
  assert.equal(jumlah, 0);
  assert.equal(env.jadwal.jumlahTimer(), 1);
  await env.jadwal.jalankanSemua();
  assert.equal(jumlah, 1);
  stop();
});
