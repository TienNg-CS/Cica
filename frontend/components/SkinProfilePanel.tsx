"use client";

// Skin profile on the account page: view and edit, saved to the account (PUT /me/profile).

import { CheckCircle2Icon, Loader2Icon, PencilIcon, TriangleAlertIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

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

  if (!meta) return null;

  if (editing) {
    return (
      <Card>
        <form onSubmit={submit}>
          <CardHeader>
            <CardTitle>Chỉnh sửa hồ sơ da</CardTitle>
            <CardDescription>Điểm routine sẽ được tính lại theo hồ sơ mới.</CardDescription>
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
              Huỷ
            </Button>
            <Button type="submit" disabled={busy}>
              {busy && <Loader2Icon className="animate-spin" />}
              Lưu hồ sơ da
            </Button>
          </CardFooter>
        </form>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Hồ sơ da</CardTitle>
        <CardDescription>
          Dùng để chấm điểm trong{" "}
          <Link href="/builder" className="text-primary underline-offset-4 hover:underline">
            Routine builder
          </Link>
          .
        </CardDescription>
        {profile && (
          <CardAction>
            <Button size="sm" onClick={startEditing}>
              <PencilIcon />
              Chỉnh sửa
            </Button>
          </CardAction>
        )}
      </CardHeader>
      <CardContent className="grid gap-4">
        {saved && (
          <p role="status" className="flex items-center gap-2 rounded-lg bg-good-soft px-3 py-2 text-sm">
            <CheckCircle2Icon className="size-4 text-good" />
            Đã lưu hồ sơ da. Điểm routine sẽ tính theo hồ sơ mới.
          </p>
        )}
        {profile ? (
          <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2" data-testid="skin-summary">
            <Fact label="Loại da">{label("skin_types", profile.skin_type)}</Fact>
            <Fact label="Độ nhạy cảm">{label("sensitivities", profile.sensitivity)}</Fact>
            <Fact label="Kinh nghiệm">{label("experiences", profile.experience)}</Fact>
            <Fact label="Ngân sách">
              <span className="num">{profile.budget_vnd ? formatVnd(profile.budget_vnd) : "Không giới hạn"}</span>
            </Fact>
            <Fact label="Mối lo" wide>
              {profile.concerns.length ? (
                <span className="mt-1 flex flex-wrap gap-1.5">
                  {profile.concerns.map((c) => (
                    <Badge key={c} variant="secondary" className="bg-accent text-accent-foreground">
                      {label("concerns", c)}
                    </Badge>
                  ))}
                </span>
              ) : (
                "Chưa chọn"
              )}
            </Fact>
            <Fact label="Hương liệu" wide>
              {profile.avoid_fragrance ? "Muốn tránh" : "Không bận tâm"}
            </Fact>
          </dl>
        ) : (
          <div className="grid justify-items-center gap-3 rounded-lg border border-dashed p-8 text-center">
            <p className="max-w-sm text-sm text-muted-foreground">
              Bạn chưa có hồ sơ da. Tạo hồ sơ để routine được chấm sát với làn da của bạn.
            </p>
            <div className="flex flex-wrap justify-center gap-2">
              <Button size="sm" onClick={startEditing}>
                Tạo hồ sơ ngay
              </Button>
              <Button size="sm" variant="outline" asChild>
                <Link href="/quiz">Làm quiz 1 phút</Link>
              </Button>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
