import { useEffect, useState, useCallback } from "react";
import { Navigate, useLocation } from "react-router-dom";
import * as api from "./api.js";
import { AuthContext } from "./authCtx.js";
import { useAuth } from "./useAuth.js";

// Sesi login dipegang cookie HttpOnly di peramban, jadi JavaScript tidak punya token untuk disimpan.
// status: "memeriksa" (menanyakan ke server saat panel dibuka) | "masuk" | "keluar".
// peran: "pemilik" | "admin" | null (dari server, saat memeriksa sesi atau masuk). Hanya untuk MENYEMBUNYIKAN tombol tindakan khusus
// pemilik; yang menegakkan adalah server (jawaban 403), jadi peran yang salah di sini tidak memberi hak apa pun.
export function AuthProvider({ children }) {
  const [status, setStatus] = useState("memeriksa");
  const [peran, setPeran] = useState(null);

  useEffect(() => {
    let batal = false;
    (async () => {
      const sesi = await api.cekSesi();
      if (batal) return;
      setPeran(sesi?.peran ?? null);
      setStatus(sesi ? "masuk" : "keluar");
    })();
    return () => {
      batal = true;
    };
  }, []);

  // Kalau ada request yang dijawab 401 (sesi habis/tidak valid), api.js memicu event ini supaya UI ikut keluar.
  useEffect(() => {
    return api.onUnauthorized(() => {
      setPeran(null);
      setStatus("keluar");
    });
  }, []);

  const doLogin = useCallback(async (username, password, headers) => {
    const data = await api.login(username, password, headers);
    setPeran(data?.peran ?? null);
    setStatus("masuk");
    return data;
  }, []);

  const doLogout = useCallback(() => {
    setPeran(null);
    setStatus("keluar");
    return api.logout();
  }, []);

  return (
    <AuthContext.Provider
      value={{
        status,
        isAuthenticated: status === "masuk",
        memeriksa: status === "memeriksa",
        peran,
        adalahPemilik: peran === "pemilik",
        login: doLogin,
        logout: doLogout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function ProtectedRoute({ children }) {
  const { isAuthenticated, memeriksa } = useAuth();
  const location = useLocation();

  if (memeriksa) {
    return (
      <p role="status" className="grid min-h-screen min-h-dvh place-items-center text-sm text-quaternary">
        Memeriksa sesi…
      </p>
    );
  }
  if (!isAuthenticated) {
    return <Navigate to="/admin/login" replace state={{ from: location }} />;
  }
  return children;
}
