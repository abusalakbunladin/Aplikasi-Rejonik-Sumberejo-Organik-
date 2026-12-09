"""Pembuat soal hitung dan gambar SVG CAPTCHA tanpa font, Pillow, atau layanan luar."""
import base64
import secrets

# Gambar goresan sederhana dengan segmen. Setiap karakter diubah dengan transformasi berbeda.
_SEGMEN = {
    "a": "M 5 3 L 19 3", "b": "M 20 4 L 20 18", "c": "M 20 21 L 20 35",
    "d": "M 5 36 L 19 36", "e": "M 4 21 L 4 35", "f": "M 4 4 L 4 18",
    "g": "M 5 19 L 19 19",
}
_DIGIT = {
    "0": "ab cdef".replace(" ", ""),
    "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc",
    "5": "afgcd", "6": "afgecd", "7": "abc", "8": "abcdefg", "9": "abfgcd",
}


def buat_soal() -> tuple[str, int]:
    """Buat satu soal; operand dan operator mengikuti rentang yang ditentukan."""
    operator = secrets.choice(("+", "−", "×"))
    if operator == "+":
        a, b = secrets.randbelow(19) + 2, secrets.randbelow(19) + 2
        jawaban = a + b
    elif operator == "−":
        a = secrets.randbelow(19) + 2
        b = secrets.randbelow(a - 1) + 2
        jawaban = a - b
    else:
        a, b = secrets.randbelow(8) + 2, secrets.randbelow(8) + 2
        jawaban = a * b
    return f"{a} {operator} {b} = ?", jawaban


def _jalur_karakter(karakter: str) -> str:
    if karakter in _DIGIT:
        return " ".join(_SEGMEN[n] for n in _DIGIT[karakter])
    if karakter == "+":
        return "M 12 8 L 12 30 M 2 19 L 22 19"
    if karakter == "−":
        return "M 2 19 L 22 19"
    if karakter == "×":
        return "M 4 7 L 20 32 M 20 7 L 4 32"
    if karakter == "=":
        return "M 2 14 L 22 14 M 2 25 L 22 25"
    if karakter == "?":
        return "M 4 10 Q 5 2 13 3 Q 22 4 19 12 L 12 20 L 12 24 M 12 33 L 12 34"
    return ""


def gambar_svg(soal: str) -> str:
    """Kembalikan SVG yang menggambar soal memakai path, bukan elemen teks."""
    lebar = max(250, 26 + len(soal) * 29)
    tinggi = 88
    bagian = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{lebar}" height="{tinggi}" viewBox="0 0 {lebar} {tinggi}" role="img">',
        '<rect width="100%" height="100%" rx="13" fill="#f7f9f4"/>',
    ]
    # Garis dan kurva pengganggu berada di bawah karakter dan memakai kontras lebih rendah.
    for _ in range(secrets.randbelow(3) + 3):
        x1, y1 = secrets.randbelow(lebar), secrets.randbelow(tinggi)
        x2, y2 = secrets.randbelow(lebar), secrets.randbelow(tinggi)
        cx, cy = secrets.randbelow(lebar), secrets.randbelow(tinggi)
        bagian.append(
            f'<path d="M{x1} {y1} Q{cx} {cy} {x2} {y2}" fill="none" '
            'stroke="#9aaa8e" stroke-width="1.2" opacity="0.52"/>'
        )
    warna = ("#1e4800", "#3b2f2a", "#274d1b", "#4b3b32")
    posisi = 13
    for karakter in soal:
        if karakter == " ":
            posisi += 12
            continue
        sudut = secrets.randbelow(25) - 12
        skala = 0.88 + secrets.randbelow(25) / 100
        geser_x = secrets.randbelow(5) - 2
        geser_y = secrets.randbelow(7) - 3
        tebal = 2.6 + secrets.randbelow(9) / 10
        warna_garis = secrets.choice(warna)
        jalur = _jalur_karakter(karakter)
        bagian.append(
            f'<g transform="translate({posisi + geser_x} {19 + geser_y}) rotate({sudut} 12 19) scale({skala})">'
            f'<path d="{jalur}" fill="none" stroke="{warna_garis}" stroke-width="{tebal:.1f}" '
            'stroke-linecap="round" stroke-linejoin="round"/></g>'
        )
        posisi += 27 if karakter in ("1", "−", "=") else 30
    # Noise titik kecil, tanpa menutupi bentuk angka.
    for _ in range(secrets.randbelow(13) + 12):
        x, y = secrets.randbelow(lebar), secrets.randbelow(tinggi)
        radius = 0.45 + secrets.randbelow(10) / 10
        bagian.append(f'<circle cx="{x}" cy="{y}" r="{radius:.1f}" fill="#76886b" opacity="0.48"/>')
    bagian.append("</svg>")
    return "".join(bagian)


def gambar_data_uri(soal: str) -> str:
    data = gambar_svg(soal).encode("utf-8")
    terenkripsi = base64.b64encode(data).decode("ascii")
    return f"data:image/svg+xml;base64,{terenkripsi}"
