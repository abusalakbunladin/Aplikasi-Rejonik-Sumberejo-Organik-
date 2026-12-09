"""Kontrak arsitektur penjadwalan kedaluwarsa; dapat dijalankan tanpa koneksi database."""
import ast
from pathlib import Path
import unittest

BACKEND = Path(__file__).resolve().parents[2]
PROJECT = BACKEND.parent


class TesPenjadwalanKedaluwarsa(unittest.TestCase):
    def test_worker_web_tidak_memulai_loop_kedaluwarsa(self):
        sumber = (BACKEND / "app" / "main.py").read_text(encoding="utf-8")
        pohon = ast.parse(sumber)
        impor_loop = any(
            isinstance(n, ast.ImportFrom)
            and n.module == "app.kedaluwarsa"
            and any(a.name == "loop_kedaluwarsa" for a in n.names)
            for n in ast.walk(pohon)
        )
        mulai_tugas = any(
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and n.func.attr == "create_task"
            for n in ast.walk(pohon)
        )
        self.assertFalse(impor_loop, "main.py tidak boleh mengimpor loop penjadwal kedaluwarsa")
        self.assertFalse(mulai_tugas, "lifespan worker web tidak boleh membuat tugas latar penjadwalan")

    def test_manage_menyediakan_perintah_satu_kali_jalan(self):
        sumber = (BACKEND / "manage.py").read_text(encoding="utf-8")
        pohon = ast.parse(sumber)
        nama_fungsi = {n.name for n in pohon.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        self.assertIn("perintah_proses_kedaluwarsa", nama_fungsi)
        self.assertIn('add_parser("proses-kedaluwarsa"', sumber)

    def test_systemd_timer_menjalankan_perintah_setiap_sepuluh_menit(self):
        layanan = (PROJECT / "deploy" / "rejonik-kedaluwarsa.service").read_text(encoding="utf-8")
        timer = (PROJECT / "deploy" / "rejonik-kedaluwarsa.timer").read_text(encoding="utf-8")
        self.assertIn("Type=oneshot", layanan)
        self.assertIn("manage.py proses-kedaluwarsa", layanan)
        self.assertIn("OnCalendar=*:0/10", timer)
        self.assertIn("Persistent=true", timer)

    def test_deploy_memasang_dan_mengaktifkan_timer_kedaluwarsa(self):
        sumber = (PROJECT / "deploy" / "deploy.sh").read_text(encoding="utf-8")
        self.assertIn('TIMER_KEDALUWARSA="rejonik-kedaluwarsa"', sumber)
        self.assertIn('"$TIMER_KEDALUWARSA.service" "$TIMER_KEDALUWARSA.timer"', sumber)
        self.assertIn('sudo systemctl enable "$TIMER_KEDALUWARSA.timer"', sumber)


if __name__ == "__main__":
    unittest.main()
