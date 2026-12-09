"""Informasi lokasi pemakaian media tersedia di daftar media tanpa migrasi skema."""

from app.database import SessionLocal
from app.models import KontenSitus, Media, Produk


def test_daftar_media_menampilkan_jumlah_dan_lokasi_pemakaian(klien, admin, varian):
    with SessionLocal() as db:
        dipakai = Media(
            nama_file="uji-pakai.png",
            nama_asli="uji-pakai.png",
            mime="image/png",
            ukuran_byte=2048,
            alt_text="Foto uji",
        )
        kosong = Media(
            nama_file="uji-kosong.png",
            nama_asli="uji-kosong.png",
            mime="image/png",
            ukuran_byte=1024,
        )
        db.add_all([dipakai, kosong])
        db.flush()

        produk = db.query(Produk).filter(Produk.id == varian["produk_id"]).one()
        produk.gambar_id = dipakai.id
        db.add(
            KontenSitus(
                halaman="home",
                bagian="hero",
                urutan=0,
                judul="Hero beranda",
                gambar_id=dipakai.id,
                gambar2_id=dipakai.id,
                aktif=True,
            )
        )
        db.commit()
        id_dipakai = dipakai.id
        id_kosong = kosong.id

    respons = klien.get("/media", headers=admin)
    assert respons.status_code == 200, respons.text
    daftar = {media["id"]: media for media in respons.json()}

    assert daftar[id_dipakai]["jumlah_dipakai"] == 2
    assert any(lokasi.startswith("Produk: Original") for lokasi in daftar[id_dipakai]["dipakai_di"])
    assert sum(lokasi.startswith("Konten: home/hero — Hero beranda") for lokasi in daftar[id_dipakai]["dipakai_di"]) == 1
    assert daftar[id_kosong]["jumlah_dipakai"] == 0
    assert daftar[id_kosong]["dipakai_di"] == []
