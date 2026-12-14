import hashlib
import hmac
import os
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.captcha import wajib_captcha_login
from app import waktu
from app.deps import get_current_user, get_current_customer, get_db, peran_pengguna
from app.rate_limit import batasi_login, batasi_reset_password
from app.security import ACCESS_TOKEN_EXPIRE_MINUTES, COOKIE_SESI, COOKIE_SESI_PELANGGAN, authenticate_user, create_access_token, get_password_hash, verify_password, _HASH_PALSU
from app.models import Pelanggan, PermintaanResetKataSandi as PermintaanResetDB
from app.schemas import PelangganDaftar, PelangganMasuk, PelangganProfilUpdate, PermintaanResetKataSandi, ResetKataSandi
router = APIRouter(tags=["Auth"])


def _samesite() -> str:
    nilai = (os.getenv("COOKIE_SAMESITE") or "strict").strip().lower()
    return nilai if nilai in ("strict", "lax", "none") else "strict"


def _secure(request: Request) -> bool:
    """Cookie Secure hanya dikirim lewat HTTPS. Bawaan 'auto': ikut skema permintaan (di belakang nginx: header
    X-Forwarded-Proto), supaya situs yang dibuka lewat http://IP-SERVER tetap bisa login. COOKIE_SECURE=true/false
    memaksa. SameSite=None mewajibkan Secure."""
    pilihan = (os.getenv("COOKIE_SECURE") or "auto").strip().lower()
    if _samesite() == "none" or pilihan == "true":
        return True
    if pilihan == "false":
        return False
    return request.url.scheme == "https"


@router.post("/login", dependencies=[Depends(batasi_login), Depends(wajib_captcha_login)])
def login(request: Request, response: Response, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Username atau password salah")
    token = create_access_token({"sub": user.username})
    # Panel admin memakai cookie ini (HttpOnly: tidak terbaca skrip halaman). Token di badan jawaban tetap ada untuk
    # Postman/skrip yang memakai header Authorization.
    response.set_cookie(
        COOKIE_SESI, token, max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60, httponly=True,
        secure=_secure(request), samesite=_samesite(), path="/api",
    )
    return {"access_token": token, "token_type": "bearer", "peran": user.peran}




@router.post("/logout")
def logout(request: Request, response: Response):
    response.delete_cookie(COOKIE_SESI, path="/api", httponly=True, secure=_secure(request), samesite=_samesite())
    return {"pesan": "Berhasil keluar"}


@router.get("/sesi")
def sesi(username: str = Depends(get_current_user)):
    """Admin: apakah sesi login (cookie atau token) masih berlaku, beserta perannya ("pemilik" atau "admin", dibaca dari database saat ini).
    Dipakai panel admin saat dimuat. Peran hanya untuk menyembunyikan tombol; penegaknya server (deps.butuh_pemilik)."""
    return {"username": username, "peran": peran_pengguna(username)}


def _set_cookie_pelanggan(request: Request, response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE_SESI_PELANGGAN, token, max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60, httponly=True,
        secure=_secure(request), samesite=_samesite(), path="/api",
    )


def _data_pelanggan(pelanggan: Pelanggan) -> dict:
    return {
        "id": pelanggan.id,
        "nama": pelanggan.nama,
        "no_telepon": pelanggan.no_telepon,
        "provinsi": pelanggan.provinsi,
        "kota": pelanggan.kota,
        "kecamatan": pelanggan.kecamatan,
        "kode_pos": pelanggan.kode_pos,
        "nama_jalan": pelanggan.nama_jalan,
        "detail_lainnya": pelanggan.detail_lainnya,
    }


@router.post("/pelanggan/daftar", dependencies=[Depends(batasi_login), Depends(wajib_captcha_login)])
def daftar_pelanggan(data: PelangganDaftar, request: Request, response: Response, db: Session = Depends(get_db)):
    """Pembuatan akun pelanggan publik. Akun ini hanya dapat membuat dan melihat pesanan miliknya."""
    if db.query(Pelanggan.id).filter(Pelanggan.no_telepon == data.no_telepon).first():
        raise HTTPException(status_code=409, detail="Nomor WhatsApp sudah terdaftar. Silakan masuk ke akun Anda.")
    pelanggan = Pelanggan(nama=data.nama, no_telepon=data.no_telepon, hashed_password=get_password_hash(data.password))
    db.add(pelanggan)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Nomor WhatsApp sudah terdaftar. Silakan masuk ke akun Anda.") from None
    db.refresh(pelanggan)
    _set_cookie_pelanggan(request, response, create_access_token({"sub": str(pelanggan.id), "jenis": "pelanggan", "versi_sesi": pelanggan.versi_sesi}))
    return _data_pelanggan(pelanggan)


@router.post("/pelanggan/masuk", dependencies=[Depends(batasi_login), Depends(wajib_captcha_login)])
def masuk_pelanggan(data: PelangganMasuk, request: Request, response: Response, db: Session = Depends(get_db)):
    pelanggan = db.query(Pelanggan).filter(Pelanggan.no_telepon == data.no_telepon).first()
    if pelanggan is None or not pelanggan.aktif:
        verify_password(data.password, _HASH_PALSU)
        raise HTTPException(status_code=401, detail="Nomor WhatsApp atau kata sandi salah")
    if not verify_password(data.password, pelanggan.hashed_password):
        raise HTTPException(status_code=401, detail="Nomor WhatsApp atau kata sandi salah")
    _set_cookie_pelanggan(request, response, create_access_token({"sub": str(pelanggan.id), "jenis": "pelanggan", "versi_sesi": pelanggan.versi_sesi}))
    return _data_pelanggan(pelanggan)


@router.post("/pelanggan/lupa-password", dependencies=[Depends(batasi_reset_password), Depends(wajib_captcha_login)])
def minta_reset_password_pelanggan(data: PermintaanResetKataSandi, db: Session = Depends(get_db)):
    """Catat permintaan reset tanpa membocorkan apakah nomor WhatsApp mempunyai akun."""
    sekarang = waktu.sekarang_utc()
    batas_pending = sekarang - timedelta(hours=24)
    pelanggan = db.query(Pelanggan).filter(Pelanggan.no_telepon == data.no_telepon).with_for_update().first()
    if pelanggan is not None and pelanggan.aktif:
        permintaan_aktif = db.query(PermintaanResetDB).filter(
            PermintaanResetDB.pelanggan_id == pelanggan.id,
            PermintaanResetDB.status.in_(("menunggu", "disetujui")),
        ).order_by(PermintaanResetDB.id.desc()).with_for_update().all()

        masih_aktif = False
        for permintaan in permintaan_aktif:
            if permintaan.status == "menunggu" and permintaan.diminta_pada <= batas_pending:
                permintaan.status = "kedaluwarsa"
                continue
            if permintaan.status == "disetujui" and (
                permintaan.kode_kedaluwarsa is None or permintaan.kode_kedaluwarsa <= sekarang
            ):
                permintaan.status = "kedaluwarsa"
                permintaan.kode_hash = None
                permintaan.kode_kedaluwarsa = None
                continue
            masih_aktif = True

        if not masih_aktif:
            db.add(PermintaanResetDB(pelanggan_id=pelanggan.id, status="menunggu", diminta_pada=sekarang))
        db.commit()

    return {"pesan": "Jika nomor WhatsApp terdaftar, permintaan reset telah dikirim untuk ditinjau admin."}


@router.post("/pelanggan/reset-password", dependencies=[Depends(batasi_reset_password), Depends(wajib_captcha_login)])
def reset_password_pelanggan(
    data: ResetKataSandi,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Ubah kata sandi dengan kode satu kali yang hanya diterbitkan admin setelah verifikasi manual."""
    sekarang = waktu.sekarang_utc()
    pelanggan = db.query(Pelanggan).filter(Pelanggan.no_telepon == data.no_telepon).with_for_update().first()
    pesan_gagal = "Kode reset tidak valid atau sudah kedaluwarsa. Hubungi admin untuk meminta kode baru."
    if pelanggan is None or not pelanggan.aktif:
        raise HTTPException(status_code=400, detail=pesan_gagal)

    permintaan = db.query(PermintaanResetDB).filter(
        PermintaanResetDB.pelanggan_id == pelanggan.id,
        PermintaanResetDB.status == "disetujui",
    ).order_by(PermintaanResetDB.id.desc()).with_for_update().first()
    if permintaan is None or not permintaan.kode_hash or not permintaan.kode_kedaluwarsa:
        raise HTTPException(status_code=400, detail=pesan_gagal)
    if permintaan.kode_kedaluwarsa <= sekarang:
        permintaan.status = "kedaluwarsa"
        permintaan.kode_hash = None
        permintaan.kode_kedaluwarsa = None
        db.commit()
        raise HTTPException(status_code=400, detail=pesan_gagal)

    hash_kode = hashlib.sha256(data.kode_reset.encode("utf-8")).hexdigest()
    if not hmac.compare_digest(hash_kode, permintaan.kode_hash):
        raise HTTPException(status_code=400, detail=pesan_gagal)

    pelanggan.hashed_password = get_password_hash(data.password)
    pelanggan.versi_sesi += 1
    permintaan.status = "selesai"
    permintaan.selesai_pada = sekarang
    permintaan.kode_hash = None
    permintaan.kode_kedaluwarsa = None
    db.commit()
    response.delete_cookie(
        COOKIE_SESI_PELANGGAN,
        path="/api",
        httponly=True,
        secure=_secure(request),
        samesite=_samesite(),
    )
    return {"pesan": "Kata sandi berhasil diubah. Silakan masuk dengan kata sandi baru."}


@router.get("/pelanggan/sesi")
def sesi_pelanggan(request: Request):
    """Pemeriksaan sesi boleh dipanggil dari halaman publik saat pengunjung belum masuk."""
    try:
        pelanggan = get_current_customer(request)
    except HTTPException as error:
        if error.status_code == 401:
            return {"masuk": False}
        raise
    return {"masuk": True, **_data_pelanggan(pelanggan)}


@router.patch("/pelanggan/profil")
def perbarui_profil_pelanggan(
    data: PelangganProfilUpdate,
    pelanggan_sesi: Pelanggan = Depends(get_current_customer),
    db: Session = Depends(get_db),
):
    """Perbarui telepon login dan alamat utama pelanggan. Perubahan telepon memerlukan kata sandi saat ini."""
    pelanggan = db.query(Pelanggan).filter(Pelanggan.id == pelanggan_sesi.id).with_for_update().first()
    if pelanggan is None:
        raise HTTPException(status_code=401, detail="Sesi pelanggan tidak valid atau sudah berakhir")

    telepon_berubah = data.no_telepon != pelanggan.no_telepon
    if telepon_berubah:
        if not data.password_lama or not verify_password(data.password_lama, pelanggan.hashed_password):
            raise HTTPException(status_code=400, detail="Kata sandi saat ini diperlukan untuk mengganti nomor WhatsApp")
        nomor_dipakai = db.query(Pelanggan.id).filter(
            Pelanggan.no_telepon == data.no_telepon,
            Pelanggan.id != pelanggan.id,
        ).first()
        if nomor_dipakai:
            raise HTTPException(status_code=409, detail="Nomor WhatsApp sudah digunakan akun lain")
        pelanggan.no_telepon = data.no_telepon

    for nama_field in ("provinsi", "kota", "kecamatan", "kode_pos", "nama_jalan", "detail_lainnya"):
        setattr(pelanggan, nama_field, getattr(data, nama_field))

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Nomor WhatsApp sudah digunakan akun lain") from None
    db.refresh(pelanggan)
    return _data_pelanggan(pelanggan)


@router.post("/pelanggan/keluar")
def keluar_pelanggan(request: Request, response: Response):
    response.delete_cookie(COOKIE_SESI_PELANGGAN, path="/api", httponly=True, secure=_secure(request), samesite=_samesite())
    return {"pesan": "Berhasil keluar"}
