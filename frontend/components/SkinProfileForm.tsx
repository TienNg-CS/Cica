"use client";

// The skin profile fields, shared by the quiz and the account page.

import type { ReactNode } from "react";

import { ChoiceCards, ToggleChips } from "@/components/Choices";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatVnd } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import { BUDGET_PRESETS, EXPERIENCE_HINTS, SENSITIVITY_HINTS, SKIN_HINTS } from "@/lib/profileHints";
import type { Concern, Profile } from "@/lib/types";
import { cn } from "@/lib/utils";

function Section({
  step,
  title,
  description,
  children,
}: {
  step?: number;
  title: string;
  description?: string;
  children: ReactNode;
}) {
  return (
    <fieldset className="grid min-w-0 gap-3">
      <legend className="mb-3 flex items-start gap-3">
        {step !== undefined && (
          <span className="num mt-0.5 grid size-6 shrink-0 place-items-center rounded-full bg-primary text-xs font-bold text-primary-foreground">
            {step}
          </span>
        )}
        <span>
          <span className="block font-semibold">{title}</span>
          {description && <span className="block text-sm text-muted-foreground">{description}</span>}
        </span>
      </legend>
      {children}
    </fieldset>
  );
}

export function SkinProfileForm({
  profile,
  onChange,
  numbered = false,
  className,
}: {
  profile: Profile;
  onChange: (profile: Profile) => void;
  /** Number the sections (the quiz is a sequence of questions). */
  numbered?: boolean;
  className?: string;
}) {
  const { meta } = useMeta();
  if (!meta) return null;

  const update = (patch: Partial<Profile>) => onChange({ ...profile, ...patch });
  const toggleConcern = (c: string) =>
    update({
      concerns: profile.concerns.includes(c as Concern)
        ? profile.concerns.filter((x) => x !== c)
        : [...profile.concerns, c as Concern],
    });
  const n = (i: number) => (numbered ? i : undefined);

  return (
    <div className={cn("grid gap-9", className)}>
      <Section step={n(1)} title="Loại da của bạn" description="Chọn kiểu giống da bạn nhất vào giữa ngày.">
        <ChoiceCards
          name="skin_type"
          value={profile.skin_type}
          onChange={(v) => update({ skin_type: v as Profile["skin_type"] })}
          options={meta.skin_types.map((o) => ({ ...o, hint: SKIN_HINTS[o.value] }))}
        />
      </Section>

      <Section step={n(2)} title="Da bạn có nhạy cảm không?">
        <ChoiceCards
          name="sensitivity"
          columns={3}
          value={profile.sensitivity}
          onChange={(v) => update({ sensitivity: v as Profile["sensitivity"] })}
          options={meta.sensitivities.map((o) => ({ ...o, hint: SENSITIVITY_HINTS[o.value] }))}
        />
      </Section>

      <Section step={n(3)} title="Bạn đang lo lắng điều gì?" description="Chọn bao nhiêu cũng được.">
        <ToggleChips label="Mối lo" options={meta.concerns} selected={profile.concerns} onToggle={toggleConcern} />
      </Section>

      <Section step={n(4)} title="Kinh nghiệm dùng hoạt chất" description="Dùng để đặt ngưỡng kích ứng và số tối dùng hoạt chất mạnh.">
        <ChoiceCards
          name="experience"
          columns={3}
          value={profile.experience}
          onChange={(v) => update({ experience: v as Profile["experience"] })}
          options={meta.experiences.map((o) => ({ ...o, hint: EXPERIENCE_HINTS[o.value] }))}
        />
      </Section>

      <Section step={n(5)} title="Ngân sách và sở thích">
        <div className="grid max-w-md gap-2">
          <Label htmlFor="budget">Tổng ngân sách cho cả routine</Label>
          <Input
            id="budget"
            type="number"
            min={0}
            step={50000}
            inputMode="numeric"
            placeholder="Để trống nếu không giới hạn"
            className="num h-10"
            value={profile.budget_vnd ?? ""}
            onChange={(e) => update({ budget_vnd: e.target.value === "" ? null : Math.max(0, Number(e.target.value)) })}
          />
        </div>
        <ToggleChips
          label="Ngân sách gợi ý"
          options={BUDGET_PRESETS.map((b) => ({ value: String(b), label: formatVnd(b) }))}
          selected={profile.budget_vnd ? [String(profile.budget_vnd)] : []}
          onToggle={(v) => update({ budget_vnd: profile.budget_vnd === Number(v) ? null : Number(v) })}
        />
        <Label htmlFor="avoid-fragrance" className="mt-2 flex w-fit cursor-pointer items-center gap-2.5 font-normal">
          <Checkbox
            id="avoid-fragrance"
            checked={profile.avoid_fragrance}
            onCheckedChange={(v) => update({ avoid_fragrance: v === true })}
          />
          Tôi muốn tránh sản phẩm có hương liệu
        </Label>
      </Section>
    </div>
  );
}
