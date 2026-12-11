"use client";

import { ChevronDownIcon, PencilIcon, ShieldAlertIcon, UserRoundIcon } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { AllergyFields, useAvoidLabels } from "@/components/AllergyFields";
import { ToggleChips } from "@/components/Choices";
import { Collapse } from "@/components/motion";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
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
import { formatVnd } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

interface Props {
  profile: Profile;
  onChange: (profile: Profile) => void;
  fromQuiz: boolean;
}

export function ProfileBar({ profile, onChange, fromQuiz }: Props) {
  const { meta } = useMeta();
  const { t } = useI18n();
  const [allergyOpen, setAllergyOpen] = useState(false);
  // Someone who took the quiz mostly wants the routine, so the profile starts as a one-line summary.
  const [open, setOpen] = useState(!fromQuiz);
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
    { id: "pb-weather", label: t("Thời tiết", "Climate"), value: profile.weather, options: meta.weathers, key: "weather" },
    { id: "pb-makeup", label: t("Trang điểm", "Makeup"), value: profile.makeup, options: meta.makeups, key: "makeup" },
  ];

  const labelOf = (options: { value: string; label: string }[], v: string) => options.find((o) => o.value === v)?.label ?? v;
  const summary = [
    labelOf(meta.skin_types, profile.skin_type),
    labelOf(meta.sensitivities, profile.sensitivity),
    labelOf(meta.experiences, profile.experience),
    labelOf(meta.weathers, profile.weather),
    labelOf(meta.makeups, profile.makeup),
    profile.budget_vnd ? formatVnd(profile.budget_vnd) : t("Không giới hạn ngân sách", "No budget limit"),
  ];
  const concernLabels = profile.concerns.map((c) => labelOf(meta.concerns, c));

  return (
    <Card aria-labelledby="profile-heading" className="gap-0 overflow-hidden py-0" data-testid="profile-bar" data-open={open || undefined}>
      <div className="grid gap-2 px-4 py-3 sm:px-5">
        <div className="flex items-center gap-3">
          <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-accent text-accent-foreground" aria-hidden="true">
            <UserRoundIcon className="size-4.5" />
          </span>
          <h2 id="profile-heading" className="min-w-0 flex-1 text-sm font-semibold">
            {t("Hồ sơ da", "Skin profile")}
            <span className="ml-2 hidden font-normal text-muted-foreground sm:inline">{t("điểm tính lại ngay khi bạn đổi", "the score updates as you change it")}</span>
          </h2>
          {!fromQuiz && (
            <Link href="/quiz" className="text-sm text-primary underline-offset-4 hover:underline">
              {t("Làm quiz", "Take the quiz")}
            </Link>
          )}
          <Button
            variant={open ? "secondary" : "outline"}
            size="sm"
            onClick={() => setOpen((o) => !o)}
            aria-expanded={open}
            aria-controls="profile-editor"
            data-testid="profile-toggle"
          >
            {open ? t("Thu gọn", "Collapse") : (<><PencilIcon />{t("Chỉnh sửa", "Edit")}</>)}
            <ChevronDownIcon className={cn("transition-transform", open && "rotate-180")} />
          </Button>
        </div>
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="flex w-full flex-wrap items-center gap-1.5 text-left outline-none sm:pl-12"
          aria-label={t("Sửa hồ sơ da", "Edit skin profile")}
          data-testid="profile-summary"
        >
          {summary.map((x) => (
            <span key={x} className="rounded-full border bg-background px-2.5 py-0.5 text-xs font-medium">{x}</span>
          ))}
          {concernLabels.map((x) => (
            <span key={x} className="rounded-full bg-accent px-2.5 py-0.5 text-xs font-medium text-accent-foreground">{x}</span>
          ))}
          {avoid.length > 0 && (
            <span className="inline-flex items-center gap-1 rounded-full bg-danger-soft px-2.5 py-0.5 text-xs font-medium text-danger">
              <ShieldAlertIcon className="size-3" aria-hidden="true" />
              {t(`Tránh ${avoid.length} mục`, `Avoid ${avoid.length}`)}
            </span>
          )}
        </button>
      </div>
      <Collapse open={open} id="profile-editor">
      <div className="grid gap-4 border-t bg-muted/30 px-4 py-4 sm:px-5">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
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
      </div>
      </Collapse>
    </Card>
  );
}
