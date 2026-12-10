import os
import re
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

from fastapi import HTTPException, UploadFile

_UPLOAD_DIR_ENV = os.getenv("UPLOAD_DIR")
_UPLOAD_DIR_DEFAULT = Path(__file__).resolve().parent.parent / "uploads"
UPLOAD_DIR = Path(_UPLOAD_DIR_ENV).resolve() if _UPLOAD_DIR_ENV else _UPLOAD_DIR_DEFAULT.resolve()
URL_PREFIX = "/api/uploads"
SVG_NS = "http://www.w3.org/2000/svg"
SVG_TAGS = {
    "svg", "g", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon",
    "defs", "linearGradient", "radialGradient", "stop", "clipPath", "mask",
    "title", "desc", "text", "tspan",
}
SVG_ATTRS = {
    "id", "viewBox", "width", "height", "x", "y", "x1", "y1", "x2", "y2",
    "cx", "cy", "r", "rx", "ry", "d", "points", "fill", "fill-rule", "fill-opacity",
    "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-miterlimit",
    "stroke-dasharray", "stroke-dashoffset", "stroke-opacity", "opacity", "transform",
    "clip-path", "mask", "offset", "stop-color", "stop-opacity", "gradientUnits",
    "gradientTransform", "spreadMethod", "preserveAspectRatio", "version", "xmlns",
    "font-size", "font-weight", "font-style", "font-family", "text-anchor", "dominant-baseline",
    "dx", "dy", "role", "aria-label",
}
SVG_URL_ATTRS = {"fill", "stroke", "clip-path", "mask"}
ID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.:-]{0,127}$")
URL_FRAGMENT_RE = re.compile(r"^url\(\s*#([A-Za-z_][A-Za-z0-9_.:-]{0,127})\s*\)$")
ET.register_namespace("", SVG_NS)


def _maks_mb() -> float:
    try:
        return max(0.0, float(os.getenv("UPLOAD_MAKS_MB", "5")))
    except ValueError:
        return 5.0


def _maks_dokumen_mb() -> float:
    try:
        return max(0.0, float(os.getenv("UPLOAD_DOKUMEN_MAKS_MB", "10")))
    except ValueError:
        return 10.0


def maks_batch_mb() -> float:
    try:
        return max(0.0, float(os.getenv("UPLOAD_MAKS_BATCH_MB", "100")))
    except ValueError:
        return 100.0


def url_media(nama_file: str) -> str:
    base = os.getenv("MEDIA_BASE_URL", "").rstrip("/")
    return f"{base}{URL_PREFIX}/{nama_file}"


def _deteksi_format(header: bytes) -> tuple[str, str] | None:
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", ".png"
    if header.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", ".jpg"
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "image/webp", ".webp"
    return None


def _nama_tag(tag) -> tuple[str, str]:
    # ElementTree merepresentasikan komentar / processing instruction sebagai objek,
    # bukan string tag. Abaikan node seperti itu saat membangun ulang dokumen.
    if not isinstance(tag, str):
        return "", ""
    if tag.startswith("{") and "}" in tag:
        namespace, nama = tag[1:].split("}", 1)
        return namespace, nama
    return "", tag


def _sanitasi_svg(data: bytes) -> bytes:
    """Parse dan bangun ulang SVG dari daftar elemen/atribut aman; bukan sekadar menghapus <script>."""
    awal_upper = data.upper().replace(b"\x00", b"")
    if b"<!DOCTYPE" in awal_upper or b"<!ENTITY" in awal_upper:
        raise HTTPException(status_code=400, detail="SVG dengan DOCTYPE atau ENTITY tidak diizinkan.")

    try:
        sumber = ET.fromstring(data)
    except (ET.ParseError, ValueError):
        raise HTTPException(status_code=400, detail="File SVG tidak valid.") from None

    namespace_root, nama_root = _nama_tag(sumber.tag)
    if nama_root != "svg" or namespace_root not in ("", SVG_NS):
        raise HTTPException(status_code=400, detail="File bukan dokumen SVG yang valid.")

    # Batasi kerumitan dokumen agar SVG bersarang sangat dalam atau berisi ribuan node tidak
    # menghabiskan stack/CPU saat sanitasi.
    tumpukan = [(sumber, 1)]
    jumlah_elemen = 0
    while tumpukan:
        elemen, kedalaman = tumpukan.pop()
        jumlah_elemen += 1
        if kedalaman > 128 or jumlah_elemen > 20000:
            raise HTTPException(status_code=400, detail="Struktur SVG terlalu rumit untuk diproses.")
        tumpukan.extend((anak, kedalaman + 1) for anak in list(elemen))

    # Referensi url(#...) hanya boleh menunjuk id yang dipertahankan dalam dokumen.
    semua_id = set()
    for elemen in sumber.iter():
        namespace, nama = _nama_tag(elemen.tag)
        if namespace in ("", SVG_NS) and nama in SVG_TAGS:
            nilai_id = elemen.attrib.get("id")
            if nilai_id and ID_RE.fullmatch(nilai_id):
                semua_id.add(nilai_id)

    def salin(elemen):
        namespace, nama = _nama_tag(elemen.tag)
        if namespace not in ("", SVG_NS) or nama not in SVG_TAGS:
            return None

        atribut = {}
        for kunci, nilai in elemen.attrib.items():
            # Atribut namespaced (termasuk xlink:href/xml:base), event handler, style,
            # href dan atribut yang tidak dikenal sengaja tidak ikut disalin.
            ns_attr, nama_attr = _nama_tag(kunci)
            if ns_attr or nama_attr not in SVG_ATTRS:
                continue
            nilai = str(nilai).strip()
            if nama_attr == "id":
                if not ID_RE.fullmatch(nilai):
                    continue
            elif nama_attr in SVG_URL_ATTRS and "url(" in nilai.lower():
                cocok = URL_FRAGMENT_RE.fullmatch(nilai)
                if not cocok or cocok.group(1) not in semua_id:
                    continue
            elif re.search(r"(?:javascript:|data:|https?:|file:|@import|expression\s*\()", nilai, re.I):
                continue
            atribut[nama_attr] = nilai

        hasil = ET.Element(f"{{{SVG_NS}}}{nama}", atribut)
        hasil.text = elemen.text
        hasil.tail = elemen.tail
        for anak in list(elemen):
            anak_aman = salin(anak)
            if anak_aman is not None:
                hasil.append(anak_aman)
        return hasil

    aman = salin(sumber)
    if aman is None:
        raise HTTPException(status_code=400, detail="Struktur SVG tidak didukung.")
    if not any(_nama_tag(e.tag)[1] in {"path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "text"} for e in aman.iter()):
        raise HTTPException(status_code=400, detail="SVG tidak memiliki objek gambar yang didukung.")

    hasil = ET.tostring(aman, encoding="utf-8", xml_declaration=True, short_empty_elements=True)
    # Batas tetap diterapkan setelah sanitasi agar ekspansi serialisasi tidak membesar tanpa kendali.
    if len(hasil) > int(_maks_mb() * 1024 * 1024):
        raise HTTPException(status_code=413, detail=f"Ukuran SVG setelah diproses melebihi batas {_maks_mb():g} MB.")
    return hasil


def simpan_gambar(upload: UploadFile) -> tuple[str, str, int]:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    maks_mb = _maks_mb()
    maks_bytes = int(maks_mb * 1024 * 1024)
    data = upload.file.read(maks_bytes + 1)
    if len(data) > maks_bytes:
        raise HTTPException(status_code=413, detail=f"Ukuran file maksimal {maks_mb:g} MB")

    jenis = _deteksi_format(data[:12])
    if jenis is not None:
        mime, ekstensi = jenis
        isi_simpan = data
    else:
        nama_asli = upload.filename or ""
        awal = data.lstrip(b"\xef\xbb\xbf\t\r\n ")
        kandidat_svg = nama_asli.lower().endswith(".svg") or (upload.content_type or "").lower() == "image/svg+xml" or awal.startswith((b"<svg", b"<?xml", b"<!--"))
        if not kandidat_svg:
            raise HTTPException(status_code=400, detail="Format file tidak didukung. Gunakan PNG, JPG, WebP, atau SVG.")
        isi_simpan = _sanitasi_svg(data)
        mime, ekstensi = "image/svg+xml", ".svg"

    nama_file = f"{uuid.uuid4().hex}{ekstensi}"
    tujuan = UPLOAD_DIR / nama_file
    try:
        tujuan.write_bytes(isi_simpan)
    except Exception:
        tujuan.unlink(missing_ok=True)
        raise

    return nama_file, mime, len(isi_simpan)


def simpan_dokumen(upload: UploadFile) -> tuple[str, str, int]:
    """Simpan PDF/PNG/JPG/WebP setelah memeriksa magic bytes, bukan nama atau MIME dari klien."""
    maks_mb = _maks_dokumen_mb()
    maks_bytes = int(maks_mb * 1024 * 1024)
    data = upload.file.read(maks_bytes + 1)
    if len(data) > maks_bytes:
        raise HTTPException(status_code=413, detail=f"Ukuran dokumen maksimal {maks_mb:g} MB.")

    if data.startswith(b"%PDF-"):
        mime, ekstensi = "application/pdf", ".pdf"
    else:
        jenis = _deteksi_format(data[:12])
        if jenis is None:
            raise HTTPException(
                status_code=400,
                detail="Format dokumen tidak didukung. Gunakan PDF, PNG, JPG, atau WebP.",
            )
        mime, ekstensi = jenis

    folder = UPLOAD_DIR / "dokumen"
    folder.mkdir(parents=True, exist_ok=True)
    nama_file = f"{uuid.uuid4().hex}{ekstensi}"
    tujuan = folder / nama_file
    try:
        tujuan.write_bytes(data)
    except Exception:
        tujuan.unlink(missing_ok=True)
        raise
    return nama_file, mime, len(data)


def hapus_dokumen(nama_file: str) -> None:
    """Hapus hanya nama file UUID yang dihasilkan simpan_dokumen; menolak path dari luar folder."""
    if not re.fullmatch(r"[0-9a-f]{32}\.(?:pdf|png|jpg|webp)", str(nama_file or "")):
        return
    ((UPLOAD_DIR / "dokumen") / nama_file).unlink(missing_ok=True)


def bersihkan_nama_dokumen(nama_asli: str | None, ekstensi: str) -> str:
    """Nama asli hanya metadata header unduhan; bersihkan kontrol dan pemisah path."""
    nama = str(nama_asli or "").replace("\\", "_").replace("/", "_")
    nama = re.sub(r"[\x00-\x1f\x7f]", "", nama).strip()
    nama = nama[:255].strip(" .")
    return nama or f"dokumen{ekstensi}"


def hapus_file(nama_file: str) -> None:
    (UPLOAD_DIR / nama_file).unlink(missing_ok=True)
