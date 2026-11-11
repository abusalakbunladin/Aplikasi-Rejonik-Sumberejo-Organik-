import json
from functools import lru_cache
from pathlib import Path

BERKAS_JSON = Path(__file__).with_name("konten_bawaan.json")


@lru_cache(maxsize=1)
def muat() -> dict:
    with open(BERKAS_JSON, encoding="utf-8") as f:
        return json.load(f)


def daftar_halaman() -> list[dict]:
    return muat()["halaman"]


def daftar_bagian() -> list[dict]:
    return muat()["bagian"]


@lru_cache(maxsize=1)
def _indeks() -> dict[tuple[str, str], dict]:
    return {(b["halaman"], b["nama"]): b for b in daftar_bagian()}


def cari_bagian(halaman: str, nama: str) -> dict | None:
    return _indeks().get((halaman, nama))


def kunci_data_sah(bagian: dict) -> set[str]:
    return {k["nama"].split(".", 1)[1] for k in bagian["kolom"] if k["nama"].startswith("data.")}


def kolom_dipakai(bagian: dict) -> set[str]:
    return {k["nama"] for k in bagian["kolom"]}


def maks_item(bagian: dict) -> int | None:
    return None if bagian["daftar"] else len(bagian["item"])


def skema_publik() -> dict:
    bagian = []
    for b in daftar_bagian():
        salinan = {k: v for k, v in b.items() if k != "item"}
        salinan["jumlah_bawaan"] = len(b["item"])
        salinan["maks"] = maks_item(b)
        bagian.append(salinan)
    return {"halaman": daftar_halaman(), "bagian": bagian}


def katalog_bawaan() -> dict | None:
    return muat().get("katalog")
