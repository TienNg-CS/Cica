"use client";

// The skin quiz opened from the AI assistant. It asks the same questions as /quiz and the
// account page (useProfileSections) and edits the same skin profile, so all three stay in sync.

import { ArrowLeftIcon, ArrowRightIcon, CheckIcon, PencilIcon } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";

import { useProfileSections } from "@/components/SkinProfileForm";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Progress } from "@/components/ui/progress";
import { useI18n } from "@/lib/i18n";
import { DEFAULT_PROFILE, type Profile } from "@/lib/types";

export function AiSkinQuizDialog({
  open,
  onOpenChange,
  initialProfile,
  onComplete,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  initialProfile: Profile | null;
  onComplete: (profile: Profile) => void;
}) {
  const { t } = useI18n();
  const [profile, setProfile] = useState<Profile>({ ...DEFAULT_PROFILE, ...initialProfile });
  const [step, setStep] = useState(0);

  // Start from the saved profile each time the dialog opens.
  useEffect(() => {
    if (!open) return;
    setProfile({ ...DEFAULT_PROFILE, ...initialProfile });
    setStep(0);
  }, [open, initialProfile]);

  const sections = useProfileSections(profile, setProfile);
  const total = sections.length;
  const reviewing = total > 0 && step >= total;
  const current = sections[step];

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (reviewing) {
      onComplete(profile);
      onOpenChange(false);
    } else {
      setStep((s) => Math.min(s + 1, total));
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-3xl" data-testid="ai-skin-quiz">
        <DialogHeader>
          <DialogTitle>{t("Hồ sơ làn da", "Skin profile")}</DialogTitle>
          <DialogDescription>
            {t(
              "Cùng bộ câu hỏi với Quiz làn da và trang Tài khoản. Lưu ở đây là cập nhật hồ sơ da của bạn.",
              "The same questions as the Skin quiz and the Account page. Saving here updates your skin profile.",
            )}
          </DialogDescription>
        </DialogHeader>

        {total === 0 ? (
          <p className="py-8 text-center text-sm text-muted-foreground">{t("Đang tải...", "Loading...")}</p>
        ) : (
          <form className="grid gap-5" onSubmit={submit}>
            <div className="grid gap-2">
              <div className="flex justify-between text-xs text-muted-foreground">
                <span>{reviewing ? t("Xem lại", "Review") : t(`Câu ${step + 1}/${total}`, `Question ${step + 1} of ${total}`)}</span>
              </div>
              <Progress value={Math.round(((reviewing ? total : step) / total) * 100)} />
            </div>

            {reviewing ? (
              <ul className="grid gap-2" data-testid="ai-skin-quiz-review">
                {sections.map((s, i) => (
                  <li key={s.id} className="flex items-center justify-between gap-3 rounded-lg border px-3 py-2 text-sm">
                    <span className="min-w-0">
                      <span className="block text-xs text-muted-foreground">{s.title}</span>
                      <span className="block font-medium">{s.summary}</span>
                    </span>
                    <Button type="button" size="icon-sm" variant="ghost" onClick={() => setStep(i)} aria-label={t(`Sửa: ${s.title}`, `Edit: ${s.title}`)}>
                      <PencilIcon className="size-4" />
                    </Button>
                  </li>
                ))}
              </ul>
            ) : (
              current && (
                <fieldset className="grid min-w-0 gap-3">
                  <legend className="mb-3">
                    <span className="block font-semibold">{current.title}</span>
                    {current.description && <span className="block text-sm text-muted-foreground">{current.description}</span>}
                  </legend>
                  {current.body}
                </fieldset>
              )
            )}

            <div className="flex items-center justify-between gap-2 border-t pt-4">
              <Button type="button" variant="ghost" disabled={step === 0} onClick={() => setStep((s) => Math.max(0, s - 1))}>
                <ArrowLeftIcon className="size-4" />
                {t("Quay lại", "Back")}
              </Button>
              <Button type="submit">
                {reviewing ? (
                  <>
                    <CheckIcon className="size-4" />
                    {t("Lưu hồ sơ", "Save profile")}
                  </>
                ) : (
                  <>
                    {t("Tiếp", "Next")}
                    <ArrowRightIcon className="size-4" />
                  </>
                )}
              </Button>
            </div>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
