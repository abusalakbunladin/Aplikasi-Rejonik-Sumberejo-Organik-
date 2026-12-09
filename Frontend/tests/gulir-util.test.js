import test from "node:test";
import assert from "node:assert/strict";
import { buatPengelolaKunciGulir, pulihkanFokus } from "../src/admin/gulirUtil.js";

function elemenPalsu() {
  return {
    style: { overflow: "auto", overscrollBehavior: "auto" },
    isConnected: true,
    fokus: [],
    focus(options) { this.fokus.push(options); },
  };
}

test("pengunci gulir bertumpuk baru membuka gulir setelah kunci terakhir dilepas", () => {
  const manager = buatPengelolaKunciGulir();
  const target = elemenPalsu();
  const lepasPertama = manager.kunci(target);
  const lepasKedua = manager.kunci(target);

  assert.equal(manager.jumlah(target), 2);
  assert.equal(target.style.overflow, "hidden");
  assert.equal(target.style.overscrollBehavior, "contain");

  lepasPertama();
  assert.equal(manager.jumlah(target), 1);
  assert.equal(target.style.overflow, "hidden");

  lepasKedua();
  assert.equal(manager.jumlah(target), 0);
  assert.equal(target.style.overflow, "auto");
  assert.equal(target.style.overscrollBehavior, "auto");
});

test("melepas kunci dua kali tidak mengurangi penghitung dua kali", () => {
  const manager = buatPengelolaKunciGulir();
  const target = elemenPalsu();
  const lepas = manager.kunci(target);
  lepas();
  lepas();
  assert.equal(manager.jumlah(target), 0);
  assert.equal(target.style.overflow, "auto");
});

test("pemulihan fokus memakai preventScroll dan melewati elemen terlepas", () => {
  const target = elemenPalsu();
  assert.equal(pulihkanFokus(target), true);
  assert.deepEqual(target.fokus, [{ preventScroll: true }]);
  target.isConnected = false;
  assert.equal(pulihkanFokus(target), false);
});
