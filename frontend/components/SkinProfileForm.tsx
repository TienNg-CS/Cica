"use client";

// The skin profile fields, shared by the quiz and the account page.

import {
  AirVentIcon,
  BlendIcon,
  BrushIcon,
  CircleOffIcon,
  PaletteIcon,
  SparkleIcon,
  SunIcon,
  WindIcon,
  DropletsIcon,
  FlaskConicalIcon,
  RocketIcon,
  ShieldAlertIcon,
  ShieldCheckIcon,
  ShieldIcon,
  SmileIcon,
  SnowflakeIcon,
  SproutIcon,
  type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";

import { AllergyFields } from "@/components/AllergyFields";
import { ChoiceCards, ToggleChips } from "@/components/Choices";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatVnd } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import { BUDGET_PRESETS, EXPERIENCE_HINTS, MAKEUP_HINTS, SENSITIVITY_HINTS, SKIN_HINTS, WEATHER_HINTS } from "@/lib/profileHints";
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

// Icons for the single-choice options, so each card can be recognised at a glance.
const OPTION_ICONS: Record<string, LucideIcon> = {
  oily: DropletsIcon,
  dry: SnowflakeIcon,
  combination: BlendIcon,
  normal: SmileIcon,
  low: ShieldCheckIcon,
  medium: ShieldIcon,
  high: ShieldAlertIcon,
  beginner: SproutIcon,
  intermediate: FlaskConicalIcon,
  advanced: RocketIcon,
  hot_humid: SunIcon,
  ac_office: AirVentIcon,
  cold_dry: WindIcon,
  none: CircleOffIcon,
  sometimes: SparkleIcon,
  daily: BrushIcon,
  heavy: PaletteIcon,
};

export type ProfileSectionId = "skin_type" | "sensitivity" | "weather" | "makeup" | "concerns" | "experience" | "budget" | "allergies";

export interface ProfileSection {
  id: ProfileSectionId;
  title: string;
  description?: string;
  /** One tap answers it, so the quiz can move on by itself. */
  single: boolean;
  /** The current answer in a few words, for the quiz summary. */
  summary: string;
  body: ReactNode;
}

/**
 * The skin profile questions, in order. The account page shows them all at once
 * (SkinProfileForm); the quiz shows them one at a time.
 */
export function useProfileSections(
  profile: Profile,
  onChange: (profile: Profile) => void,
  size: "md" | "lg" = "md",
  /** One-choice questions to show with nothing picked yet: a first quiz should not answer for the person. */
  unpicked: (id: ProfileSectionId) => boolean = () => false,
): ProfileSection[] {
  const { meta } = useMeta();
  const { t, pick } = useI18n();
  if (!meta) return [];

  const update = (patch: Partial<Profile>) => onChange({ ...profile, ...patch });
  const toggleConcern = (c: string) =>
    update({
      concerns: profile.concerns.includes(c as Concern)
        ? profile.concerns.filter((x) => x !== c)
        : [...profile.concerns, c as Concern],
    });
  const withExtras = (options: { value: string; label: string }[], hints: Record<string, Parameters<typeof pick>[0]>) =>
    options.map((o) => ({ ...o, hint: hints[o.value] && pick(hints[o.value]), icon: OPTION_ICONS[o.value] }));
  const labelOf = (options: { value: string; label: string }[], v: string) => options.find((o) => o.value === v)?.label ?? v;
  const none = t("Chưa chọn", "None");
  // Fragrance is its own flag, not part of `allergens`, but the quiz offers it in the same list.
  const avoidCount =
    (profile.avoid_fragrance ? 1 : 0) + profile.allergens.length + profile.avoid_actives.length + profile.avoid_ingredients.length;

  return [
    {
      id: "skin_type",
      title: t("Loại da của bạn", "Your skin type"),
      description: t("Chọn kiểu giống da bạn nhất vào giữa ngày.", "Pick what your skin is most like by midday."),
      single: true,
      summary: labelOf(meta.skin_types, profile.skin_type),
      body: (
        <ChoiceCards
          name="skin_type"
          size={size}
          value={unpicked("skin_type") ? "" : profile.skin_type}
          onChange={(v) => update({ skin_type: v as Profile["skin_type"] })}
          options={withExtras(meta.skin_types, SKIN_HINTS)}
        />
      ),
    },
    {
      id: "sensitivity",
      title: t("Da bạn có nhạy cảm không?", "Is your skin sensitive?"),
      description: size === "lg" ? t("Nghĩ về lần gần nhất bạn thử sản phẩm mới.", "Think of the last time you tried a new product.") : undefined,
      single: true,
      summary: labelOf(meta.sensitivities, profile.sensitivity),
      body: (
        <ChoiceCards
          name="sensitivity"
          size={size}
          columns={3}
          value={unpicked("sensitivity") ? "" : profile.sensitivity}
          onChange={(v) => update({ sensitivity: v as Profile["sensitivity"] })}
          options={withExtras(meta.sensitivities, SENSITIVITY_HINTS)}
        />
      ),
    },
    {
      id: "weather",
      title: t("Thời tiết nơi bạn sống", "Your climate"),
      description: t("Môi trường bạn ở phần lớn thời gian trong ngày.", "Where you spend most of the day."),
      single: true,
      summary: labelOf(meta.weathers, profile.weather),
      body: (
        <ChoiceCards
          name="weather"
          size={size}
          columns={3}
          value={unpicked("weather") ? "" : profile.weather}
          onChange={(v) => update({ weather: v as Profile["weather"] })}
          options={withExtras(meta.weathers, WEATHER_HINTS)}
        />
      ),
    },
    {
      id: "makeup",
      title: t("Bạn trang điểm thường xuyên không?", "How often do you wear makeup?"),
      description: t("Để biết bạn có cần tẩy trang và làm sạch 2 bước không.", "So we know whether you need a makeup remover and a double cleanse."),
      single: true,
      summary: labelOf(meta.makeups, profile.makeup),
      body: (
        <ChoiceCards
          name="makeup"
          size={size}
          value={unpicked("makeup") ? "" : profile.makeup}
          onChange={(v) => update({ makeup: v as Profile["makeup"] })}
          options={withExtras(meta.makeups, MAKEUP_HINTS)}
        />
      ),
    },
    {
      id: "concerns",
      title: t("Bạn đang lo lắng điều gì?", "What are your concerns?"),
      description: t("Chọn bao nhiêu cũng được.", "Pick as many as you like."),
      single: false,
      summary: profile.concerns.length ? profile.concerns.map((c) => labelOf(meta.concerns, c)).join(", ") : none,
      body: <ToggleChips label={t("Mối lo", "Concerns")} options={meta.concerns} selected={profile.concerns} onToggle={toggleConcern} />,
    },
    {
      id: "experience",
      title: t("Kinh nghiệm dùng hoạt chất", "Experience with actives"),
      description: t("Dùng để đặt ngưỡng kích ứng và số tối dùng hoạt chất mạnh.", "Sets your irritation limit and how many nights of strong actives suit you."),
      single: true,
      summary: labelOf(meta.experiences, profile.experience),
      body: (
        <ChoiceCards
          name="experience"
          size={size}
          columns={3}
          value={unpicked("experience") ? "" : profile.experience}
          onChange={(v) => update({ experience: v as Profile["experience"] })}
          options={withExtras(meta.experiences, EXPERIENCE_HINTS)}
        />
      ),
    },
    {
      id: "budget",
      title: t("Ngân sách", "Budget"),
      description: size === "lg" ? t("Tổng tiền cho cả routine. Để trống nếu không giới hạn.", "For the whole routine. Leave it empty for no limit.") : undefined,
      single: false,
      summary: profile.budget_vnd ? formatVnd(profile.budget_vnd) : t("Không giới hạn", "No limit"),
      body: (
        <>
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
        </>
      ),
    },
    {
      id: "allergies",
      title: t("Dị ứng và thành phần cần tránh", "Allergies and ingredients to avoid"),
      description: t(
        "Chọn những gì da bạn từng bị dị ứng, kích ứng hoặc bạn không muốn dùng. Bỏ trống nếu không có.",
        "Pick anything your skin has reacted to or you prefer not to use. Leave it empty if none.",
      ),
      single: false,
      summary: avoidCount ? t(`${avoidCount} mục cần tránh`, `${avoidCount} to avoid`) : t("Không có", "None"),
      body: <AllergyFields profile={profile} onChange={onChange} />,
    },
  ];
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
  const sections = useProfileSections(profile, onChange);
  if (!sections.length) return null;
  return (
    <div className={cn("grid gap-9", className)}>
      {sections.map((s, i) => (
        <Section key={s.id} step={numbered ? i + 1 : undefined} title={s.title} description={s.description}>
          {s.body}
        </Section>
      ))}
    </div>
  );
}
