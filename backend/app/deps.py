from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from app.database import SessionLocal
from app.models import PERAN_PEMILIK, User, Pelanggan
from app.security import COOKIE_SESI, COOKIE_SESI_PELANGGAN, HEADER_CSRF, NILAI_CSRF, NILAI_CSRF_PELANGGAN, verify_token

# auto_error=False: token boleh datang dari header Authorization (Postman, skrip) ATAU dari cookie sesi (panel admin).
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/login", auto_error=False)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_current_user(request: Request, token: str | None = Depends(oauth2_scheme)):
    dari_cookie = False
    if not token:
        token = request.cookies.get(COOKIE_SESI)
        dari_cookie = bool(token)
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated", headers={"WWW-Authenticate": "Bearer"})

    # Cookie dikirim peramban otomatis, termasuk dari situs lain. Perubahan data lewat cookie wajib membawa header
    # khusus yang tidak bisa dipasang situs lain tanpa izin CORS (selain SameSite=Strict pada cookie-nya).
    if dari_cookie and request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get(HEADER_CSRF) != NILAI_CSRF:
        raise HTTPException(status_code=403, detail="Permintaan ditolak: header keamanan tidak ada")

    payload = verify_token(token)
    if payload is None:
        raise HTTPException(status_code=401, detail="Token tidak valid atau kadaluarsa")
    if payload.get("jenis") is not None:
        raise HTTPException(status_code=401, detail="Token tidak berlaku untuk panel admin")

    username = payload.get("sub")
    if not username:
        raise HTTPException(status_code=401, detail="Token tidak valid atau kadaluarsa")

    with SessionLocal() as db:
        masih_ada = db.query(User.id).filter(User.username == username).first()
    if masih_ada is None:
        raise HTTPException(status_code=401, detail="Token tidak valid atau kadaluarsa")

    return username


def get_current_customer(request: Request) -> Pelanggan:
    """Pelanggan harus memakai cookie khusus pelanggan; sesi admin tidak pernah berlaku untuk API pelanggan."""
    token = request.cookies.get(COOKIE_SESI_PELANGGAN)
    if not token:
        raise HTTPException(status_code=401, detail="Silakan masuk ke akun pelanggan terlebih dahulu")
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get(HEADER_CSRF) != NILAI_CSRF_PELANGGAN:
        raise HTTPException(status_code=403, detail="Permintaan ditolak: header keamanan tidak ada")
    payload = verify_token(token)
    if not payload or payload.get("jenis") != "pelanggan":
        raise HTTPException(status_code=401, detail="Sesi pelanggan tidak valid atau sudah berakhir")
    try:
        customer_id = int(payload.get("sub"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Sesi pelanggan tidak valid atau sudah berakhir") from None
    with SessionLocal() as db:
        customer = db.query(Pelanggan).filter(Pelanggan.id == customer_id).first()
        if customer is None or not customer.aktif:
            raise HTTPException(status_code=401, detail="Sesi pelanggan tidak valid atau sudah berakhir")
        versi_token = payload.get("versi_sesi", 0)
        if type(versi_token) is not int or versi_token != customer.versi_sesi:
            raise HTTPException(status_code=401, detail="Sesi pelanggan tidak valid atau sudah berakhir")
        db.expunge(customer)
        return customer


def peran_pengguna(username: str) -> str | None:
    """Peran akun menurut database SAAT INI (bukan dari token), supaya perubahan peran berlaku seketika. None bila akunnya tidak ada."""
    with SessionLocal() as db:
        return db.query(User.peran).filter(User.username == username).scalar()


def butuh_pemilik(username: str = Depends(get_current_user)) -> str:
    """Dependensi untuk tindakan yang dibatasi untuk pemilik (P16): Batalkan penjualan, membaca log aktivitas, dan nantinya ekspor (P9),
    Tutup bulan (P15), Hapus data pembeli (P17), dan melihat laba (P19). Pasang sebagai ganti `get_current_user`; nilainya sama
    (username):

        current_user: str = Depends(butuh_pemilik)          # atau dependencies=[Depends(butuh_pemilik)] pada decorator

    Urutan jawaban: tanpa login 401 (dari get_current_user), bukan pemilik 403. Keduanya mendahului validasi isi permintaan (422) dan
    pencarian data (404), jadi admin biasa tidak bisa memakai jawabannya untuk mengintip apa pun. Peran dibaca dari database pada setiap
    permintaan: pemilik yang baru diturunkan kehilangan hak seketika, tanpa menunggu tokennya kedaluwarsa. Frontend hanya
    menyembunyikan tombolnya; yang menegakkan adalah dependensi ini."""
    if peran_pengguna(username) != PERAN_PEMILIK:
        raise HTTPException(
            status_code=403,
            detail="Tindakan ini hanya boleh dilakukan oleh pemilik usaha. Masuk dengan akun pemilik, atau minta pemilik melakukannya.",
        )
    return username
