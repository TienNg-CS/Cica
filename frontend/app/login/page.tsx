"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, type FormEvent } from "react";

import { errorMessage } from "@/lib/api";
import { GoogleSignIn } from "@/components/GoogleSignIn";
import { useAuth } from "@/lib/auth";

type Mode = "login" | "register";

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const { status, user, login, register, logout } = useAuth();
  const [mode, setMode] = useState<Mode>(params.get("mode") === "register" ? "register" : "login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Only allow redirects inside this site.
  const next = params.get("next");
  const target = next && next.startsWith("/") && !next.startsWith("//") ? next : "/builder";

  useEffect(() => setError(null), [mode]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (mode === "register" && password !== confirm) {
      setError("Mật khẩu nhập lại không khớp.");
      return;
    }
    setBusy(true);
    try {
      if (mode === "login") await login(email, password);
      else await register(email, password);
      router.push(target);
    } catch (err) {
      setError(errorMessage(err, mode === "login" ? "Đăng nhập không thành công." : "Đăng ký không thành công."));
    } finally {
      setBusy(false);
    }
  };

  if (status === "loading") return <p className="muted">Đang tải...</p>;

  if (status === "signed-in" && user) {
    return (
      <div className="auth card stack">
        <h1>Bạn đã đăng nhập</h1>
        <p className="muted" style={{ margin: 0 }}>
          Tài khoản: <strong>{user.email}</strong>
        </p>
        <div className="row" style={{ flexWrap: "wrap" }}>
          <Link href="/builder" className="btn btn-primary">
            Vào build routine
          </Link>
          <button type="button" className="btn" onClick={() => logout()}>
            Đăng xuất
          </button>
        </div>
      </div>
    );
  }

  return (
    <form className="auth card stack" onSubmit={submit} noValidate>
      <div className="tabs" role="tablist" aria-label="Đăng nhập hoặc đăng ký">
        {(["login", "register"] as const).map((m) => (
          <button
            key={m}
            type="button"
            role="tab"
            aria-selected={mode === m}
            className="tab"
            onClick={() => setMode(m)}
          >
            {m === "login" ? "Đăng nhập" : "Đăng ký"}
          </button>
        ))}
      </div>

      <p className="small muted" style={{ margin: 0 }}>
        {mode === "login"
          ? "Đăng nhập để lưu profile và routine, mở lại trên máy khác vẫn còn."
          : "Tạo tài khoản bằng email. Mật khẩu cần ít nhất 8 ký tự."}
      </p>

      <label className="field">
        Email
        <input
          className="input"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
      </label>
      <label className="field">
        Mật khẩu
        <input
          className="input"
          type="password"
          autoComplete={mode === "login" ? "current-password" : "new-password"}
          required
          minLength={mode === "register" ? 8 : undefined}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
      </label>
      {mode === "login" && (
        <Link href="/forgot-password" className="small" style={{ alignSelf: "flex-end", marginTop: -6 }}>
          Quên mật khẩu?
        </Link>
      )}
      {mode === "register" && (
        <label className="field">
          Nhập lại mật khẩu
          <input
            className="input"
            type="password"
            autoComplete="new-password"
            required
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
          />
        </label>
      )}

      {error && (
        <p className="notice notice-bad" role="alert">
          {error}
        </p>
      )}

      <button type="submit" className="btn btn-primary" disabled={busy || !email || !password}>
        {busy ? "Đang xử lý..." : mode === "login" ? "Đăng nhập" : "Tạo tài khoản"}
      </button>

      <div className="or-divider" aria-hidden="true">
        <span>hoặc</span>
      </div>
      <GoogleSignIn onSuccess={() => router.push(target)} onError={setError} />
    </form>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<p className="muted">Đang tải...</p>}>
      <LoginForm />
    </Suspense>
  );
}
