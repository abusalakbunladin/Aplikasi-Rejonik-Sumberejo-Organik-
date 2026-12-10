import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const AKAR = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
const baca = (jalur) => readFileSync(resolve(AKAR, jalur), "utf8");

test("versi backend, frontend, README, dan CHANGELOG tetap seragam", () => {
  const versiFrontend = JSON.parse(baca("Frontend/package.json")).version;
  const lock = JSON.parse(baca("Frontend/package-lock.json"));
  const versiLock = lock.version;
  const versiLockPaket = lock.packages[""].version;
  const versiBackend = baca("backend/app/__init__.py").match(/__version__\s*=\s*["']([^"']+)["']/)?.[1];
  const versiReadme = baca("README.md").match(/Rilis aplikasi terpadu:\s*\*\*(\d+\.\d+\.\d+)\*\*/)?.[1];
  const changelog = baca("CHANGELOG.md");
  const versiBackendChangelog = changelog.match(/\*\*Versi backend\*\* \| \*\*(\d+\.\d+\.\d+)\*\*/)?.[1];
  const versiFrontendChangelog = changelog.match(/\*\*Versi frontend\*\* \| \*\*(\d+\.\d+\.\d+)\*\*/)?.[1];

  assert.ok(versiBackend, "versi backend harus dapat dibaca dari kode");
  assert.ok(versiReadme, "versi rilis harus tercantum di README");
  assert.ok(versiBackendChangelog, "versi backend harus tercantum di CHANGELOG");
  assert.ok(versiFrontendChangelog, "versi frontend harus tercantum di CHANGELOG");

  const semuaVersi = [
    versiFrontend,
    versiLock,
    versiLockPaket,
    versiBackend,
    versiReadme,
    versiBackendChangelog,
    versiFrontendChangelog,
  ];
  assert.deepEqual([...new Set(semuaVersi)], ["1.2.10"]);
});
