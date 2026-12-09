"""Regresi dokumentasi: kedua tahap pesanan memiliki batas kedaluwarsa terpisah."""
from pathlib import Path
import unittest

PROJECT = Path(__file__).resolve().parents[3]


class TesDokumentasiKedaluwarsa(unittest.TestCase):
    def test_panduan_stok_tertahan_menyebut_batas_kedua_tahap(self):
        panduan = (PROJECT / "docs" / "PANDUAN.md").read_text(encoding="utf-8")
        baris = next((baris for baris in panduan.splitlines() if "| **Tertahan** |" in baris), "")
        self.assertIn("ORDER_KEDALUWARSA_JAM", baris)
        self.assertIn("ORDER_KEDALUWARSA_PEMBAYARAN_JAM", baris)
        self.assertNotIn("tidak** kedaluwarsa otomatis", baris)

    def test_panduan_timer_menjelaskan_gagal_per_pesanan_dicoba_ulang(self):
        panduan = (PROJECT / "docs" / "PANDUAN.md").read_text(encoding="utf-8")
        self.assertIn("kegagalan pada satu pesanan di tahap pembayaran dicatat dan dicoba lagi", panduan)


if __name__ == "__main__":
    unittest.main()
