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
import { useI18n } from "@/lib/i18n";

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
  const { t, pick } = useI18n();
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
      <Section step={n(1)} title={t("Loại da của bạn", "Your skin type")} description={t("Chọn kiểu giống da bạn nhất vào giữa ngày.", "Pick what your skin is most like by midday.")}>
        <ChoiceCards
          name="skin_type"
          value={profile.skin_type}
          onChange={(v) => update({ skin_type: v as Profile["skin_type"] })}
          options={meta.skin_types.map((o) => ({ ...o, hint: SKIN_HINTS[o.value] && pick(SKIN_HINTS[o.value]) }))}
        />
      </Section>

      <Section step={n(2)} title={t("Da bạn có nhạy cảm không?", "Is your skin sensitive?")}>
        <ChoiceCards
          name="sensitivity"
          columns={3}
          value={profile.sensitivity}
          onChange={(v) => update({ sensitivity: v as Profile["sensitivity"] })}
          options={meta.sensitivities.map((o) => ({ ...o, hint: SENSITIVITY_HINTS[o.value] && pick(SENSITIVITY_HINTS[o.value]) }))}
        />
      </Section>

      <Section step={n(3)} title={t("Bạn đang lo lắng điều gì?", "What are your concerns?")} description={t("Chọn bao nhiêu cũng được.", "Pick as many as you like.")}>
        <ToggleChips label={t("Mối lo", "Concerns")} options={meta.concerns} selected={profile.concerns} onToggle={toggleConcern} />
      </Section>

      <Section step={n(4)} title={t("Kinh nghiệm dùng hoạt chất", "Experience with actives")} description={t("Dùng để đặt ngưỡng kích ứng và số tối dùng hoạt chất mạnh.", "Sets your irritation limit and how many nights of strong actives suit you.")}>
        <ChoiceCards
          name="experience"
          columns={3}
          value={profile.experience}
          onChange={(v) => update({ experience: v as Profile["experience"] })}
          options={meta.experiences.map((o) => ({ ...o, hint: EXPERIENCE_HINTS[o.value] && pick(EXPERIENCE_HINTS[o.value]) }))}
        />
      </Section>

      <Section step={n(5)} title={t("Ngân sách và sở thích", "Budget and preferences")}>
        <div className="grid max-w-md gap-2">
          <Label htmlFor="budget">{t("Tổng ngân sách cho cả routine", "Total budget for the routine")}</Label>
          <Input
            id="budget"
            type="number"
            min={0}
            step={50000}
            inputMode="numeric"
            placeholder={t("Để trống nếu không giới hạn", "Leave empty for no limit")}
            className="num h-10"
            value={profile.budget_vnd ?? ""}
            onChange={(e) => update({ budget_vnd: e.target.value === "" ? null : Math.max(0, Number(e.target.value)) })}
          />
        </div>
        <ToggleChips
          label={t("Ngân sách gợi ý", "Suggested budgets")}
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
          {t("Tôi muốn tránh sản phẩm có hương liệu", "I want to avoid fragranced products")}
        </Label>
      </Section>
    </div>
  );
}
