"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";

import { api, errorMessage } from "@/lib/api";

function ResetForm() {
  const token = useSearchParams().get("token") ?? "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (password !== confirm) {
      setError("Mật khẩu nhập lại không khớp.");
      return;
    }
    setBusy(true);
    try {
      await api.resetPassword(token, password);
      setDone(true);
    } catch (err) {
      setError(errorMessage(err, "Không đặt lại được mật khẩu."));
    } finally {
      setBusy(false);
    }
  };

  if (!token) {
    return (
      <div className="auth card stack">
        <h1>Liên kết không hợp lệ</h1>
        <p className="muted" style={{ margin: 0 }}>
          Liên kết đặt lại mật khẩu bị thiếu hoặc sai. Hãy yêu cầu một liên kết mới.
        </p>
        <Link href="/forgot-password" className="btn btn-primary">
          Yêu cầu liên kết mới
        </Link>
      </div>
    );
  }

  if (done) {
    return (
      <div className="auth card stack">
        <h1>Đã đặt mật khẩu mới</h1>
        <p className="muted" style={{ margin: 0 }}>
          Vì lý do bảo mật, bạn đã được đăng xuất khỏi mọi thiết bị. Hãy đăng nhập lại bằng mật khẩu mới.
        </p>
        <Link href="/login" className="btn btn-primary">
          Đăng nhập
        </Link>
      </div>
    );
  }

  return (
    <form className="auth card stack" onSubmit={submit} noValidate>
      <h1>Đặt mật khẩu mới</h1>
      <p className="small muted" style={{ margin: 0 }}>
        Mật khẩu cần ít nhất 8 ký tự.
      </p>
      <label className="field">
        Mật khẩu mới
        <input
          className="input"
          type="password"
          autoComplete="new-password"
          required
          minLength={8}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
      </label>
      <label className="field">
        Nhập lại mật khẩu mới
        <input
          className="input"
          type="password"
          autoComplete="new-password"
          required
          value={confirm}
          onChange={(e) => setConfirm(e.target.value)}
        />
      </label>
      {error && (
        <p className="notice notice-bad" role="alert">
          {error}{" "}
          {error.includes("hết hạn") && <Link href="/forgot-password">Yêu cầu liên kết mới</Link>}
        </p>
      )}
      <button type="submit" className="btn btn-primary" disabled={busy || !password || !confirm}>
        {busy ? "Đang lưu..." : "Đặt mật khẩu mới"}
      </button>
    </form>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<p className="muted">Đang tải...</p>}>
      <ResetForm />
    </Suspense>
  );
}
