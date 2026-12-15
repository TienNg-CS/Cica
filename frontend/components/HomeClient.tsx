"use client";

// Home for signed-in users: their current routine score, skin profile and the tools.

import { ArrowRightIcon, ChevronRightIcon, FlaskConicalIcon, ListChecksIcon, SparklesIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { useAvoidLabels } from "@/components/AllergyFields";
import { BotanicalPill, SkinMapVisual } from "@/components/Editorial";
import { Aurora } from "@/components/fx/Aurora";
import { RevealText } from "@/components/fx/RevealText";
import { ScoreRing } from "@/components/fx/ScoreRing";
import { TiltCard } from "@/components/fx/TiltCard";
import { ScoreLabel } from "@/components/ScoreLabel";
import { TodayCard } from "@/components/TodayCard";
import { FadeIn } from "@/components/motion";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, formatVnd } from "@/lib/api";
import { useNow } from "@/lib/useNow";
import { useAuth } from "@/lib/auth";
import { useI18n, type Lang } from "@/lib/i18n";
import { useMeta } from "@/lib/meta";
import { usePrefs } from "@/lib/prefs";
import { loadProfile, loadRoutine } from "@/lib/storage";
import { DEFAULT_PROFILE, type Profile, type Routine, type ScoreResult, type User } from "@/lib/types";
import { cn } from "@/lib/utils";

const TOOLS = [
  {
    href: "/ai",
    icon: SparklesIcon,
    title: { vi: "Hỏi trợ lý AI", en: "Ask the AI assistant" },
    text: { vi: "Kể về làn da, nhận khung routine gợi ý.", en: "Describe your skin and get a suggested routine frame." },
  },
  {
    href: "/products",
    icon: FlaskConicalIcon,
    title: { vi: "Tra cứu kho sản phẩm", en: "Browse products" },
    text: { vi: "Hoạt chất, thành phần cần lưu ý và giá.", en: "Actives, ingredients to watch and prices." },
  },
  {
    href: "/quiz",
    icon: ListChecksIcon,
    title: { vi: "Làm lại quiz làn da", en: "Retake the skin quiz" },
    text: { vi: "Cập nhật khi da bạn thay đổi theo mùa.", en: "Update it when your skin changes with the seasons." },
  },
];

const SEVERITY_DOT = { danger: "bg-danger", warning: "bg-warning", info: "bg-info" } as const;

interface HomeClientProps {
  initialUser: User;
  initialProfile: Profile | null;
  initialRoutine: Routine | null;
  initialResult: ScoreResult | null;
  initialLang: Lang;
}

export function HomeClient({
  initialUser,
  initialProfile,
  initialRoutine,
  initialResult,
  initialLang,
}: HomeClientProps) {
  const { user: authUser } = useAuth();
  const user = authUser ?? initialUser;
  const { label } = useMeta();
  const { t, pick, lang, locale } = useI18n();
  const [profile, setProfile] = useState<Profile | null>(initialProfile);
  const [routine, setRoutine] = useState<Routine | null>(initialRoutine);
  const [result, setResult] = useState<ScoreResult | null>(initialResult);
  const avoid = useAvoidLabels(profile);
  const { prefs } = usePrefs();
  const hydratedLang = useRef<Lang | null>(initialLang);

  // If the account has no saved profile/routine yet, fall back to any unsynced local draft.
  useEffect(() => {
    if (!initialProfile) {
      const localP = loadProfile();
      if (localP) setProfile(localP);
    }
    if (!initialRoutine) {
      const localR = loadRoutine();
      if (localR && localR.am.length + localR.pm.length > 0) {
        setRoutine(localR);
        api
          .score({ ...DEFAULT_PROFILE, ...(initialProfile ?? loadProfile()) }, localR)
          .then(setResult)
          .catch(() => undefined);
      }
    }
  }, [initialProfile, initialRoutine]);

  // Re-score if the user switches language so messages and grade match the chosen language.
  useEffect(() => {
    if (hydratedLang.current === lang) {
      hydratedLang.current = null;
      return;
    }
    hydratedLang.current = null;
    if (!routine || routine.am.length + routine.pm.length === 0) return;
    const controller = new AbortController();
    api
      .score({ ...DEFAULT_PROFILE, ...profile }, routine, controller.signal)
      .then(setResult)
      .catch(() => undefined);
    return () => controller.abort();
  }, [lang, profile, routine]);

  const now = useNow();
  const name = user.email.split("@")[0];
  const steps = routine ? routine.am.length + routine.pm.length : 0;
  const cycling = routine?.pm_days && Object.keys(routine.pm_days).length > 0;
  const attention = (result?.issues ?? []).filter((i) => i.severity !== "info").slice(0, 3);
  // Hour and date come from the browser after hydration (the server is in another time zone).
  const hour = now?.getHours();
  const greeting =
    hour === undefined
      ? t("Xin chào", "Hello")
      : hour < 11
        ? t("Chào buổi sáng", "Good morning")
        : hour < 18
          ? t("Chào buổi chiều", "Good afternoon")
          : t("Chào buổi tối", "Good evening");
  const today = now ? new Intl.DateTimeFormat(locale, { weekday: "long", day: "numeric", month: "long" }).format(now) : "\u00a0";

  return (
    <div className="grid gap-8">
      <section
        data-testid="home-hero"
        className="relative isolate overflow-hidden rounded-[2rem] border border-foreground/8 bg-card px-6 py-7 shadow-[0_1px_3px_rgba(20,35,27,0.03),0_16px_40px_rgba(20,35,27,0.04)] sm:px-9 sm:py-10"
        aria-labelledby="home-greeting"
      >
        <Aurora tone="soft" className="-z-10" />
        <div className="grid items-center gap-8 lg:grid-cols-[minmax(0,1.25fr)_auto]">
          <div className="min-w-0">
            <FadeIn>
              <BotanicalPill className="first-letter:uppercase">{today}</BotanicalPill>
            </FadeIn>
            <div id="home-greeting">
              <RevealText
                delay={0.05}
                className="mt-4 font-serif text-3xl font-light tracking-[-0.035em] text-balance sm:text-[2.75rem] sm:leading-[1.08]"
                text={`${greeting}, ${name}`}
              />
            </div>
            <FadeIn delay={0.35}>
              <p className="mt-3 max-w-xl text-sm leading-relaxed text-muted-foreground sm:text-[15px]">
                {result
                  ? t(
                      `Routine của bạn đang ở mức ${result.grade.toLowerCase()}, ${result.total} trên 100 điểm.`,
                      `Your routine is rated "${result.grade.toLowerCase()}", ${result.total} out of 100.`,
                    )
                  : t("Bắt đầu bằng hồ sơ da, rồi dựng routine đầu tiên từ kho sản phẩm.", "Start with your skin profile, then build your first routine from the product catalog.")}
              </p>
            </FadeIn>
            <FadeIn delay={0.5} className="mt-6 flex flex-wrap gap-2.5">
              <Button asChild size="lg" className="group h-11 px-5">
                <Link href="/builder">
                  {t("Mở Routine builder", "Open the Routine builder")}
                  <ArrowRightIcon className="transition-transform group-hover:translate-x-0.5" />
                </Link>
              </Button>
              <Button asChild size="lg" variant="secondary" className="h-11 px-5">
                <Link href="/ai">
                  <SparklesIcon />
                  {t("Hỏi trợ lý AI", "Ask the AI assistant")}
                </Link>
              </Button>
            </FadeIn>
          </div>
          <FadeIn delay={0.2} className="flex flex-wrap items-center gap-4 lg:flex-nowrap">
            {result && (
              <div className="flex items-center gap-4 rounded-3xl border border-foreground/8 bg-background/85 p-4 pr-6 shadow-xs backdrop-blur-sm">
                <ScoreRing value={result.total} label={result.grade} />
                <div>
                  <p className="text-xs text-muted-foreground">{t("Điểm routine", "Routine score")}</p>
                  <p className="font-serif text-xl font-normal tracking-tight">{result.grade}</p>
                  <p className="num mt-1 text-xs text-muted-foreground">
                    {t(`${steps} bước`, `${steps} steps`)} · {formatVnd(result.total_cost_vnd)}
                  </p>
                </div>
              </div>
            )}
            <SkinMapVisual
              skinType={profile?.skin_type}
              concerns={profile?.concerns ?? []}
              className="hidden w-44 p-2 xl:block"
            />
          </FadeIn>
        </div>
      </section>

      <FadeIn delay={0.06} className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        {result && routine ? (
          <div className="grid gap-6 md:grid-cols-[minmax(0,20rem)_1fr]">
            <TiltCard max={6}>
              <ScoreLabel total={result.total} grade={result.grade} criteria={result.criteria} costVnd={result.total_cost_vnd} />
            </TiltCard>
            <div className="grid content-start gap-5">
              <dl className="grid grid-cols-3 divide-x divide-foreground/8 rounded-2xl border border-foreground/8 bg-card shadow-[0_1px_2px_rgba(20,35,27,0.03)]">
                <Stat label={t("Buổi sáng", "Morning")} value={t(`${routine.am.length} bước`, `${routine.am.length} steps`)} />
                <Stat label={t("Buổi tối", "Evening")} value={t(`${routine.pm.length} bước`, `${routine.pm.length} steps`)} />
                <Stat label={t("Lịch tuần", "Weekly plan")} value={cycling ? "Skin cycling" : t("Mỗi tối", "Every night")} />
              </dl>
              {attention.length > 0 ? (
                <section aria-labelledby="attention-heading">
                  <h2 id="attention-heading" className="mb-2 text-sm font-semibold">
                    {t("Cần chú ý", "Needs attention")}
                  </h2>
                  <ul className="grid gap-2">
                    {attention.map((i, n) => (
                      <li key={`${i.code}-${n}`} className="flex gap-3 rounded-2xl border border-foreground/8 bg-card px-3.5 py-3 text-sm leading-snug">
                        <span className={cn("mt-1.5 size-2 shrink-0 rounded-full", SEVERITY_DOT[i.severity])} aria-hidden="true" />
                        <span>{i.message}</span>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : (
                <p className="rounded-2xl bg-good-soft px-3.5 py-3 text-sm">{t("Không có cảnh báo nào. Routine của bạn đang ổn định.", "No warnings. Your routine looks steady.")}</p>
              )}
              {attention.some((i) => i.fix) && (
                <Link href="/builder" className="group inline-flex w-fit items-center gap-1 text-sm font-medium text-primary">
                  {t("Có gợi ý sửa nhanh trong builder", "Quick fixes are waiting in the builder")}
                  <ArrowRightIcon className="size-4 transition-transform group-hover:translate-x-0.5" />
                </Link>
              )}
            </div>
          </div>
        ) : (
          <Card className="rounded-3xl [--card-spacing:--spacing(8)]">
            <CardContent className="flex flex-col items-start justify-between gap-6 sm:flex-row sm:items-center">
              <div className="grid justify-items-start gap-4">
                <span className="grid size-11 place-items-center rounded-2xl bg-accent text-accent-foreground">
                  <ListChecksIcon />
                </span>
                <div>
                  <h2 className="font-serif text-2xl font-light tracking-tight">{steps ? t("Routine chưa được chấm điểm", "Your routine has not been scored") : t("Bạn chưa có routine nào", "You have no routine yet")}</h2>
                  <p className="mt-1.5 max-w-md text-sm text-muted-foreground">
                    {t(
                      "Thêm sữa rửa mặt, kem dưỡng và kem chống nắng là đủ một routine cơ bản. Điểm sẽ hiện ngay khi bạn thêm sản phẩm.",
                      "A cleanser, moisturizer and sunscreen make a basic routine. The score appears as soon as you add products.",
                    )}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2.5">
                  <Button asChild size="lg" className="h-10 px-5">
                    <Link href="/builder">{t("Dựng routine đầu tiên", "Build your first routine")}</Link>
                  </Button>
                  <Button asChild size="lg" variant="secondary" className="h-10 px-5">
                    <Link href="/ai">{t("Hỏi trợ lý AI", "Ask the AI assistant")}</Link>
                  </Button>
                </div>
              </div>
              <img
                src="/landing/cica-smile.webp"
                alt=""
                aria-hidden="true"
                className="hidden size-36 shrink-0 object-contain drop-shadow-sm sm:block"
              />
            </CardContent>
          </Card>
        )}

        <div className="grid gap-6">
          {prefs.show_today && routine && routine.am.length + routine.pm.length > 0 && <TodayCard routine={routine} />}
          <Card>
            <CardHeader>
              <CardTitle>{t("Hồ sơ da", "Skin profile")}</CardTitle>
              <CardDescription>{profile ? t("Điểm routine được tính theo hồ sơ này.", "Your routine is scored with this profile.") : t("Chưa có hồ sơ da.", "No skin profile yet.")}</CardDescription>
              <CardAction>
                <Button asChild size="sm" variant="outline">
                  <Link href={profile ? "/account?tab=skin" : "/quiz"}>{profile ? t("Chỉnh sửa", "Edit") : t("Làm quiz", "Take the quiz")}</Link>
                </Button>
              </CardAction>
            </CardHeader>
            {profile && (
              <CardContent className="grid gap-3 text-sm">
                <p>
                  <span className="font-medium">{label("skin_types", profile.skin_type)}</span>
                  <span className="text-muted-foreground">, {label("sensitivities", profile.sensitivity).toLowerCase()}</span>
                </p>
                <p className="text-muted-foreground">
                  {label("weathers", profile.weather)} · {label("makeups", profile.makeup)}
                </p>
                {profile.concerns.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {profile.concerns.map((c) => (
                      <Badge key={c} variant="secondary" className="bg-accent text-accent-foreground">
                        {label("concerns", c)}
                      </Badge>
                    ))}
                  </div>
                )}
                {avoid.length > 0 && (
                  <p className="text-muted-foreground">
                    <span className="font-medium text-danger">{t("Tránh", "Avoid")}:</span> {avoid.join(", ")}
                  </p>
                )}
                <p className="num text-muted-foreground">
                  {t("Ngân sách", "Budget")}: {profile.budget_vnd ? formatVnd(profile.budget_vnd) : t("không giới hạn", "no limit")}
                </p>
              </CardContent>
            )}
          </Card>

          <nav aria-label={t("Công cụ", "Tools")} className="grid divide-y divide-foreground/6 overflow-hidden rounded-2xl border border-foreground/8 bg-card shadow-[0_1px_2px_rgba(20,35,27,0.03)]">
            {TOOLS.map((tool) => (
              <ToolLink key={tool.href} href={tool.href} icon={<tool.icon className="size-4" />} title={pick(tool.title)} text={pick(tool.text)} />
            ))}
          </nav>
        </div>
      </FadeIn>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="px-3 py-3 sm:px-4">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="num mt-0.5 text-sm font-semibold sm:text-base">{value}</dd>
    </div>
  );
}

function ToolLink({ href, icon, title, text }: { href: string; icon: ReactNode; title: string; text: string }) {
  return (
    <Link href={href} className="group flex items-center gap-3 px-4 py-3.5 outline-none hover:bg-muted/60 focus-visible:bg-muted">
      <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-accent text-accent-foreground">{icon}</span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-medium">{title}</span>
        <span className="block text-xs text-muted-foreground">{text}</span>
      </span>
      <ChevronRightIcon className="size-4 text-muted-foreground transition-transform group-hover:translate-x-0.5" />
    </Link>
  );
}
