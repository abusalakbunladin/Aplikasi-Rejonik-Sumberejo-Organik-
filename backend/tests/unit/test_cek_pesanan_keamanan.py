"""Tes murni pembatas percobaan pencarian riwayat pesanan per nomor telepon (tanpa MySQL)."""
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from starlette.requests import Request

from app.rate_limit import BatasGagalTelepon, BatasPermintaan


class UjiBatasPercobaanTelepon(unittest.TestCase):
    def test_nomor_mentah_tidak_disimpan_dan_5_kegagalan_mengunci(self):
        with patch.dict("os.environ", {"RATE_LIMIT_AKTIF": "true", "SECRET_KEY": "rahasia-uji"}):
            batas = BatasGagalTelepon(maks=5, detik=900)
            telepon = "81234567890"
            hasil = [batas.gagal(telepon) for _ in range(5)]
            self.assertTrue(all(x is None for x in hasil[:4]))
            self.assertIsNotNone(hasil[4])
            self.assertEqual(len(batas._catatan), 1)
            kunci = next(iter(batas._catatan))
            self.assertNotIn(telepon, kunci)
            self.assertIsNotNone(batas.periksa(telepon))
            batas.berhasil(telepon)
            self.assertIsNone(batas.periksa(telepon))

    def test_lima_kegagalan_kedaluwarsa_setelah_15_menit(self):
        with patch.dict("os.environ", {"RATE_LIMIT_AKTIF": "true", "SECRET_KEY": "rahasia-uji"}), patch(
            "app.rate_limit.time.monotonic", side_effect=[0, 0, 0, 0, 0, 899, 901]
        ):
            batas = BatasGagalTelepon(maks=5, detik=15 * 60)
            for _ in range(5):
                batas.gagal("81234567890")
            self.assertIsNotNone(batas.periksa("81234567890"))
            self.assertIsNone(batas.periksa("81234567890"))

    def test_pembatas_gagal_tidak_mencatat_saat_fitur_dinonaktifkan(self):
        with patch.dict("os.environ", {"RATE_LIMIT_AKTIF": "false"}):
            batas = BatasGagalTelepon()
            batas.gagal("81234567890")
            self.assertIsNone(batas.periksa("81234567890"))
            self.assertFalse(batas._catatan)

    def test_catat_menghitung_setiap_percobaan_dan_tidak_direset_sendiri(self):
        with patch.dict("os.environ", {"RATE_LIMIT_AKTIF": "true", "SECRET_KEY": "rahasia-uji"}):
            batas = BatasGagalTelepon(maks=3, detik=900)
            telepon = "81234567890"
            self.assertIsNone(batas.catat(telepon))
            self.assertIsNone(batas.catat(telepon))
            self.assertIsNone(batas.periksa(telepon))  # dua percobaan: masih boleh
            self.assertIsNotNone(batas.catat(telepon))  # percobaan ketiga menghabiskan jatah
            self.assertIsNotNone(batas.periksa(telepon))  # percobaan keempat harus ditolak
            self.assertIsNone(batas.periksa("81299999999"))  # nomor lain tidak terpengaruh
            kunci = next(iter(batas._catatan))
            self.assertNotIn(telepon, kunci)

    def test_catat_tidak_mencatat_saat_fitur_dinonaktifkan(self):
        with patch.dict("os.environ", {"RATE_LIMIT_AKTIF": "false"}):
            batas = BatasGagalTelepon(maks=1)
            self.assertIsNone(batas.catat("81234567890"))
            self.assertIsNone(batas.periksa("81234567890"))
            self.assertFalse(batas._catatan)

    def test_batas_ip_memakai_client_host_dan_retry_after(self):
        permintaan = Request({"type": "http", "method": "POST", "path": "/api/order/cek", "headers": [], "client": ("192.0.2.10", 1234), "server": ("test", 80), "scheme": "http", "query_string": b""})
        with patch.dict("os.environ", {"RATE_LIMIT_AKTIF": "true"}):
            batas = BatasPermintaan(maks=1, detik=60)
            batas(permintaan)
            with self.assertRaises(HTTPException) as galat:
                batas(permintaan)
            self.assertEqual(galat.exception.status_code, 429)
            self.assertIn("Retry-After", galat.exception.headers)
            self.assertIn("192.0.2.10", batas._catatan)


if __name__ == "__main__":
    unittest.main()
