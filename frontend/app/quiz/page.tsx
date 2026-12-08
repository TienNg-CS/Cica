"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { Disclaimer } from "@/components/SiteChrome";
import { api, formatVnd } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useMeta } from "@/lib/meta";
import { loadProfile, loadRoutine, saveProfile } from "@/lib/storage";
import { DEFAULT_PROFILE, type Concern, type Profile } from "@/lib/types";

const SKIN_HINTS: Record<string, string> = {
  oily: "Bóng dầu toàn mặt, lỗ chân lông to",
  dry: "Căng, dễ bong tróc, ít dầu",
  combination: "Dầu vùng chữ T, má thường hoặc khô",
  normal: "Cân bằng, ít khi khó chịu",
};
const SENSITIVITY_HINTS: Record<string, string> = {
  low: "Hiếm khi đỏ rát khi đổi sản phẩm",
  medium: "Thỉnh thoảng châm chích, ửng đỏ",
  high: "Dễ đỏ, rát, nổi mẩn với sản phẩm mới",
};
const EXPERIENCE_HINTS: Record<string, string> = {
  beginner: "Chủ yếu rửa mặt, dưỡng ẩm, chống nắng",
  intermediate: "Đã dùng serum, BHA hoặc vitamin C",
  advanced: "Quen dùng retinoid, acid đều đặn",
};
const BUDGET_PRESETS = [500_000, 1_000_000, 2_000_000, 3_000_000];

export default function QuizPage() {
  const router = useRouter();
  const { meta, error } = useMeta();
  const { token } = useAuth();
  const [saving, setSaving] = useState(false);
  const [profile, setProfile] = useState<Profile>(DEFAULT_PROFILE);

  useEffect(() => {
    const saved = loadProfile();
    if (saved) setProfile({ ...DEFAULT_PROFILE, ...saved });
    if (!token) return;
    let cancelled = false;
    api
      .getState(token)
      .then((state) => {
        if (!cancelled && state.profile) setProfile({ ...DEFAULT_PROFILE, ...state.profile });
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [token]);

  const update = (patch: Partial<Profile>) => setProfile((p) => ({ ...p, ...patch }));
  const toggleConcern = (c: Concern) =>
    update({
      concerns: profile.concerns.includes(c) ? profile.concerns.filter((x) => x !== c) : [...profile.concerns, c],
    });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    saveProfile(profile);
    if (token) {
      setSaving(true);
      try {
        // Keep the routine already saved on the account; only the profile changes here.
        const current = await api.getState(token);
        await api.putState(token, { profile, routine: current.routine ?? loadRoutine() });
      } catch {
        // The builder retries syncing; the profile is already saved in this browser.
      } finally {
        setSaving(false);
      }
    }
    router.push("/builder");
  };

  if (error) {
    return <p className="notice notice-bad">Không kết nối được tới máy chủ. Hãy kiểm tra backend đang chạy.</p>;
  }
  if (!meta) {
    return <p className="muted">Đang tải...</p>;
  }

  return (
    <form className="quiz stack" onSubmit={submit}>
      <div>
        <h1>Quiz làn da</h1>
        <p className="muted">Trả lời vài câu để điểm routine sát với làn da của bạn. Bạn có thể sửa lại bất cứ lúc nào.</p>
      </div>
      <Disclaimer />

      <fieldset className="card">
        <legend>1. Loại da của bạn</legend>
        <div className="option-grid">
          {meta.skin_types.map((o) => (
            <label key={o.value} className="option-card">
              <input
                type="radio"
                name="skin_type"
                value={o.value}
                checked={profile.skin_type === o.value}
                onChange={() => update({ skin_type: o.value as Profile["skin_type"] })}
              />
              <strong>{o.label}</strong>
              <span>{SKIN_HINTS[o.value]}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="card">
        <legend>2. Da bạn có nhạy cảm không?</legend>
        <div className="option-grid">
          {meta.sensitivities.map((o) => (
            <label key={o.value} className="option-card">
              <input
                type="radio"
                name="sensitivity"
                value={o.value}
                checked={profile.sensitivity === o.value}
                onChange={() => update({ sensitivity: o.value as Profile["sensitivity"] })}
              />
              <strong>{o.label}</strong>
              <span>{SENSITIVITY_HINTS[o.value]}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="card">
        <legend>3. Bạn đang lo lắng điều gì? (chọn nhiều)</legend>
        <div className="chips" style={{ marginTop: 8 }}>
          {meta.concerns.map((o) => (
            <button
              key={o.value}
              type="button"
              className="chip"
              aria-pressed={profile.concerns.includes(o.value as Concern)}
              onClick={() => toggleConcern(o.value as Concern)}
            >
              {o.label}
            </button>
          ))}
        </div>
      </fieldset>

      <fieldset className="card">
        <legend>4. Kinh nghiệm dùng hoạt chất</legend>
        <div className="option-grid">
          {meta.experiences.map((o) => (
            <label key={o.value} className="option-card">
              <input
                type="radio"
                name="experience"
                value={o.value}
                checked={profile.experience === o.value}
                onChange={() => update({ experience: o.value as Profile["experience"] })}
              />
              <strong>{o.label}</strong>
              <span>{EXPERIENCE_HINTS[o.value]}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="card stack">
        <legend>5. Ngân sách và sở thích</legend>
        <label className="small">
          Tổng ngân sách cho cả routine (để trống nếu không giới hạn)
          <input
            className="input"
            type="number"
            min={0}
            step={50000}
            inputMode="numeric"
            placeholder="Ví dụ: 1000000"
            value={profile.budget_vnd ?? ""}
            onChange={(e) => update({ budget_vnd: e.target.value === "" ? null : Math.max(0, Number(e.target.value)) })}
          />
        </label>
        <div className="chips">
          {BUDGET_PRESETS.map((b) => (
            <button
              key={b}
              type="button"
              className="chip"
              aria-pressed={profile.budget_vnd === b}
              onClick={() => update({ budget_vnd: b })}
            >
              {formatVnd(b)}
            </button>
          ))}
        </div>
        <label className="row small">
          <input
            type="checkbox"
            checked={profile.avoid_fragrance}
            onChange={(e) => update({ avoid_fragrance: e.target.checked })}
          />
          Tôi muốn tránh sản phẩm có hương liệu
        </label>
      </fieldset>

      <div className="row">
        <span className="spacer" />
        <button type="submit" className="btn btn-primary" disabled={saving}>
          {saving ? "Đang lưu..." : "Lưu và build routine"}
        </button>
      </div>
    </form>
  );
}
