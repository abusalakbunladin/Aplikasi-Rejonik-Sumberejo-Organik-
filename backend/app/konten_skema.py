"""Daftar bagian konten situs yang sah beserta isi bawaannya.

Sumber datanya satu: konten_bawaan.json. File itu memuat, untuk tiap bagian halaman publik:
  - label & petunjuk (ditampilkan di panel admin),
  - kolom apa saja yang dipakai (judul, subjudul, deskripsi, gambar, gambar2, atau data.<nama>),
  - apakah bagian itu berupa daftar yang boleh ditambah/dikurangi (daftar=true) atau tetap (daftar=false),
  - isi awalnya (dipakai app/seed.py saat pertama kali dijalankan).
"""
import json
from functools import lru_cache
from pathlib import Path

BERKAS_JSON = Path(__file__).with_name("konten_bawaan.json")

BATAS_DESKRIPSI = {
    ("home", "hero", "deskripsi"): 180,
    ("home", "keunggulan", "deskripsi"): 150,
    ("home", "tentang", "deskripsi"): 800,
    ("home", "sertifikasi", "deskripsi"): 80,
    ("home", "ulasan", "deskripsi"): 100,
    ("produk", "hero", "deskripsi"): 180,
    ("produk", "panduan_kepala", "deskripsi"): 150,
    ("produk", "panduan", "deskripsi"): 180,
    ("produk", "katalog", "deskripsi"): 150,
    ("produk", "nutrisi_kepala", "deskripsi"): 150,
    ("produk", "nutrisi", "data.manfaat"): 180,
    ("keunggulan", "kepala", "deskripsi"): 150,
    ("keunggulan", "keunggulan", "deskripsi"): 180,
    ("sertifikasi", "hero", "deskripsi"): 180,
    ("sertifikasi", "pengantar", "deskripsi"): 150,
    ("sertifikasi", "alur_kepala", "deskripsi"): 150,
    ("sertifikasi", "alur", "deskripsi"): 180,
    ("sertifikasi", "alasan_kepala", "deskripsi"): 150,
    ("sertifikasi", "alasan", "deskripsi"): 180,
    ("sertifikasi", "daftar_kepala", "deskripsi"): 150,
    ("sertifikasi", "sertifikat", "deskripsi"): 80,
    ("tentang", "hero", "deskripsi"): 180,
    ("tentang", "nilai", "deskripsi"): 150,
    ("tentang", "nilai_poin", "deskripsi"): 180,
    ("tentang", "kisah", "deskripsi"): 1200,
    ("tentang", "kisah", "data.paragraf2"): 1200,
    ("tentang", "komitmen", "deskripsi"): 180,
    ("kontak", "hero", "deskripsi"): 180,
    ("kontak", "pengantar", "deskripsi"): 150,
    ("kontak", "formulir", "deskripsi"): 180,
    ("kontak", "formulir", "data.pesan_sukses"): 150,
    ("kontak", "info", "deskripsi"): 200,
    ("kontak", "bantuan", "deskripsi"): 200,
    ("faq", "pemesanan", "deskripsi"): 800,
    ("faq", "produk", "deskripsi"): 800,
    ("faq", "umum", "deskripsi"): 800,
    ("faq", "bantuan", "deskripsi"): 180,
    ("umum", "kontak", "data.alamat"): 250,
    ("umum", "ajakan_pesan", "deskripsi"): 150,
    ("umum", "ajakan_pesan", "data.kalimat2"): 150,
}

BATAS_DATA_TEKS = {
    "tombol": 40,
    "tombol_pesan": 40,
    "tombol_kirim": 40,
    "tombol_detail": 40,
    "tombol_unduh": 40,
    "tombol_kontak": 40,
    "tombol_wa": 40,
    "tombol_wa_pendek": 30,
    "tombol_situs": 40,
    "tombol_toko": 40,
    "tombol_admin": 40,
    "tombol_faq": 40,
    "tombol_faq_pendek": 30,
    "tombol_bantuan": 40,
    "tombol_bantuan_pendek": 30,
    "label_nama": 50,
    "label_kontak": 50,
    "label_subjek": 50,
    "label_pesan": 50,
    "label_alamat": 50,
    "label_jam": 50,
    "label_nomor": 50,
    "label_lembaga": 50,
    "label_status": 50,
    "label_berlaku": 50,
    "label_kategori": 50,
    "label_telepon": 50,
    "label_email": 50,
    "label_lokasi": 50,
    "kolom_varian": 40,
    "kolom_kalori": 40,
    "kolom_serat": 40,
    "kolom_gi": 40,
    "kolom_saran": 40,
    "kolom_manfaat": 40,
    "no_sertifikat": 70,
    "lembaga": 70,
    "status": 30,
    "berlaku_hingga": 30,
    "kategori": 60,
    "alamat": 250,
    "nama_toko": 100,
    "patokan": 160,
    "koordinat": 50,
    "telepon": 25,
    "whatsapp": 25,
    "email": 250,
    "jam_operasional": 120,
    "jam_ambil": 120,
    "paragraf2": 250,
    "pesan_sukses": 150,
    "judul_baris2": 60,
    "judul_pencapaian": 60,
    "lencana": 50,
    "tersedia": 40,
    "terbatas": 40,
    "habis": 40,
    "kosong": 60,
    "judul_tautan": 100,
    "sorotan": 80,
    "awal": 100,
    "akhir": 100,
    "tanda": 40,
}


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
    """Nama kolom `data` yang boleh diisi untuk bagian ini (dari kolom bernama 'data.xxx')."""
    return {k["nama"].split(".", 1)[1] for k in bagian["kolom"] if k["nama"].startswith("data.")}


def kolom_dipakai(bagian: dict) -> set[str]:
    return {k["nama"] for k in bagian["kolom"]}


def maks_item(bagian: dict) -> int | None:
    """Batas maksimum item, bila bagian tetap atau daftar punya batas khusus."""
    return bagian.get("maks_item") if bagian["daftar"] else len(bagian["item"])


def maks_panjang_kolom(bagian: dict, kolom: dict) -> int | None:
    """Batas teks editor yang sama dipakai UI dan validasi simpan backend."""
    jenis = kolom.get("jenis")
    if jenis not in {"teks", "teks_panjang", "url"}:
        return None

    nama = kolom["nama"]
    halaman = bagian["halaman"]
    bagian_nama = bagian["nama"]
    if jenis == "url":
        return 250
    if nama == "judul" and (halaman, bagian_nama) == ("home", "ulasan"):
        return 35
    if nama == "judul" and (halaman, bagian_nama) == ("sertifikasi", "sertifikat"):
        return 40
    if nama == "subjudul" and (halaman, bagian_nama) == ("home", "ulasan"):
        return 20
    if nama in {"judul", "data.judul"}:
        return 60
    if nama in {"subjudul", "data.subjudul"}:
        return 45
    if jenis == "teks_panjang":
        batas = BATAS_DESKRIPSI.get((halaman, bagian_nama, nama))
        if batas is not None:
            return batas
        if nama.startswith("data."):
            return BATAS_DATA_TEKS.get(nama.split(".", 1)[1], 250)
        return 250

    if nama.startswith("data."):
        kunci = nama.split(".", 1)[1]
        if kunci.startswith(("tombol_", "label_", "kolom_")):
            return BATAS_DATA_TEKS.get(kunci, 60)
        return BATAS_DATA_TEKS.get(kunci, 120)
    return 80


def skema_publik() -> dict:
    """Bentuk untuk panel admin: semua bagian tanpa isi bawaannya."""
    bagian = []
    for b in daftar_bagian():
        salinan = {k: v for k, v in b.items() if k != "item"}
        salinan["kolom"] = [
            {**kolom, "maks_panjang": maks_panjang_kolom(b, kolom)}
            for kolom in b["kolom"]
        ]
        salinan["jumlah_bawaan"] = len(b["item"])
        salinan["maks"] = maks_item(b)
        bagian.append(salinan)
    return {"halaman": daftar_halaman(), "bagian": bagian}


def katalog_bawaan() -> dict | None:
    return muat().get("katalog")
