"use client";

// Hồ sơ da trong trang Tài khoản: xem và chỉnh sửa, lưu lên tài khoản (PUT /me/profile).

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

import { api, errorMessage, formatVnd } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useMeta } from "@/lib/meta";
import { saveProfile } from "@/lib/storage";
import { DEFAULT_PROFILE, type Concern, type Profile } from "@/lib/types";

const SKIN_HINTS: Record<string, string> = {
  oily: "Bóng dầu toàn mặt",
  dry: "Căng, dễ bong tróc",
  combination: "Dầu vùng chữ T",
  normal: "Cân bằng",
};
const BUDGET_PRESETS = [500_000, 1_000_000, 2_000_000, 3_000_000];

interface Props {
  profile: Profile | null;
  onSaved: (profile: Profile) => void;
}

export function SkinProfilePanel({ profile, onSaved }: Props) {
  const { token } = useAuth();
  const { meta, label } = useMeta();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<Profile>(profile ?? DEFAULT_PROFILE);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  // Start each edit from the latest saved profile.
  useEffect(() => {
    if (!editing) setDraft({ ...DEFAULT_PROFILE, ...profile });
  }, [profile, editing]);

  const update = (patch: Partial<Profile>) => setDraft((d) => ({ ...d, ...patch }));
  const toggleConcern = (c: Concern) =>
    update({ concerns: draft.concerns.includes(c) ? draft.concerns.filter((x) => x !== c) : [...draft.concerns, c] });

  const startEditing = () => {
    setSaved(false);
    setError(null);
    setEditing(true);
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setBusy(true);
    setError(null);
    try {
      const result = await api.putProfile(token, draft);
      saveProfile(result);
      onSaved(result);
      setEditing(false);
      setSaved(true);
    } catch (err) {
      setError(errorMessage(err, "Không lưu được hồ sơ da."));
    } finally {
      setBusy(false);
    }
  };

  if (!meta) return <p className="muted">Đang tải...</p>;

  if (!editing) {
    return (
      <section className="card stack">
        <div className="row" style={{ flexWrap: "wrap" }}>
          <h2 style={{ margin: 0 }}>Hồ sơ da</h2>
          <span className="spacer" />
          {profile && (
            <button type="button" className="btn btn-sm btn-primary" onClick={startEditing}>
              Chỉnh sửa
            </button>
          )}
        </div>
        {saved && (
          <p className="notice notice-good" role="status" style={{ margin: 0 }}>
            Đã lưu hồ sơ da. Điểm routine sẽ tính theo hồ sơ mới.
          </p>
        )}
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
          <div className="empty stack" style={{ alignItems: "center" }}>
            <span>Bạn chưa có hồ sơ da. Tạo hồ sơ để routine được chấm sát với làn da của bạn.</span>
            <div className="row" style={{ flexWrap: "wrap", justifyContent: "center" }}>
              <button type="button" className="btn btn-primary btn-sm" onClick={startEditing}>
                Tạo hồ sơ ngay
              </button>
              <Link href="/quiz" className="btn btn-sm">
                Làm quiz 1 phút
              </Link>
            </div>
          </div>
        )}
        <p className="small muted" style={{ margin: 0 }}>
          Hồ sơ da được dùng để chấm điểm trong <Link href="/builder">Routine builder</Link>.
        </p>
      </section>
    );
  }

  return (
    <form className="card stack" onSubmit={submit}>
      <h2 style={{ margin: 0 }}>Chỉnh sửa hồ sơ da</h2>

      <fieldset className="plain-fieldset">
        <legend className="field-legend">Loại da</legend>
        <div className="option-grid">
          {meta.skin_types.map((o) => (
            <label key={o.value} className="option-card">
              <input
                type="radio"
                name="skin_type"
                value={o.value}
                checked={draft.skin_type === o.value}
                onChange={() => update({ skin_type: o.value as Profile["skin_type"] })}
              />
              <strong>{o.label}</strong>
              <span>{SKIN_HINTS[o.value]}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <div className="form-grid">
        <label className="field">
          Độ nhạy cảm
          <select
            className="select"
            value={draft.sensitivity}
            onChange={(e) => update({ sensitivity: e.target.value as Profile["sensitivity"] })}
          >
            {meta.sensitivities.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Kinh nghiệm dùng hoạt chất
          <select
            className="select"
            value={draft.experience}
            onChange={(e) => update({ experience: e.target.value as Profile["experience"] })}
          >
            {meta.experiences.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <fieldset className="plain-fieldset">
        <legend className="field-legend">Mối lo (chọn nhiều)</legend>
        <div className="chips">
          {meta.concerns.map((o) => (
            <button
              key={o.value}
              type="button"
              className="chip"
              aria-pressed={draft.concerns.includes(o.value as Concern)}
              onClick={() => toggleConcern(o.value as Concern)}
            >
              {o.label}
            </button>
          ))}
        </div>
      </fieldset>

      <label className="field">
        Tổng ngân sách cho cả routine (để trống nếu không giới hạn)
        <input
          className="input"
          type="number"
          min={0}
          step={50000}
          inputMode="numeric"
          placeholder="Ví dụ: 1000000"
          value={draft.budget_vnd ?? ""}
          onChange={(e) => update({ budget_vnd: e.target.value === "" ? null : Math.max(0, Number(e.target.value)) })}
        />
      </label>
      <div className="chips">
        {BUDGET_PRESETS.map((b) => (
          <button key={b} type="button" className="chip" aria-pressed={draft.budget_vnd === b} onClick={() => update({ budget_vnd: b })}>
            {formatVnd(b)}
          </button>
        ))}
      </div>

      <label className="row small">
        <input
          type="checkbox"
          checked={draft.avoid_fragrance}
          onChange={(e) => update({ avoid_fragrance: e.target.checked })}
        />
        Tôi muốn tránh sản phẩm có hương liệu
      </label>

      <p className="small muted" style={{ margin: 0 }}>{meta.disclaimer}</p>

      {error && (
        <p className="notice notice-bad" role="alert" style={{ margin: 0 }}>
          {error}
        </p>
      )}

      <div className="row" style={{ flexWrap: "wrap" }}>
        <span className="spacer" />
        <button type="button" className="btn" onClick={() => setEditing(false)} disabled={busy}>
          Huỷ
        </button>
        <button type="submit" className="btn btn-primary" disabled={busy}>
          {busy ? "Đang lưu..." : "Lưu hồ sơ da"}
        </button>
      </div>
    </form>
  );
}
