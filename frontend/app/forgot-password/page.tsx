"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { api, errorMessage } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const res = await api.forgotPassword(email);
      setSent(res.message);
    } catch (err) {
      setError(errorMessage(err, "Không gửi được yêu cầu."));
    } finally {
      setBusy(false);
    }
  };

  if (sent) {
    return (
      <div className="auth card stack">
        <h1>Kiểm tra email của bạn</h1>
        <p className="muted" style={{ margin: 0 }}>
          {sent}
        </p>
        <p className="small muted" style={{ margin: 0 }}>
          Không thấy email? Hãy xem thư mục Spam, hoặc gửi lại sau vài phút.
        </p>
        <div className="row" style={{ flexWrap: "wrap" }}>
          <button type="button" className="btn" onClick={() => setSent(null)}>
            Gửi lại
          </button>
          <Link href="/login" className="btn btn-primary">
            Về trang đăng nhập
          </Link>
        </div>
      </div>
    );
  }

  return (
    <form className="auth card stack" onSubmit={submit} noValidate>
      <h1>Quên mật khẩu</h1>
      <p className="small muted" style={{ margin: 0 }}>
        Nhập email bạn dùng để đăng ký. Chúng tôi sẽ gửi một liên kết để đặt mật khẩu mới.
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
      {error && (
        <p className="notice notice-bad" role="alert">
          {error}
        </p>
      )}
      <button type="submit" className="btn btn-primary" disabled={busy || !email.trim()}>
        {busy ? "Đang gửi..." : "Gửi liên kết đặt lại"}
      </button>
      <Link href="/login" className="small" style={{ alignSelf: "center" }}>
        Quay lại đăng nhập
      </Link>
    </form>
  );
}
