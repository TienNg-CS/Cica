"use client";

import { PencilIcon, ShieldAlertIcon } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { AllergyFields, useAvoidLabels } from "@/components/AllergyFields";
import { ToggleChips } from "@/components/Choices";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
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
  const [allergyOpen, setAllergyOpen] = useState(false);
  const avoid = useAvoidLabels(profile);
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
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2 border-t pt-3" data-testid="pb-allergies">
          <span className="flex items-center gap-1.5 text-sm font-medium">
            <ShieldAlertIcon className="size-4 text-danger" aria-hidden="true" />
            {t("Dị ứng / cần tránh", "Allergies / avoid")}:
          </span>
          {avoid.length ? (
            <span className="flex flex-wrap gap-1.5">
              {avoid.map((a) => (
                <Badge key={a} variant="secondary" className="bg-danger-soft text-danger">
                  {a}
                </Badge>
              ))}
            </span>
          ) : (
            <span className="text-sm text-muted-foreground">{t("Chưa có", "None")}</span>
          )}
          <Dialog open={allergyOpen} onOpenChange={setAllergyOpen}>
            <DialogTrigger asChild>
              <Button size="sm" variant="outline">
                <PencilIcon />
                {avoid.length ? t("Sửa", "Edit") : t("Thêm", "Add")}
              </Button>
            </DialogTrigger>
            <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-2xl">
              <DialogHeader>
                <DialogTitle>{t("Dị ứng và thành phần cần tránh", "Allergies and ingredients to avoid")}</DialogTitle>
                <DialogDescription>{t("Điểm routine cập nhật ngay khi bạn thay đổi.", "The routine score updates as you change this.")}</DialogDescription>
              </DialogHeader>
              <AllergyFields profile={profile} onChange={onChange} idPrefix="pb-allergy" />
              <DialogFooter>
                <Button onClick={() => setAllergyOpen(false)}>{t("Xong", "Done")}</Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        </div>
      </CardContent>
    </Card>
  );
}
