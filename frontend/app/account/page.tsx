"use client";

// Trang tài khoản: giao diện mẫu. Email lấy từ tài khoản thật; hồ sơ da lấy từ profile đã lưu.
// Các mục khác (tên, ngày sinh, ảnh, đổi mật khẩu, tuỳ chọn) chưa có API, nút Lưu chỉ hiện thông báo.

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

import { api, formatVnd } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useMeta } from "@/lib/meta";
import { loadProfile } from "@/lib/storage";
import type { Profile } from "@/lib/types";

const SECTIONS = [
  { id: "info", label: "Thông tin cá nhân" },
  { id: "skin", label: "Hồ sơ da" },
  { id: "security", label: "Bảo mật" },
  { id: "prefs", label: "Tuỳ chọn" },
] as const;

type SectionId = (typeof SECTIONS)[number]["id"];

export default function AccountPage() {
  const { status, user, token, logout } = useAuth();
  const { label } = useMeta();
  const [section, setSection] = useState<SectionId>("info");
  const [profile, setProfile] = useState<Profile | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [info, setInfo] = useState({ name: "", birthday: "", gender: "", city: "" });
  const [prefs, setPrefs] = useState({ email: true, reminders: false, language: "vi" });

  useEffect(() => {
    setProfile(loadProfile());
    if (!token) return;
    api
      .getState(token)
      .then((s) => s.profile && setProfile(s.profile))
      .catch(() => undefined);
  }, [token]);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 2500);
    return () => clearTimeout(t);
  }, [toast]);

  const mockSave = (e: FormEvent) => {
    e.preventDefault();
    setToast("Giao diện mẫu: mục này chưa được lưu lên máy chủ.");
  };

  if (status === "loading") return <p className="muted">Đang tải...</p>;

  if (status !== "signed-in" || !user) {
    return (
      <div className="auth card stack" style={{ textAlign: "center" }}>
        <h1>Tài khoản</h1>
        <p className="muted" style={{ margin: 0 }}>
          Đăng nhập để xem và chỉnh thông tin tài khoản, hồ sơ da của bạn.
        </p>
        <Link href="/login?next=/account" className="btn btn-primary">
          Đăng nhập
        </Link>
      </div>
    );
  }

  const initials = (info.name || user.email).trim().slice(0, 1).toUpperCase();

  return (
    <div className="stack">
      <div className="account-head card">
        <div className="avatar" aria-hidden="true">
          {initials}
        </div>
        <div style={{ minWidth: 0 }}>
          <h1 style={{ margin: 0 }}>{info.name || "Tài khoản của bạn"}</h1>
          <div className="muted small account-email-full">{user.email}</div>
        </div>
        <span className="spacer" />
        <button type="button" className="btn btn-sm" disabled title="Giao diện mẫu">
          Đổi ảnh đại diện
        </button>
      </div>

      <div className="account-layout">
        <nav className="account-nav card" aria-label="Mục tài khoản">
          {SECTIONS.map((s) => (
            <button
              key={s.id}
              type="button"
              aria-current={section === s.id ? "page" : undefined}
              onClick={() => setSection(s.id)}
            >
              {s.label}
            </button>
          ))}
          <button type="button" className="danger" onClick={() => logout()}>
            Đăng xuất
          </button>
        </nav>

        <div className="account-body">
          {section === "info" && (
            <form className="card stack" onSubmit={mockSave}>
              <h2>Thông tin cá nhân</h2>
              <div className="form-grid">
                <label className="field">
                  Tên hiển thị
                  <input
                    className="input"
                    value={info.name}
                    placeholder="Ví dụ: Ngọc Anh"
                    onChange={(e) => setInfo({ ...info, name: e.target.value })}
                  />
                </label>
                <label className="field">
                  Email
                  <input className="input" value={user.email} readOnly disabled />
                </label>
                <label className="field">
                  Ngày sinh
                  <input
                    className="input"
                    type="date"
                    value={info.birthday}
                    onChange={(e) => setInfo({ ...info, birthday: e.target.value })}
                  />
                </label>
                <label className="field">
                  Giới tính
                  <select
                    className="select"
                    value={info.gender}
                    onChange={(e) => setInfo({ ...info, gender: e.target.value })}
                  >
                    <option value="">Không muốn trả lời</option>
                    <option value="female">Nữ</option>
                    <option value="male">Nam</option>
                    <option value="other">Khác</option>
                  </select>
                </label>
                <label className="field form-wide">
                  Tỉnh / thành phố
                  <input
                    className="input"
                    value={info.city}
                    placeholder="Ví dụ: TP. Hồ Chí Minh"
                    onChange={(e) => setInfo({ ...info, city: e.target.value })}
                  />
                </label>
              </div>
              <div className="row">
                <span className="spacer" />
                <button type="submit" className="btn btn-primary">
                  Lưu thay đổi
                </button>
              </div>
            </form>
          )}

          {section === "skin" && (
            <section className="card stack">
              <div className="row">
                <h2 style={{ margin: 0 }}>Hồ sơ da</h2>
                <span className="spacer" />
                <Link href="/quiz" className="btn btn-sm">
                  {profile ? "Làm lại quiz" : "Làm quiz"}
                </Link>
              </div>
              {profile ? (
                <dl className="summary">
                  <div>
                    <dt>Loại da</dt>
                    <dd>{label("skin_types", profile.skin_type)}</dd>
                  </div>
                  <div>
                    <dt>Độ nhạy cảm</dt>
                    <dd>{label("sensitivities", profile.sensitivity)}</dd>
                  </div>
                  <div>
                    <dt>Kinh nghiệm</dt>
                    <dd>{label("experiences", profile.experience)}</dd>
                  </div>
                  <div>
                    <dt>Ngân sách</dt>
                    <dd>{profile.budget_vnd ? formatVnd(profile.budget_vnd) : "Không giới hạn"}</dd>
                  </div>
                  <div className="form-wide">
                    <dt>Mối lo</dt>
                    <dd>
                      {profile.concerns.length ? (
                        <span className="chips">
                          {profile.concerns.map((c) => (
                            <span key={c} className="tag tag-active">
                              {label("concerns", c)}
                            </span>
                          ))}
                        </span>
                      ) : (
                        "Chưa chọn"
                      )}
                    </dd>
                  </div>
                  <div className="form-wide">
                    <dt>Hương liệu</dt>
                    <dd>{profile.avoid_fragrance ? "Muốn tránh" : "Không bận tâm"}</dd>
                  </div>
                </dl>
              ) : (
                <p className="empty">Bạn chưa có hồ sơ da. Làm quiz 1 phút để routine được chấm sát hơn.</p>
              )}
              <p className="small muted" style={{ margin: 0 }}>
                Hồ sơ da cũng chỉnh được trực tiếp trong <Link href="/builder">Build routine</Link>.
              </p>
            </section>
          )}

          {section === "security" && (
            <form className="card stack" onSubmit={mockSave}>
              <h2>Đổi mật khẩu</h2>
              <div className="form-grid">
                <label className="field form-wide">
                  Mật khẩu hiện tại
                  <input className="input" type="password" autoComplete="current-password" />
                </label>
                <label className="field">
                  Mật khẩu mới
                  <input className="input" type="password" autoComplete="new-password" />
                </label>
                <label className="field">
                  Nhập lại mật khẩu mới
                  <input className="input" type="password" autoComplete="new-password" />
                </label>
              </div>
              <div className="row">
                <span className="spacer" />
                <button type="submit" className="btn btn-primary">
                  Đổi mật khẩu
                </button>
              </div>
              <hr className="divider" />
              <h3>Xoá tài khoản</h3>
              <p className="small muted" style={{ margin: 0 }}>
                Xoá vĩnh viễn tài khoản cùng hồ sơ da và routine đã lưu.
              </p>
              <div>
                <button type="button" className="btn btn-danger" onClick={() => setToast("Giao diện mẫu: chưa xoá được tài khoản.")}>
                  Xoá tài khoản
                </button>
              </div>
            </form>
          )}

          {section === "prefs" && (
            <form className="card stack" onSubmit={mockSave}>
              <h2>Tuỳ chọn</h2>
              <label className="toggle">
                <input type="checkbox" checked={prefs.email} onChange={(e) => setPrefs({ ...prefs, email: e.target.checked })} />
                <span>
                  <strong>Nhận email gợi ý</strong>
                  <span className="small muted">Sản phẩm mới hợp với hồ sơ da của bạn</span>
                </span>
              </label>
              <label className="toggle">
                <input
                  type="checkbox"
                  checked={prefs.reminders}
                  onChange={(e) => setPrefs({ ...prefs, reminders: e.target.checked })}
                />
                <span>
                  <strong>Nhắc lịch routine</strong>
                  <span className="small muted">Nhắc dùng hoạt chất theo ngày trong tuần</span>
                </span>
              </label>
              <label className="field" style={{ maxWidth: 260 }}>
                Ngôn ngữ
                <select className="select" value={prefs.language} onChange={(e) => setPrefs({ ...prefs, language: e.target.value })}>
                  <option value="vi">Tiếng Việt</option>
                  <option value="en">English</option>
                </select>
              </label>
              <div className="row">
                <span className="spacer" />
                <button type="submit" className="btn btn-primary">
                  Lưu tuỳ chọn
                </button>
              </div>
            </form>
          )}
        </div>
      </div>

      {toast && (
        <div className="toast" role="status">
          {toast}
        </div>
      )}
    </div>
  );
}
