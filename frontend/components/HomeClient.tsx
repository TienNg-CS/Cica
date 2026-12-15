"use client";

// Unified Home for signed-in users: keeps the full Cica landing experience & animations
// (FaceScanner hero, 3D rotating Services ring, scroll-pinned SkinReport, BrandRing,
// CicaTurn AI section, Closing) seamlessly woven with the user's live routine dashboard.

import { ArrowRightIcon, ChevronRightIcon, FlaskConicalIcon, ListChecksIcon, SparklesIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { useAvoidLabels } from "@/components/AllergyFields";
import { BotanicalPill } from "@/components/Editorial";
import { TiltCard } from "@/components/fx/TiltCard";
import { BrandRing } from "@/components/landing/BrandRing";
import { Closing } from "@/components/landing/Closing";
import { Hero } from "@/components/landing/Hero";
import { LandingNav } from "@/components/landing/LandingNav";
import { MindfulSection } from "@/components/landing/MindfulSection";
import { Services } from "@/components/landing/Services";
import { SkinReport } from "@/components/landing/SkinReport";
import { FadeIn } from "@/components/motion";
import { ScoreLabel } from "@/components/ScoreLabel";
import { TodayCard } from "@/components/TodayCard";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, formatVnd } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n, type Lang } from "@/lib/i18n";
import { useMeta } from "@/lib/meta";
import { usePrefs } from "@/lib/prefs";
import { loadProfile, loadRoutine } from "@/lib/storage";
import { DEFAULT_PROFILE, type Profile, type Routine, type ScoreResult, type User } from "@/lib/types";
import { useNow } from "@/lib/useNow";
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
  const amSteps = routine?.am.length ?? 0;
  const pmSteps = routine?.pm.length ?? 0;
  const steps = amSteps + pmSteps;
  const cycling = routine?.pm_days && Object.keys(routine.pm_days).length > 0;
  const attention = (result?.issues ?? []).filter((i) => i.severity !== "info").slice(0, 3);
  const hour = now?.getHours();
  const greeting =
    hour === undefined
      ? t("Xin chào", "Hello")
      : hour < 11
        ? t("Chào buổi sáng", "Good morning")
        : hour < 18
          ? t("Chào buổi chiều", "Good afternoon")
          : t("Chào buổi tối", "Good evening");
  const today = now
    ? new Intl.DateTimeFormat(locale, { weekday: "long", day: "numeric", month: "long" }).format(now)
    : t("Hôm nay", "Today");

  const skinSummary = result
    ? attention.length > 0
      ? attention[0].message
      : t(
          `Hợp ${profile ? label("skin_types", profile.skin_type).toLowerCase() : "làn da của bạn"}, không có cảnh báo xung đột.`,
          `Suits ${profile ? label("skin_types", profile.skin_type).toLowerCase() : "your skin"}, with no clashing actives.`,
        )
    : null;

  return (
    <div className="landing min-h-dvh overflow-x-clip font-sans">
      <LandingNav mode="app" />

      <main>
        {/* 1. Full Landing Hero with FaceScanner + User's live greeting & stats */}
        <div data-testid="home-hero">
          <Hero
            live={{
              greeting,
              name,
              today,
              score: result?.total ?? null,
              grade: result?.grade ?? null,
              steps,
              amSteps,
              pmSteps,
            }}
          />
        </div>

        {/* 2. Live Personal Studio Band — real score breakdown, Today's routine, alerts & skin profile */}
        <section
          id="dashboard"
          aria-labelledby="studio-heading"
          className="scroll-mt-20 border-t border-(--l-ink)/8 bg-(--l-bg) px-5 py-16 sm:px-8 lg:py-24"
        >
          <div className="mx-auto max-w-[1360px]">
            <div className="mb-10 flex flex-wrap items-end justify-between gap-4">
              <div>
                <BotanicalPill>{t("Bảng điều khiển trực tiếp của bạn", "Your live skincare studio")}</BotanicalPill>
                <h2
                  id="studio-heading"
                  className="mt-4 font-serif text-3xl leading-[1.08] font-light tracking-[-0.035em] text-(--l-ink) sm:text-[2.6rem]"
                >
                  {t("Routine & hồ sơ da hiện tại", "Your current routine & skin profile")}
                </h2>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button asChild size="lg" className="h-10 px-5">
                  <Link href="/builder">
                    {t("Mở Routine builder", "Open Routine builder")}
                    <ArrowRightIcon className="size-4" />
                  </Link>
                </Button>
                <Button asChild size="lg" variant="outline" className="h-10 bg-white/80 px-5">
                  <Link href="/products">{t("Kho sản phẩm", "Products")}</Link>
                </Button>
              </div>
            </div>

            <FadeIn delay={0.05} className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_23rem]">
              {result && routine ? (
                <div className="grid gap-6 md:grid-cols-[minmax(0,21rem)_1fr]">
                  <TiltCard max={6}>
                    <ScoreLabel
                      total={result.total}
                      grade={result.grade}
                      criteria={result.criteria}
                      costVnd={result.total_cost_vnd}
                    />
                  </TiltCard>
                  <div className="grid content-start gap-5">
                    <dl className="grid grid-cols-3 divide-x divide-foreground/8 rounded-2xl border border-foreground/8 bg-card shadow-[0_1px_2px_rgba(20,35,27,0.03)]">
                      <Stat label={t("Buổi sáng", "Morning")} value={t(`${routine.am.length} bước`, `${routine.am.length} steps`)} />
                      <Stat label={t("Buổi tối", "Evening")} value={t(`${routine.pm.length} bước`, `${routine.pm.length} steps`)} />
                      <Stat label={t("Lịch tuần", "Weekly plan")} value={cycling ? "Skin cycling" : t("Mỗi tối", "Every night")} />
                    </dl>
                    {attention.length > 0 ? (
                      <section aria-labelledby="attention-heading">
                        <h3 id="attention-heading" className="mb-2 text-sm font-semibold">
                          {t("Cần chú ý", "Needs attention")}
                        </h3>
                        <ul className="grid gap-2">
                          {attention.map((i, n) => (
                            <li
                              key={`${i.code}-${n}`}
                              className="flex gap-3 rounded-2xl border border-foreground/8 bg-card px-4 py-3 text-sm leading-snug"
                            >
                              <span className={cn("mt-1.5 size-2 shrink-0 rounded-full", SEVERITY_DOT[i.severity])} aria-hidden="true" />
                              <span>{i.message}</span>
                            </li>
                          ))}
                        </ul>
                      </section>
                    ) : (
                      <p className="rounded-2xl bg-good-soft px-4 py-3 text-sm">
                        {t("Không có cảnh báo nào. Routine của bạn đang ổn định.", "No warnings. Your routine looks steady.")}
                      </p>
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
                        <h3 className="font-serif text-2xl font-light tracking-tight">
                          {steps ? t("Routine chưa được chấm điểm", "Your routine has not been scored") : t("Bạn chưa có routine nào", "You have no routine yet")}
                        </h3>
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
                    <CardDescription>
                      {profile ? t("Điểm routine được tính theo hồ sơ này.", "Your routine is scored with this profile.") : t("Chưa có hồ sơ da.", "No skin profile yet.")}
                    </CardDescription>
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

                <nav
                  aria-label={t("Công cụ", "Tools")}
                  className="grid divide-y divide-foreground/6 overflow-hidden rounded-2xl border border-foreground/8 bg-card shadow-[0_1px_2px_rgba(20,35,27,0.03)]"
                >
                  {TOOLS.map((tool) => (
                    <ToolLink key={tool.href} href={tool.href} icon={<tool.icon className="size-4" />} title={pick(tool.title)} text={pick(tool.text)} />
                  ))}
                </nav>
              </div>
            </FadeIn>
          </div>
        </section>

        {/* 3. Full 3D Rotating Services Ring over Leaves (all 8 cards open real tools) */}
        <Services />

        {/* 4. Full Scroll-Pinned Face Scan & Skin Report (hydrated with user's live score) */}
        <SkinReport
          live={{
            score: result?.total ?? null,
            grade: result?.grade ?? null,
            summary: skinSummary,
            hasRoutine: steps > 0,
          }}
        />

        {/* 5. Rotating Botanical Philosophy Ring */}
        <BrandRing />

        {/* 6. Scroll-Pinned 3D Cica Twirl & AI Guidance */}
        <MindfulSection />

        {/* 7. Bobbing Cica Closing CTA & Contact Footer */}
        <Closing signedIn />
      </main>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="px-3 py-3.5 sm:px-4">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="num mt-0.5 text-sm font-semibold sm:text-base">{value}</dd>
    </div>
  );
}

function ToolLink({ href, icon, title, text }: { href: string; icon: ReactNode; title: string; text: string }) {
  return (
    <Link href={href} className="group flex items-center gap-3 px-4 py-3.5 outline-none hover:bg-muted/60 focus-visible:bg-muted">
      <span className="grid size-8 shrink-0 place-items-center rounded-xl bg-accent text-accent-foreground">{icon}</span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-medium">{title}</span>
        <span className="block text-xs text-muted-foreground">{text}</span>
      </span>
      <ChevronRightIcon className="size-4 text-muted-foreground transition-transform group-hover:translate-x-0.5" />
    </Link>
  );
}
