"use client";

import { Loader2Icon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { PageLoading } from "@/components/AuthGate";
import { PageHeader } from "@/components/PageHeader";
import { Disclaimer } from "@/components/SiteChrome";
import { SkinProfileForm } from "@/components/SkinProfileForm";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useMeta } from "@/lib/meta";
import { loadProfile, saveProfile } from "@/lib/storage";
import { DEFAULT_PROFILE, type Profile } from "@/lib/types";
import { useI18n } from "@/lib/i18n";

export function QuizClient({ initialProfile = null }: { initialProfile?: Profile | null }) {
  const router = useRouter();
  const { meta, error } = useMeta();
  const { t } = useI18n();
  const { status } = useAuth();
  const signedIn = status === "signed-in";
  const [saving, setSaving] = useState(false);
  const [profile, setProfile] = useState<Profile>({ ...DEFAULT_PROFILE, ...initialProfile });

  useEffect(() => {
    if (initialProfile) return;
    const saved = loadProfile();
    if (saved) setProfile({ ...DEFAULT_PROFILE, ...saved });
    if (!signedIn) return;
    let cancelled = false;
    api
      .getState()
      .then((state) => {
        if (!cancelled && state.profile) setProfile({ ...DEFAULT_PROFILE, ...state.profile });
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [initialProfile, signedIn]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    saveProfile(profile);
    if (signedIn) {
      setSaving(true);
      try {
        // Only the profile changes here; the routine saved on the account is left as it is.
        await api.putProfile(profile);
      } catch {
        // The builder retries syncing; the profile is already saved in this browser.
      } finally {
        setSaving(false);
      }
    }
    router.push("/builder");
  };

  if (error) return <p className="py-16 text-center text-danger">{t("Không kết nối được tới máy chủ. Hãy kiểm tra backend đang chạy.", "Could not reach the server. Check that the backend is running.")}</p>;
  if (!meta) return <PageLoading />;

  return (
    <form className="mx-auto max-w-3xl" onSubmit={submit}>
      <PageHeader
        title={t("Quiz làn da", "Skin quiz")}
        description={t("Năm câu hỏi ngắn để điểm routine sát với làn da của bạn. Sửa lại lúc nào cũng được.", "Five short questions so your routine is scored for your skin. You can change them any time.")}
      />
      <Disclaimer className="mb-6" />
      <Card>
        <CardContent className="py-2 sm:px-8 sm:py-4">
          <SkinProfileForm profile={profile} onChange={setProfile} numbered />
        </CardContent>
      </Card>
      <div className="sticky bottom-4 z-10 mt-6 flex justify-end">
        <Button type="submit" size="lg" className="h-11 px-6 shadow-lg" disabled={saving}>
          {saving && <Loader2Icon className="animate-spin" />}
          {t("Lưu và mở Routine builder", "Save and open the Routine builder")}
        </Button>
      </div>
    </form>
  );
}
