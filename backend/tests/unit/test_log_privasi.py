"""Tes kontrak: alasan bebas pembatalan penjualan tidak boleh masuk log operasional."""
import ast
from pathlib import Path
import unittest


ORDER_SOURCE = Path(__file__).resolve().parents[2] / "app" / "routers" / "order.py"


class TestLogPrivasi(unittest.TestCase):
    def test_log_batalkan_penjualan_tidak_mencatat_alasan_bebas(self):
        tree = ast.parse(ORDER_SOURCE.read_text(encoding="utf-8"))
        fungsi = next(
            node for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == "batalkan_penjualan"
        )
        pemanggilan_info = [
            node for node in ast.walk(fungsi)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "logger"
            and node.func.attr == "info"
        ]
        self.assertEqual(len(pemanggilan_info), 1)
        atribut_data = {
            node.attr for node in ast.walk(pemanggilan_info[0])
            if isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and node.value.id == "data"
        }
        self.assertNotIn("alasan", atribut_data)
        self.assertIn("alasan_kode", atribut_data)


if __name__ == "__main__":
    unittest.main()
