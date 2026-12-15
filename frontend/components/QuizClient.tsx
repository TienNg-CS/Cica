"use client";

import { ArrowLeftIcon, ArrowRightIcon, CheckIcon, ClipboardCheckIcon, Loader2Icon, PencilIcon, SparklesIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { PageLoading } from "@/components/AuthGate";
import { SkinMapVisual } from "@/components/Editorial";
import { Aurora } from "@/components/fx/Aurora";
import { AnimatePresence, m, SPRING } from "@/components/motion";
import { Disclaimer } from "@/components/SiteChrome";
import { type ProfileSectionId, useProfileSections } from "@/components/SkinProfileForm";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useMeta } from "@/lib/meta";
import { loadProfile, saveProfile } from "@/lib/storage";
import { DEFAULT_PROFILE, type Profile } from "@/lib/types";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

// How long a chosen answer stays on screen before the quiz moves to the next question.
const AUTO_ADVANCE_MS = 420;

export function QuizClient({ initialProfile = null }: { initialProfile?: Profile | null }) {
  const router = useRouter();
  const { meta, error } = useMeta();
  const { t } = useI18n();
  const { status } = useAuth();
  const signedIn = status === "signed-in";
  const [saving, setSaving] = useState(false);
  const [profile, setProfile] = useState<Profile>({ ...DEFAULT_PROFILE, ...initialProfile });
  // One question at a time; the last step is a summary. `dir` says which way the slide goes.
  const [[step, dir], setStep] = useState<[number, number]>([0, 1]);
  const [answered, setAnswered] = useState<Set<number>>(() => new Set(initialProfile ? [0, 1, 2, 3, 4, 5] : []));
  // No saved profile yet: the defaults are only placeholders, so one-choice questions start with nothing picked.
  const [firstQuiz, setFirstQuiz] = useState(!initialProfile);
  const [picked, setPicked] = useState<Set<ProfileSectionId>>(() => new Set());
  const lastPointer = useRef(0);
  const advanceTimer = useRef<number | undefined>(undefined);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const firstRender = useRef(true);

  const onProfile = (next: Profile) => {
    setProfile(next);
    setAnswered((a) => new Set(a).add(step));
    const id = sections[step]?.id;
    if (id) setPicked((p) => new Set(p).add(id));
    // A tap or click on a one-choice question moves on by itself; arrow keys only change the answer.
    const section = sections[step];
    if (section?.single && Date.now() - lastPointer.current < 800) {
      window.clearTimeout(advanceTimer.current);
      advanceTimer.current = window.setTimeout(() => goTo(step + 1), AUTO_ADVANCE_MS);
    }
  };
  const sections = useProfileSections(profile, onProfile, "lg", (id) => firstQuiz && !picked.has(id));
  const total = sections.length;
  const reviewing = total > 0 && step >= total;
  const mustPick = firstQuiz && !reviewing && Boolean(sections[step]?.single) && !picked.has(sections[step].id);
  // One-choice questions a first quiz skipped (through the pills); the summary sends the person back to them.
  const unanswered = firstQuiz ? sections.flatMap((s, i) => (s.single && !picked.has(s.id) ? [i] : [])) : [];

  const goTo = (next: number) => {
    window.clearTimeout(advanceTimer.current);
    setStep(([cur]) => [Math.max(0, Math.min(next, total)), next >= cur ? 1 : -1]);
  };
  useEffect(() => () => window.clearTimeout(advanceTimer.current), []);
  useEffect(() => {
    // Move focus to the new question so keyboard and screen reader users follow along.
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    const heading = headingRef.current;
    heading?.focus({ preventScroll: true });
    // On a phone the next question can start above the screen; bring the card back into view.
    const card = heading?.closest("[data-quiz-card]");
    if (card && card.getBoundingClientRect().top < 0) card.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [step]);

  useEffect(() => {
    if (initialProfile) return;
    const saved = loadProfile();
    if (saved) {
      setProfile({ ...DEFAULT_PROFILE, ...saved });
      setFirstQuiz(false);
    }
    if (!signedIn) return;
    let cancelled = false;
    api
      .getState()
      .then((state) => {
        if (!cancelled && state.profile) {
          setProfile({ ...DEFAULT_PROFILE, ...state.profile });
          setFirstQuiz(false);
        }
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [initialProfile, signedIn]);

  const save = async () => {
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

  // Enter (or the main button) goes to the next question; on the summary it saves.
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (reviewing) {
      if (unanswered.length) goTo(unanswered[0]);
      else void save();
    } else if (mustPick) return;
    else {
      setAnswered((a) => new Set(a).add(step));
      goTo(step + 1);
    }
  };

  if (error) return <p className="py-16 text-center text-danger">{t("Không kết nối được tới máy chủ. Hãy kiểm tra backend đang chạy.", "Could not reach the server. Check that the backend is running.")}</p>;
  if (!meta || !total) return <PageLoading />;

  const current = sections[step];
  const progress = reviewing ? 1 : step / total;

  return (
    <form className="mx-auto max-w-5xl" onSubmit={submit} onPointerDownCapture={() => (lastPointer.current = Date.now())} data-testid="quiz">
      <h1 className="sr-only">{t("Quiz làn da", "Skin quiz")}</h1>
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_18rem]">
      <div data-quiz-card className="relative scroll-mt-20 overflow-hidden rounded-3xl border border-foreground/8 bg-card shadow-[0_2px_8px_rgba(20,35,27,0.03),0_14px_32px_rgba(20,35,27,0.04)]">
        {/* Header: title, progress and a pill per question */}
        <div className="relative border-b border-foreground/8 px-5 pt-6 pb-5 sm:px-8">
          <Aurora tone="soft" />
          <div className="relative">
            <div className="flex items-center justify-between gap-3">
              <span className="text-sm font-semibold tracking-tight text-foreground">
                {t("Quiz làn da", "Skin quiz")}
              </span>
              <span className="num text-sm text-muted-foreground" data-testid="quiz-counter">
                {reviewing ? t("Xem lại", "Review") : t(`Câu ${step + 1}/${total}`, `Question ${step + 1} of ${total}`)}
              </span>
            </div>
            <div
              className="mt-4 h-2 overflow-hidden rounded-full bg-muted"
              role="progressbar"
              aria-label={t("Tiến độ quiz", "Quiz progress")}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(progress * 100)}
            >
              <m.div
                className="h-full rounded-full bg-gradient-to-r from-primary to-[#7fd0b5]"
                initial={false}
                animate={{ width: `${Math.max(progress * 100, 4)}%` }}
                transition={SPRING}
              />
            </div>
            <ol className="mt-3 flex flex-wrap gap-1.5" aria-label={t("Các câu hỏi", "Questions")}>
              {sections.map((s, i) => {
                const done = answered.has(i) && i !== step;
                return (
                  <li key={s.id}>
                    <button
                      type="button"
                      onClick={() => goTo(i)}
                      aria-current={i === step ? "step" : undefined}
                      className={cn(
                        "inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs transition-colors",
                        i === step ? "border-primary bg-primary text-primary-foreground" : done ? "border-primary/40 bg-accent text-accent-foreground" : "bg-background/70 text-muted-foreground hover:border-primary/50",
                      )}
                    >
                      {done ? <CheckIcon className="size-3" aria-hidden="true" /> : <span className="num">{i + 1}</span>}
                      <span className="hidden sm:inline">{s.title}</span>
                    </button>
                  </li>
                );
              })}
            </ol>
          </div>
        </div>

        {/* The question (or the summary), sliding in from the side it comes from */}
        <div className="relative min-h-[22rem] px-5 py-7 sm:px-8">
          <AnimatePresence mode="wait" initial={false} custom={dir}>
            <m.div
              key={reviewing ? "review" : current.id}
              custom={dir}
              variants={{
                enter: (d: number) => ({ opacity: 0, x: d * 48 }),
                center: { opacity: 1, x: 0 },
                exit: (d: number) => ({ opacity: 0, x: d * -48 }),
              }}
              initial="enter"
              animate="center"
              exit="exit"
              transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
              data-testid={reviewing ? "quiz-review" : `quiz-step-${current.id}`}
            >
              <h2 ref={headingRef} tabIndex={-1} className="text-2xl font-bold tracking-tight outline-none sm:text-3xl">
                {reviewing ? t("Hồ sơ da của bạn", "Your skin profile") : current.title}
              </h2>
              <p className="mt-1.5 text-muted-foreground">
                {reviewing
                  ? t("Kiểm tra lại trước khi lưu. Bấm vào mục nào để sửa.", "Check it before saving. Tap any item to change it.")
                  : current.description}
              </p>
              <div className="mt-6 grid gap-4">
                {reviewing ? (
                  <ul className="grid gap-2 sm:grid-cols-2">
                    {sections.map((s, i) => (
                      <m.li key={s.id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3, delay: 0.05 * i }}>
                        <button
                          type="button"
                          onClick={() => goTo(i)}
                          className="group flex w-full items-start gap-3 rounded-xl border bg-background/60 p-3 text-left transition-[border-color,transform] hover:-translate-y-0.5 hover:border-primary/50"
                        >
                          <span className="num grid size-7 shrink-0 place-items-center rounded-full bg-accent text-xs font-semibold text-accent-foreground">{i + 1}</span>
                          <span className="grid min-w-0 flex-1 gap-0.5">
                            <span className="text-xs text-muted-foreground">{s.title}</span>
                            {unanswered.includes(i) ? (
                              <span className="truncate font-medium text-warning">{t("Chưa trả lời", "Not answered")}</span>
                            ) : (
                              <span className="truncate font-medium">{s.summary}</span>
                            )}
                          </span>
                          <PencilIcon className="mt-1 size-3.5 shrink-0 text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100" aria-hidden="true" />
                        </button>
                      </m.li>
                    ))}
                  </ul>
                ) : (
                  current.body
                )}
              </div>
            </m.div>
          </AnimatePresence>
        </div>

        {/* Navigation */}
        <div className="flex items-center justify-between gap-3 border-t bg-muted/40 px-5 py-4 sm:px-8">
          <Button type="button" variant="ghost" onClick={() => goTo(step - 1)} disabled={step === 0} className={cn(step === 0 && "invisible")}>
            <ArrowLeftIcon />
            {t("Quay lại", "Back")}
          </Button>
          <Button type="submit" size="lg" className="h-11 px-6" disabled={saving || mustPick} data-testid="quiz-next">
            {saving && <Loader2Icon className="animate-spin" />}
            {reviewing && unanswered.length > 0 ? (
              <>
                {t(`Trả lời câu ${unanswered[0] + 1}`, `Answer question ${unanswered[0] + 1}`)}
                <ArrowRightIcon />
              </>
            ) : reviewing ? (
              <>
                <ClipboardCheckIcon />
                {t("Lưu và mở Routine builder", "Save and open the Routine builder")}
              </>
            ) : (
              <>
                {step === total - 1 ? t("Xem lại", "Review") : current.single || answered.has(step) ? t("Tiếp", "Next") : t("Bỏ qua", "Skip")}
                <ArrowRightIcon />
              </>
            )}
          </Button>
        </div>
      </div>
      <aside className="hidden lg:sticky lg:top-24 lg:grid lg:gap-4" aria-label={t("Bản đồ vùng da", "Live skin map")}>
        <SkinMapVisual skinType={profile.skin_type} concerns={profile.concerns} />
        <p className="px-2 text-center text-xs leading-relaxed text-muted-foreground">
          {t(
            "Vùng da minh họa tự động cập nhật theo loại da và mối lo bạn chọn.",
            "Highlighted zones update live as you pick your skin type and concerns.",
          )}
        </p>
      </aside>
      </div>
      <Disclaimer className="mt-6" />
    </form>
  );
}
