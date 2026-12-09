import test from "node:test";
import assert from "node:assert/strict";
import { gulirKeElemenJikaPerlu, gulirKeAtas, terlihatDiLayar } from "../src/lib/gulir.js";

function lingkungan({ reduced = false, tinggi = 800, headerBawah = 72 } = {}) {
  const sebelumnya = { window: globalThis.window, document: globalThis.document };
  const panggilan = [];
  globalThis.window = {
    innerHeight: tinggi,
    scrollTo: (opsi) => panggilan.push(opsi),
    matchMedia: () => ({ matches: reduced }),
  };
  globalThis.document = {
    querySelector: () => ({ getBoundingClientRect: () => ({ bottom: headerBawah }) }),
  };
  return {
    panggilan,
    pulihkan() {
      if (sebelumnya.window === undefined) delete globalThis.window;
      else globalThis.window = sebelumnya.window;
      if (sebelumnya.document === undefined) delete globalThis.document;
      else globalThis.document = sebelumnya.document;
    },
  };
}

function elemen(rect) {
  const panggilan = [];
  return {
    panggilan,
    getClientRects: () => [rect],
    getBoundingClientRect: () => rect,
    scrollIntoView: (opsi) => panggilan.push(opsi),
  };
}

test("target yang sudah terlihat di bawah header tidak menggulir halaman", () => {
  const env = lingkungan({ headerBawah: 70 });
  try {
    const target = elemen({ top: 100, bottom: 180 });
    assert.equal(terlihatDiLayar(target, { insetAtas: 78 }), true);
    assert.equal(gulirKeElemenJikaPerlu(target), false);
    assert.equal(target.panggilan.length, 0);
  } finally {
    env.pulihkan();
  }
});

test("target di balik header digulir dengan perilaku otomatis saat reduced motion", () => {
  const env = lingkungan({ reduced: true, headerBawah: 100 });
  try {
    const target = elemen({ top: 30, bottom: 90 });
    assert.equal(gulirKeElemenJikaPerlu(target), true);
    assert.deepEqual(target.panggilan, [{ block: "start", behavior: "auto" }]);
  } finally {
    env.pulihkan();
  }
});

test("gulir ke atas menghormati prefers-reduced-motion", () => {
  const env = lingkungan({ reduced: true });
  try {
    gulirKeAtas("smooth");
    assert.deepEqual(env.panggilan, [{ top: 0, behavior: "auto" }]);
  } finally {
    env.pulihkan();
  }
});
