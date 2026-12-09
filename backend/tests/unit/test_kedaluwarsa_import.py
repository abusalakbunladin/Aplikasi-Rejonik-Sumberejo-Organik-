"""Regresi: pemrosesan kedaluwarsa harus mengimpor helper mutasi stok yang dipanggil."""
import ast
from pathlib import Path
import unittest

BACKEND = Path(__file__).resolve().parents[2]


class TesImportKedaluwarsa(unittest.TestCase):
    def test_helper_mutasi_stok_diimpor_sebelum_dipakai(self):
        sumber = (BACKEND / "app" / "kedaluwarsa.py").read_text(encoding="utf-8")
        pohon = ast.parse(sumber)
        impor_mutasi = any(
            isinstance(node, ast.ImportFrom)
            and node.module == "app"
            and any(alias.name == "mutasi_stok" for alias in node.names)
            for node in ast.walk(pohon)
        ) or any(
            isinstance(node, ast.Import)
            and any(alias.name == "app.mutasi_stok" and alias.asname == "mutasi_stok" for alias in node.names)
            for node in ast.walk(pohon)
        )
        panggilan_mutasi = [
            node for node in ast.walk(pohon)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "ubah_stok"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "mutasi_stok"
        ]
        self.assertTrue(panggilan_mutasi, "kedaluwarsa harus memakai helper mutasi stok")
        self.assertTrue(impor_mutasi, "kedaluwarsa memanggil mutasi_stok tetapi tidak mengimpornya")


if __name__ == "__main__":
    unittest.main()
