"use client";

import Link from "next/link";

import { ToggleChips } from "@/components/Choices";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { useMeta } from "@/lib/meta";
import type { Concern, Profile } from "@/lib/types";
import { useI18n } from "@/lib/i18n";

interface Props {
  profile: Profile;
  onChange: (profile: Profile) => void;
  fromQuiz: boolean;
}

export function ProfileBar({ profile, onChange, fromQuiz }: Props) {
  const { meta } = useMeta();
  const { t } = useI18n();
  if (!meta) return null;

  const update = (patch: Partial<Profile>) => onChange({ ...profile, ...patch });
  const toggleConcern = (c: string) =>
    update({
      concerns: profile.concerns.includes(c as Concern)
        ? profile.concerns.filter((x) => x !== c)
        : [...profile.concerns, c as Concern],
    });

  const selects: { id: string; label: string; value: string; options: { value: string; label: string }[]; key: keyof Profile }[] = [
    { id: "pb-skin", label: t("Loại da", "Skin type"), value: profile.skin_type, options: meta.skin_types, key: "skin_type" },
    { id: "pb-sensitivity", label: t("Độ nhạy cảm", "Sensitivity"), value: profile.sensitivity, options: meta.sensitivities, key: "sensitivity" },
    { id: "pb-experience", label: t("Kinh nghiệm", "Experience"), value: profile.experience, options: meta.experiences, key: "experience" },
  ];

  return (
    <Card aria-labelledby="profile-heading">
      <CardHeader>
        <CardTitle id="profile-heading">{t("Hồ sơ da", "Skin profile")}</CardTitle>
        <CardDescription>{t("Đổi mục nào, điểm tính lại ngay.", "Change anything and the score updates right away.")}</CardDescription>
        {!fromQuiz && (
          <CardAction>
            <Link href="/quiz" className="text-sm text-primary underline-offset-4 hover:underline">
              {t("Làm quiz", "Take the quiz")}
            </Link>
          </CardAction>
        )}
      </CardHeader>
      <CardContent className="grid gap-4">
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {selects.map((s) => (
            <div key={s.id} className="grid gap-1.5">
              <Label htmlFor={s.id} className="text-xs text-muted-foreground">
                {s.label}
              </Label>
              <NativeSelect
                id={s.id}
                className="w-full"
                value={s.value}
                onChange={(e) => update({ [s.key]: e.target.value } as Partial<Profile>)}
              >
                {s.options.map((o) => (
                  <NativeSelectOption key={o.value} value={o.value}>
                    {o.label}
                  </NativeSelectOption>
                ))}
              </NativeSelect>
            </div>
          ))}
          <div className="grid gap-1.5">
            <Label htmlFor="pb-budget" className="text-xs text-muted-foreground">
              {t("Ngân sách (đ)", "Budget (₫)")}
            </Label>
            <Input
              id="pb-budget"
              type="number"
              min={0}
              step={50000}
              inputMode="numeric"
              placeholder={t("Không giới hạn", "No limit")}
              className="num"
              value={profile.budget_vnd ?? ""}
              onChange={(e) => update({ budget_vnd: e.target.value === "" ? null : Math.max(0, Number(e.target.value)) })}
            />
          </div>
        </div>
        <ToggleChips label={t("Mối lo", "Concerns")} options={meta.concerns} selected={profile.concerns} onToggle={toggleConcern} />
        <Label htmlFor="pb-fragrance" className="flex w-fit cursor-pointer items-center gap-2 font-normal">
          <Checkbox id="pb-fragrance" checked={profile.avoid_fragrance} onCheckedChange={(v) => update({ avoid_fragrance: v === true })} />
          {t("Tránh hương liệu", "Avoid fragrance")}
        </Label>
      </CardContent>
    </Card>
  );
}
