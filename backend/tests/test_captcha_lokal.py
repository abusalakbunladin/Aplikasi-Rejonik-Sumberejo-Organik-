"""Regresi keamanan untuk CAPTCHA lokal tanpa layanan eksternal."""
import base64
import json
import re
import secrets
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import text

from app import captcha
from app.database import SessionLocal
from app.models import CaptchaTerpakai


def _tantangan():
    return captcha._buat_tantangan_internal()


def _nonce(id_tantangan: str) -> str:
    isi = id_tantangan.split(".", 1)[0]
    payload = json.loads(base64.urlsafe_b64decode(isi + "=" * (-len(isi) % 4)))
    return payload["nonce"]


def _tunggu_minimum(monkeypatch):
    monkeypatch.setenv("CAPTCHA_MIN_DETIK", "1")
    time.sleep(1.05)


def test_soal_selalu_valid_dan_hasil_tidak_negatif():
    from app.captcha_gambar import buat_soal, gambar_svg

    pola = re.compile(r"^(\d+) ([+−×]) (\d+) = \?$ ".rstrip())
    for _ in range(100):
        soal, hasil = buat_soal()
        cocok = pola.fullmatch(soal)
        assert cocok, soal
        a, operator, b = int(cocok.group(1)), cocok.group(2), int(cocok.group(3))
        if operator == "+":
            assert 2 <= a <= 20 and 2 <= b <= 20
            assert hasil == a + b
        elif operator == "−":
            assert 2 <= b <= a <= 20
            assert hasil == a - b
        else:
            assert 2 <= a <= 9 and 2 <= b <= 9
            assert hasil == a * b
        assert hasil >= 0

        svg = gambar_svg(soal)
        assert "<text" not in svg.lower()
        pohon = ET.fromstring(svg)
        assert not any((elemen.text or "").strip() for elemen in pohon.iter())
        assert "<path" in svg


def test_jawaban_benar_diterima_dan_token_tidak_bisa_dipakai_ulang(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "kunci-uji-" + "x" * 40)
    tantangan, jawaban = _tantangan()
    _tunggu_minimum(monkeypatch)

    captcha.verifikasi_tantangan(tantangan["id"], str(jawaban))
    with pytest.raises(HTTPException) as ulang:
        captcha.verifikasi_tantangan(tantangan["id"], str(jawaban))
    assert ulang.value.status_code == 400
    assert "pernah digunakan" in str(ulang.value.detail).lower()


def test_jawaban_salah_membakar_nonce_sehingga_jawaban_benar_berikutnya_ditolak(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "kunci-uji-" + "x" * 40)
    tantangan, jawaban = _tantangan()
    _tunggu_minimum(monkeypatch)

    with pytest.raises(HTTPException) as salah:
        captcha.verifikasi_tantangan(tantangan["id"], str((jawaban + 1) % 10000))
    assert salah.value.status_code == 400
    assert "tidak benar" in str(salah.value.detail).lower()
    with pytest.raises(HTTPException) as ulang:
        captcha.verifikasi_tantangan(tantangan["id"], str(jawaban))
    assert ulang.value.status_code == 400
    assert "pernah digunakan" in str(ulang.value.detail).lower()


def test_tantangan_kedaluwarsa_ditolak_dan_nonce_tetap_dicatat(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "kunci-uji-" + "x" * 40)
    tantangan, jawaban = _tantangan()
    isi = tantangan["id"].split(".", 1)[0]
    payload = json.loads(base64.urlsafe_b64decode(isi + "=" * (-len(isi) % 4)))
    monkeypatch.setattr(captcha.time, "time", lambda: payload["kedaluwarsa"] + 1)

    with pytest.raises(HTTPException) as kedaluwarsa:
        captcha.verifikasi_tantangan(tantangan["id"], str(jawaban))
    assert kedaluwarsa.value.status_code == 400
    assert "kedaluwarsa" in str(kedaluwarsa.value.detail).lower()
    with SessionLocal() as db:
        assert db.get(CaptchaTerpakai, payload["nonce"]) is not None


def test_tantangan_terlalu_cepat_ditolak_dan_nonce_dibakar(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "kunci-uji-" + "x" * 40)
    monkeypatch.setenv("CAPTCHA_MIN_DETIK", "30")
    tantangan, jawaban = _tantangan()

    with pytest.raises(HTTPException) as cepat:
        captcha.verifikasi_tantangan(tantangan["id"], str(jawaban))
    assert cepat.value.status_code == 400
    assert "terlalu cepat" in str(cepat.value.detail).lower()
    with pytest.raises(HTTPException) as ulang:
        captcha.verifikasi_tantangan(tantangan["id"], str(jawaban))
    assert "pernah digunakan" in str(ulang.value.detail).lower()


def test_tanda_tangan_rusak_ditolak(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "kunci-uji-" + "x" * 40)
    tantangan, _jawaban = _tantangan()
    isi, tanda = tantangan["id"].split(".", 1)
    rusak = ("A" if tanda[0] != "A" else "B") + tanda[1:]
    with pytest.raises(HTTPException) as hasil:
        captcha.verifikasi_tantangan(f"{isi}.{rusak}", "1")
    assert hasil.value.status_code == 400
    assert "tidak valid" in str(hasil.value.detail).lower()


def test_nonce_tetap_terbakar_meski_transaksi_pemanggil_di_rollback(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "kunci-uji-" + "x" * 40)
    tantangan, jawaban = _tantangan()
    _tunggu_minimum(monkeypatch)
    try:
        with SessionLocal() as transaksi_pemanggil:
            transaksi_pemanggil.begin()
            transaksi_pemanggil.execute(text("SELECT 1"))
            captcha.verifikasi_tantangan(tantangan["id"], str(jawaban))
            transaksi_pemanggil.rollback()
    except Exception:
        raise

    with SessionLocal() as db:
        assert db.get(CaptchaTerpakai, _nonce(tantangan["id"])) is not None


def test_nonce_kedaluwarsa_dibersihkan_saat_verifikasi_berikutnya(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "kunci-uji-" + "x" * 40)
    nonce_lama = secrets.token_urlsafe(24)
    waktu_lama = datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=10)
    with SessionLocal() as db:
        db.add(CaptchaTerpakai(nonce=nonce_lama, kedaluwarsa=waktu_lama))
        db.commit()

    tantangan, jawaban = _tantangan()
    _tunggu_minimum(monkeypatch)
    captcha.verifikasi_tantangan(tantangan["id"], str(jawaban))

    isi = tantangan["id"].split(".", 1)[0]
    payload = json.loads(base64.urlsafe_b64decode(isi + "=" * (-len(isi) % 4)))
    with SessionLocal() as db:
        assert db.get(CaptchaTerpakai, nonce_lama) is None
        assert db.get(CaptchaTerpakai, payload["nonce"]) is not None


def test_galat_database_gagal_tertutup_dengan_503(monkeypatch):
    from app import database

    monkeypatch.setenv("SECRET_KEY", "kunci-uji-" + "x" * 40)
    tantangan, jawaban = _tantangan()

    def gagal_membuka_sesi():
        raise RuntimeError("database uji terputus")

    monkeypatch.setattr(database, "SessionLocal", gagal_membuka_sesi)
    with pytest.raises(HTTPException) as hasil:
        captcha.verifikasi_tantangan(tantangan["id"], str(jawaban))
    assert hasil.value.status_code == 503
