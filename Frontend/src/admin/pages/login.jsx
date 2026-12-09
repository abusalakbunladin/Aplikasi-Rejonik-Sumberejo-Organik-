import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../useAuth.js";
import { Button, Field, Input, Notice } from "../components/ui.jsx";
import { sesiHabis } from "../api.js";
import CaptchaSendiri from "../../pages/pemesanan/CaptchaSendiri.jsx";
import { headerCaptcha } from "../../lib/captcha.js";

export default function Login() {
  const { isAuthenticated, login } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [sesiBerakhir] = useState(sesiHabis);
  const [captcha, setCaptcha] = useState({ id: null, jawaban: "" });
  const [resetKey, setResetKey] = useState(0);

  if (isAuthenticated) {
    const tujuan = location.state?.from?.pathname || "/admin";
    return <Navigate to={tujuan} replace />;
  }

  const captchaSiap = Boolean(captcha.id && captcha.jawaban);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!captchaSiap) return;
    setError("");
    setLoading(true);
    try {
      await login(username, password, headerCaptcha(captcha));
      navigate(location.state?.from?.pathname || "/admin", { replace: true });
    } catch (err) {
      setError(err.message || "Gagal masuk. Coba lagi.");
      setResetKey((n) => n + 1); // soal lama sudah hangus di server, muat yang baru
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen min-h-dvh items-center justify-center bg-primary px-4">
      <div className="w-full max-w-sm rounded-xl bg-white p-8 shadow-lg">
        <p className="text-xl font-extrabold text-primary">Sumberejo Organik</p>
        <p className="mb-6 text-sm text-quaternary">Masuk ke panel admin</p>

        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          <Notice type="error">{error || (sesiBerakhir ? "Sesi login sudah berakhir. Silakan masuk lagi." : "")}</Notice>

          <Field label="Username">
            <Input
              type="text"
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              autoFocus
            />
          </Field>

          <Field label="Password">
            <Input
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </Field>

          <CaptchaSendiri onChange={setCaptcha} resetKey={resetKey} disabled={loading} endpoint="/captcha/login" />

          <Button type="submit" disabled={loading || !captchaSiap} className="mt-2 w-full">
            {loading ? "Memproses…" : "Masuk"}
          </Button>
        </form>

        <Link
          to="/"
          className="mt-5 flex items-center justify-center gap-2 rounded-lg py-2 text-sm font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
        >
          <span aria-hidden="true">←</span> Kembali ke situs
        </Link>
      </div>
    </div>
  );
}
