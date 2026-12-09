"""Regresi statis: batas alamat harus memakai validator positif dan finite."""
import ast
from pathlib import Path
import unittest

BACKEND = Path(__file__).resolve().parents[2]


def fungsi_dari(pohon, nama):
    return next(
        node for node in pohon.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == nama
    )


class TesKonfigurasiKedaluwarsa(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sumber = (BACKEND / "app" / "kedaluwarsa.py").read_text(encoding="utf-8")
        cls.pohon = ast.parse(sumber)

    def test_batas_tahap_alamat_menggunakan_validator_bersama(self):
        fungsi = fungsi_dari(self.pohon, "_jam_kedaluwarsa")
        panggilan = [
            node for node in ast.walk(fungsi)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "_baca_jam"
        ]
        self.assertEqual(len(panggilan), 1)
        self.assertEqual([arg.value for arg in panggilan[0].args], ["ORDER_KEDALUWARSA_JAM", 24.0])

    def test_validator_menolak_nol_negatif_dan_bukan_finite_dengan_peringatan(self):
        fungsi = fungsi_dari(self.pohon, "_baca_jam")
        memeriksa_finite = any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "math"
            and node.func.attr == "isfinite"
            for node in ast.walk(fungsi)
        )
        memeriksa_positif = any(
            isinstance(node, ast.Compare)
            and any(isinstance(op, ast.LtE) for op in node.ops)
            and any(isinstance(comparator, ast.Constant) and comparator.value == 0 for comparator in node.comparators)
            for node in ast.walk(fungsi)
        )
        mencatat_peringatan = any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "logger"
            and node.func.attr == "warning"
            for node in ast.walk(fungsi)
        )
        self.assertTrue(memeriksa_finite, "validator harus menolak NaN dan tak terhingga")
        self.assertTrue(memeriksa_positif, "validator harus menolak nol dan nilai negatif")
        self.assertTrue(mencatat_peringatan, "nilai tidak valid harus tercatat sebagai peringatan")


if __name__ == "__main__":
    unittest.main()
