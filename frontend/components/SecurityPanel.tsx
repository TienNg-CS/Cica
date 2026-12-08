"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";

interface Props {
  onDeleteRequested: () => void;
}

export function SecurityPanel({ onDeleteRequested }: Props) {
  const { user, token, refresh } = useAuth();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!user || !token) return null;
  const hasPassword = user.has_password;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    if (next !== confirm) {
      setError("Mật khẩu mới nhập lại không khớp.");
      return;
    }
    setBusy(true);
    try {
      await api.changePassword(token, hasPassword ? current : null, next);
      await refresh();
      setCurrent("");
      setNext("");
      setConfirm("");
      setSuccess(
        hasPassword
          ? "Đã đổi mật khẩu. Các thiết bị khác đã được đăng xuất."
          : "Đã đặt mật khẩu. Từ giờ bạn đăng nhập được bằng email và mật khẩu.",
      );
    } catch (err) {
      setError(errorMessage(err, "Không đổi được mật khẩu."));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="stack">
      <form className="card stack" onSubmit={submit} noValidate>
        <h2>{hasPassword ? "Đổi mật khẩu" : "Đặt mật khẩu"}</h2>
        {!hasPassword && (
          <p className="small muted" style={{ margin: 0 }}>
            Tài khoản này đang đăng nhập bằng Google. Đặt thêm mật khẩu để đăng nhập được bằng email.
          </p>
        )}
        <div className="form-grid">
          {hasPassword && (
            <label className="field form-wide">
              Mật khẩu hiện tại
              <input
                className="input"
                type="password"
                autoComplete="current-password"
                value={current}
                onChange={(e) => setCurrent(e.target.value)}
              />
            </label>
          )}
          <label className="field">
            Mật khẩu mới
            <input
              className="input"
              type="password"
              autoComplete="new-password"
              minLength={8}
              value={next}
              onChange={(e) => setNext(e.target.value)}
            />
          </label>
          <label className="field">
            Nhập lại mật khẩu mới
            <input
              className="input"
              type="password"
              autoComplete="new-password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
            />
          </label>
        </div>
        {error && (
          <p className="notice notice-bad" role="alert" style={{ margin: 0 }}>
            {error}
          </p>
        )}
        {success && (
          <p className="notice notice-good" role="status" style={{ margin: 0 }}>
            {success}
          </p>
        )}
        <div className="row" style={{ flexWrap: "wrap" }}>
          {hasPassword && (
            <Link href="/forgot-password" className="small">
              Quên mật khẩu hiện tại?
            </Link>
          )}
          <span className="spacer" />
          <button
            type="submit"
            className="btn btn-primary"
            disabled={busy || !next || !confirm || (hasPassword && !current)}
          >
            {busy ? "Đang lưu..." : hasPassword ? "Đổi mật khẩu" : "Đặt mật khẩu"}
          </button>
        </div>
      </form>

      <section className="card stack">
        <h2>Phương thức đăng nhập</h2>
        <ul className="login-methods">
          <li>
            <span>Email và mật khẩu</span>
            <span className={`tag ${hasPassword ? "tag-active" : ""}`}>{hasPassword ? "Đang bật" : "Chưa đặt"}</span>
          </li>
          <li>
            <span>Google</span>
            <span className={`tag ${user.has_google ? "tag-active" : ""}`}>
              {user.has_google ? "Đã liên kết" : "Chưa liên kết"}
            </span>
          </li>
        </ul>
        {!user.has_google && (
          <p className="small muted" style={{ margin: 0 }}>
            Đăng xuất rồi chọn "Tiếp tục với Google" bằng tài khoản Google có cùng email để liên kết.
          </p>
        )}
      </section>

      <section className="card stack">
        <h2>Xoá tài khoản</h2>
        <p className="small muted" style={{ margin: 0 }}>
          Xoá vĩnh viễn tài khoản cùng hồ sơ da và routine đã lưu.
        </p>
        <div>
          <button type="button" className="btn btn-danger" onClick={onDeleteRequested}>
            Xoá tài khoản
          </button>
        </div>
      </section>
    </div>
  );
}
