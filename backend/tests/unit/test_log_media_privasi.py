"""Tes kontrak: nama file unggahan bebas tidak masuk log operasional."""
import ast
from pathlib import Path
import unittest


MEDIA_SOURCE = Path(__file__).resolve().parents[2] / "app" / "routers" / "media.py"


class TestLogMediaPrivasi(unittest.TestCase):
    def test_log_gagal_unggah_batch_tidak_mencatat_nama_file(self):
        tree = ast.parse(MEDIA_SOURCE.read_text(encoding="utf-8"))
        fungsi = next(
            node for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == "upload_media_batch"
        )
        pemanggilan_exception = [
            node for node in ast.walk(fungsi)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "logger"
            and node.func.attr == "exception"
        ]
        self.assertEqual(len(pemanggilan_exception), 1)
        nama_variabel_log = {
            node.id for node in ast.walk(pemanggilan_exception[0])
            if isinstance(node, ast.Name)
        }
        self.assertNotIn("nama_asli", nama_variabel_log)
        self.assertIn("nomor_file", nama_variabel_log)


if __name__ == "__main__":
    unittest.main()
