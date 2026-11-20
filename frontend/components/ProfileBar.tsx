"use client";

import Link from "next/link";

import { useMeta } from "@/lib/meta";
import type { Concern, Profile } from "@/lib/types";

interface Props {
  profile: Profile;
  onChange: (profile: Profile) => void;
  fromQuiz: boolean;
}

export function ProfileBar({ profile, onChange, fromQuiz }: Props) {
  const { meta } = useMeta();
  if (!meta) return null;

  const update = (patch: Partial<Profile>) => onChange({ ...profile, ...patch });
  const toggleConcern = (c: Concern) =>
    update({
      concerns: profile.concerns.includes(c) ? profile.concerns.filter((x) => x !== c) : [...profile.concerns, c],
    });

  return (
    <section className="card stack" aria-labelledby="profile-heading">
      <div className="row">
        <h2 id="profile-heading" style={{ margin: 0 }}>
          Profile da
        </h2>
        <span className="spacer" />
        {!fromQuiz && (
          <Link href="/quiz" className="btn btn-sm">
            Làm quiz
          </Link>
        )}
      </div>
      <p className="small muted" style={{ margin: 0 }}>
        Đổi bất kỳ mục nào, điểm sẽ tính lại ngay.
      </p>
      <div className="profile-bar">
        <label>
          Loại da
          <select
            className="select"
            value={profile.skin_type}
            onChange={(e) => update({ skin_type: e.target.value as Profile["skin_type"] })}
          >
            {meta.skin_types.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Độ nhạy cảm
          <select
            className="select"
            value={profile.sensitivity}
            onChange={(e) => update({ sensitivity: e.target.value as Profile["sensitivity"] })}
          >
            {meta.sensitivities.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Kinh nghiệm
          <select
            className="select"
            value={profile.experience}
            onChange={(e) => update({ experience: e.target.value as Profile["experience"] })}
          >
            {meta.experiences.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Ngân sách (đ)
          <input
            className="input"
            type="number"
            min={0}
            step={50000}
            inputMode="numeric"
            placeholder="Không giới hạn"
            value={profile.budget_vnd ?? ""}
            onChange={(e) => update({ budget_vnd: e.target.value === "" ? null : Math.max(0, Number(e.target.value)) })}
          />
        </label>
      </div>
      <div className="chips" aria-label="Mối lo">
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
      <label className="row small">
        <input
          type="checkbox"
          checked={profile.avoid_fragrance}
          onChange={(e) => update({ avoid_fragrance: e.target.checked })}
        />
        Tránh hương liệu
      </label>
    </section>
  );
}
