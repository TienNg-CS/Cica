"use client";

// Skin profile on the account page: view and edit, saved to the account (PUT /me/profile).

import { CheckCircle2Icon, Loader2Icon, PencilIcon, TriangleAlertIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

import { useAvoidLabels } from "@/components/AllergyFields";
import { SkinProfileForm } from "@/components/SkinProfileForm";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { api, errorMessage, formatVnd } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useMeta } from "@/lib/meta";
import { saveProfile } from "@/lib/storage";
import { DEFAULT_PROFILE, type Profile } from "@/lib/types";
import { useI18n } from "@/lib/i18n";

interface Props {
  profile: Profile | null;
  onSaved: (profile: Profile) => void;
}

function Fact({ label, children, wide }: { label: string; children: React.ReactNode; wide?: boolean }) {
  return (
    <div className={wide ? "sm:col-span-2" : undefined}>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="mt-0.5 font-medium">{children}</dd>
    </div>
  );
}

export function SkinProfilePanel({ profile, onSaved }: Props) {
  const { status } = useAuth();
  const { meta, label } = useMeta();
  const { t } = useI18n();
  const avoid = useAvoidLabels(profile ? { ...DEFAULT_PROFILE, ...profile } : null);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<Profile>(profile ?? DEFAULT_PROFILE);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  // Start each edit from the latest saved profile.
  useEffect(() => {
    if (!editing) setDraft({ ...DEFAULT_PROFILE, ...profile });
  }, [profile, editing]);

  const startEditing = () => {
    setSaved(false);
    setError(null);
    setEditing(true);
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (status !== "signed-in") return;
    setBusy(true);
    setError(null);
    try {
      const result = await api.putProfile(draft);
      saveProfile(result);
      onSaved(result);
      setEditing(false);
      setSaved(true);
    } catch (err) {
      setError(errorMessage(err, t("Không lưu được hồ sơ da.", "Could not save your skin profile.")));
    } finally {
      setBusy(false);
    }
  };

  if (!meta) return null;

  if (editing) {
    return (
      <Card>
        <form onSubmit={submit}>
          <CardHeader>
            <CardTitle>{t("Chỉnh sửa hồ sơ da", "Edit skin profile")}</CardTitle>
            <CardDescription>{t("Điểm routine sẽ được tính lại theo hồ sơ mới.", "Your routine score will be recalculated with the new profile.")}</CardDescription>
          </CardHeader>
          <CardContent className="pt-4">
            <SkinProfileForm profile={draft} onChange={setDraft} />
            <p className="mt-6 text-xs text-muted-foreground">{meta.disclaimer}</p>
            {error && (
              <Alert variant="destructive" role="alert" className="mt-4 border-danger/30 bg-danger-soft">
                <TriangleAlertIcon />
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}
          </CardContent>
          <CardFooter className="mt-2 justify-end gap-2 bg-transparent">
            <Button type="button" variant="outline" onClick={() => setEditing(false)} disabled={busy}>
              {t("Huỷ", "Cancel")}
            </Button>
            <Button type="submit" disabled={busy}>
              {busy && <Loader2Icon className="animate-spin" />}
              {t("Lưu hồ sơ da", "Save skin profile")}
            </Button>
          </CardFooter>
        </form>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("Hồ sơ da", "Skin profile")}</CardTitle>
        <CardDescription>
          {t("Dùng để chấm điểm trong", "Used for scoring in the")}{" "}
          <Link href="/builder" className="text-primary underline-offset-4 hover:underline">
            Routine builder
          </Link>
          .
        </CardDescription>
        {profile && (
          <CardAction>
            <Button size="sm" onClick={startEditing}>
              <PencilIcon />
              {t("Chỉnh sửa", "Edit")}
            </Button>
          </CardAction>
        )}
      </CardHeader>
      <CardContent className="grid gap-4">
        {saved && (
          <p role="status" className="flex items-center gap-2 rounded-lg bg-good-soft px-3 py-2 text-sm">
            <CheckCircle2Icon className="size-4 text-good" />
            {t("Đã lưu hồ sơ da. Điểm routine sẽ tính theo hồ sơ mới.", "Skin profile saved. Your routine will be scored with it.")}
          </p>
        )}
        {profile ? (
          <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2" data-testid="skin-summary">
            <Fact label={t("Loại da", "Skin type")}>{label("skin_types", profile.skin_type)}</Fact>
            <Fact label={t("Độ nhạy cảm", "Sensitivity")}>{label("sensitivities", profile.sensitivity)}</Fact>
            <Fact label={t("Kinh nghiệm", "Experience")}>{label("experiences", profile.experience)}</Fact>
            <Fact label={t("Thời tiết", "Climate")}>{label("weathers", profile.weather)}</Fact>
            <Fact label={t("Trang điểm", "Makeup")}>{label("makeups", profile.makeup)}</Fact>
            <Fact label={t("Ngân sách", "Budget")}>
              <span className="num">{profile.budget_vnd ? formatVnd(profile.budget_vnd) : t("Không giới hạn", "No limit")}</span>
            </Fact>
            <Fact label={t("Mối lo", "Concerns")} wide>
              {profile.concerns.length ? (
                <span className="mt-1 flex flex-wrap gap-1.5">
                  {profile.concerns.map((c) => (
                    <Badge key={c} variant="secondary" className="bg-accent text-accent-foreground">
                      {label("concerns", c)}
                    </Badge>
                  ))}
                </span>
              ) : (
                t("Chưa chọn", "None selected")
              )}
            </Fact>
            <Fact label={t("Dị ứng / cần tránh", "Allergies / avoid")} wide>
              {avoid.length ? (
                <span className="flex flex-wrap gap-1.5" data-testid="avoid-list">
                  {avoid.map((a) => (
                    <Badge key={a} variant="secondary" className="bg-danger-soft text-danger">
                      {a}
                    </Badge>
                  ))}
                </span>
              ) : (
                t("Không có", "None")
              )}
            </Fact>
          </dl>
        ) : (
          <div className="grid justify-items-center gap-3 rounded-lg border border-dashed p-8 text-center">
            <p className="max-w-sm text-sm text-muted-foreground">
              {t("Bạn chưa có hồ sơ da. Tạo hồ sơ để routine được chấm sát với làn da của bạn.", "You have no skin profile yet. Create one so your routine is scored for your skin.")}
            </p>
            <div className="flex flex-wrap justify-center gap-2">
              <Button size="sm" onClick={startEditing}>
                {t("Tạo hồ sơ ngay", "Create a profile")}
              </Button>
              <Button size="sm" variant="outline" asChild>
                <Link href="/quiz">{t("Làm quiz 1 phút", "Take the 1-minute quiz")}</Link>
              </Button>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
