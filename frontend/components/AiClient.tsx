"use client";

import {
  AlertTriangleIcon,
  ArrowRightIcon,
  BookOpenIcon,
  ClipboardListIcon,
  CloudSunIcon,
  FlaskConicalIcon,
  LayersIcon,
  PlusIcon,
  SendHorizontalIcon,
  ShieldCheckIcon,
  SlidersHorizontalIcon,
  SparklesIcon,
  TargetIcon,
  UserCheckIcon,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { AiProductCards } from "@/components/AiProductCards";
import { AiRoutineCard } from "@/components/AiRoutineCard";
import { AiSkinQuizDialog, type AiQuizResult, type QuizSkinType } from "@/components/AiSkinQuizDialog";
import { Disclaimer } from "@/components/SiteChrome";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { parseInline } from "@/lib/inlineMarkdown";
import { loadProfile, saveProfile } from "@/lib/storage";
import type {
  AiCitation,
  AiFrameLink,
  AiInlinePrompt,
  AiInteractionFact,
  AiMeta,
  AiProductCardData,
  AiRoutineCardData,
  AiWeather,
  Profile,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface Message {
  id: number;
  role: "user" | "assistant";
  text: string;
  hardStop?: boolean;
  routineCard?: AiRoutineCardData | null;
  frame?: AiFrameLink | null;
  builderHandoffUrl?: string | null;
  interactions?: AiInteractionFact[];
  citations?: AiCitation[];
  products?: AiProductCardData[];
  inlinePrompt?: AiInlinePrompt | null;
}

const SUGGESTIONS = [
  {
    tag: { vi: "Tìm sản phẩm", en: "Product search" },
    vi: "Gợi ý sữa rửa mặt cho da dầu không hương liệu dưới 300k",
    en: "Recommend a fragrance-free cleanser for oily skin under 300k",
  },
  {
    tag: { vi: "So sánh sản phẩm", en: "Compare products" },
    vi: "So sánh kem chống nắng Anessa với La Roche-Posay",
    en: "Compare Anessa vs La Roche-Posay sunscreens",
  },
  {
    tag: { vi: "Kiểm tra tương khắc", en: "Interaction check" },
    vi: "Dùng retinol chung với BHA được không?",
    en: "Can I use retinol together with BHA?",
  },
  {
    tag: { vi: "Phân biệt tình trạng", en: "Skin signals" },
    vi: "Phân biệt đẩy mụn Purging với kích ứng Breakout?",
    en: "How do I tell Purging apart from Irritation?",
  },
  {
    tag: { vi: "Soi bảng INCI", en: "Full INCI audit" },
    vi: "Review bảng thành phần Paula's Choice BHA 2%",
    en: "Audit the Full INCI of Paula's Choice BHA 2%",
  },
  {
    tag: { vi: "Lên routine", en: "Build routine" },
    vi: "Da mình dầu, hay nổi mụn ở trán, nên bắt đầu từ đâu?",
    en: "My skin is oily with forehead breakouts. Where do I start?",
  },
];

const WELCOME: Message = { id: 0, role: "assistant", text: "" };
const WELCOME_TEXT = {
  vi: "Kể về làn da, tìm sản phẩm phù hợp trong kho 989 SKU, soi bảng INCI, hoặc kiểm tra tương khắc giữa 2 hoạt chất — mình sẽ lên lịch Sáng/Tối an toàn và mở thẳng trong Routine builder.",
  en: "Describe your skin, search 989 verified SKUs, audit Full INCI lists, or check active interactions — I will build a safe AM/PM routine you can open straight in the Routine builder.",
};

function relationStyle(rel: string): string {
  if (rel.startsWith("X")) return "border-danger/35 bg-danger-soft/75 text-foreground";
  if (rel.startsWith("!")) return "border-warning/35 bg-warning-soft/75 text-foreground";
  if (rel.startsWith("++")) return "border-good/35 bg-good-soft/75 text-foreground";
  return "border-border bg-card text-foreground";
}

function relationBadgeStyle(rel: string): string {
  if (rel.startsWith("X")) return "border-danger/40 bg-danger/10 text-danger";
  if (rel.startsWith("!")) return "border-warning/40 bg-warning/10 text-warning";
  if (rel.startsWith("++")) return "border-good/40 bg-good/10 text-good";
  return "border-border text-muted-foreground";
}

export function AiClient({
  initialAiMeta = null,
  initialProfile = null,
}: {
  initialAiMeta?: AiMeta | null;
  initialProfile?: Profile | null;
}) {
  const [messages, setMessages] = useState<Message[]>([WELCOME]);
  const [input, setInput] = useState("");
  const [thinking, setThinking] = useState(false);
  const [profile, setProfile] = useState<Profile | null>(initialProfile);
  const [aiMeta, setAiMeta] = useState<AiMeta | null>(initialAiMeta);
  const [weather, setWeather] = useState<AiWeather>("hot_humid");
  const [level, setLevel] = useState<number>(2);
  const [quickGoal, setQuickGoal] = useState<number>(3);
  const [quizOpen, setQuizOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [aiSkinType, setAiSkinType] = useState<QuizSkinType | null>(null);
  const [existingActives, setExistingActives] = useState<number[]>([]);
  const [hasBarrierDamage, setHasBarrierDamage] = useState(false);
  const [hasFungalAcne, setHasFungalAcne] = useState(false);
  const [hasEyeConcern, setHasEyeConcern] = useState(false);
  const [quizSummary, setQuizSummary] = useState<string | null>(null);
  const { t, pick } = useI18n();
  const { status } = useAuth();
  const signedIn = status === "signed-in";
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!initialAiMeta) {
      api.aiMeta().then(setAiMeta).catch(() => undefined);
    }
    if (initialProfile) return;
    const local = loadProfile();
    if (local) setProfile(local);
    if (!signedIn) return;
    api
      .getState()
      .then((st) => {
        if (st.profile) setProfile(st.profile);
      })
      .catch(() => undefined);
  }, [initialAiMeta, initialProfile, signedIn]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, thinking]);

  const send = async (text: string) => {
    const content = text.trim();
    if (!content || thinking) return;

    const history = messages
      .filter((m) => m.id !== 0)
      .slice(-10)
      .map((m) => ({ role: m.role, text: m.text }));

    setMessages((m) => [...m, { id: Date.now(), role: "user", text: content }]);
    setInput("");
    setThinking(true);

    try {
      const res = await api.aiChat({
        message: content,
        history,
        profile,
        weather,
        level,
        existing_actives: existingActives,
        has_barrier_damage: hasBarrierDamage,
        has_fungal_acne: hasFungalAcne,
      });
      setMessages((m) => [
        ...m,
        {
          id: Date.now() + 1,
          role: "assistant",
          text: res.reply,
          hardStop: res.hard_stop,
          routineCard: res.routine_card,
          frame: res.frame,
          builderHandoffUrl: res.builder_handoff_url,
          interactions: res.interactions,
          citations: res.citations,
          products: res.products,
          inlinePrompt: res.inline_prompt,
        },
      ]);
      if (res.intent === "skin_quiz") {
        setQuizOpen(true);
      }
    } catch (err) {
      setMessages((m) => [
        ...m,
        {
          id: Date.now() + 1,
          role: "assistant",
          text: errorMessage(err, t("Không thể kết nối tới trợ lý AI. Hãy kiểm tra backend đang chạy.", "Could not reach the AI assistant.")),
        },
      ]);
    } finally {
      setThinking(false);
    }
  };

  const runQuickSolve = async () => {
    if (thinking) return;
    setDrawerOpen(false);
    const goalLabel = aiMeta?.goals.find((g) => g.idx === quickGoal)?.label ?? `#${quickGoal + 1}`;
    const skinMap: Record<string, "oily" | "combo_oily" | "combo_dry" | "dry"> = {
      oily: "oily",
      dry: "dry",
      combination: "combo_oily",
      normal: "combo_oily",
    };
    const sensMap: Record<string, "low" | "med" | "high"> = { low: "low", medium: "med", high: "high" };
    const expMap: Record<string, "new" | "mid" | "pro"> = { beginner: "new", intermediate: "mid", advanced: "pro" };

    setMessages((m) => [
      ...m,
      {
        id: Date.now(),
        role: "user",
        text: t(`Lên khung routine nhanh cho mục tiêu: ${goalLabel} (Level ${level})`, `Build quick routine frame for: ${goalLabel} (Level ${level})`),
      },
    ]);
    setThinking(true);
    try {
      const res = await api.aiSolve({
        active_goal: quickGoal,
        skin_type: aiSkinType ?? (profile ? skinMap[profile.skin_type] ?? "combo_oily" : "combo_oily"),
        weather,
        sensitivity: profile ? sensMap[profile.sensitivity] ?? "med" : "med",
        experience: profile ? expMap[profile.experience] ?? "new" : "new",
        level,
        budget_vnd: profile?.budget_vnd ?? null,
        existing_actives: existingActives,
        has_barrier_damage: hasBarrierDamage,
        has_fungal_acne: hasFungalAcne,
        has_eye_concern: hasEyeConcern,
        profile,
        save_frame: true,
      });
      setMessages((m) => [
        ...m,
        {
          id: Date.now() + 1,
          role: "assistant",
          hardStop: res.gate_action !== "PROCEED",
          text:
            res.gate_action !== "PROCEED"
              ? res.reason || t("Cần tham khảo bác sĩ da liễu.", "Please consult a dermatologist.")
              : t(
                  `Đã giải xong khung routine chuẩn 22/22 luật an toàn cho mục tiêu **${res.routine_card?.eff_goal_name}**. Bạn có thể xem lịch 4 tối bên dưới và bấm mở thẳng trong Routine builder!`,
                  `Solved a verified 22/22-invariant routine frame for **${res.routine_card?.eff_goal_name}**. Inspect the 4-night schedule below or open it in the Routine builder!`,
                ),
          routineCard: res.routine_card,
          frame: res.frame,
        },
      ]);
    } catch (err) {
      setMessages((m) => [
        ...m,
        {
          id: Date.now() + 1,
          role: "assistant",
          text: errorMessage(err, t("Không thể tính routine lúc này.", "Could not solve routine right now.")),
        },
      ]);
    } finally {
      setThinking(false);
    }
  };

  const handleQuizComplete = async (res: AiQuizResult, solveImmediately: boolean) => {
    setProfile(res.profile);
    setAiSkinType(res.aiSkinType);
    setWeather(res.weather);
    setLevel(res.level);
    setQuickGoal(res.activeGoal);
    setExistingActives(res.existingActives);
    setHasBarrierDamage(res.hasBarrierDamage);
    setHasFungalAcne(res.hasFungalAcne);
    setHasEyeConcern(res.hasEyeConcern);
    setQuizSummary(res.summaryText);

    saveProfile(res.profile);
    if (signedIn) {
      api.putProfile(res.profile).catch(() => undefined);
    }

    if (!solveImmediately) {
      setMessages((m) => [
        ...m,
        {
          id: Date.now(),
          role: "user",
          text: t(`Đã hoàn thành Skin Quiz: ${res.summaryText}`, `Completed Skin Quiz: ${res.summaryText}`),
        },
        {
          id: Date.now() + 1,
          role: "assistant",
          text: t(
            `Mình đã lưu và đồng bộ hồ sơ làn da của bạn (**${res.summaryText}**). Từ giờ mọi câu hỏi về hoạt chất, thứ tự thoa hay xử lý kích ứng đều sẽ được cá nhân hóa theo đúng nền da này! Bạn muốn hỏi gì trước?`,
            `Saved and synced your skin profile (**${res.summaryText}**). All answers about actives, layering, and troubleshooting will now be tailored to your skin! What would you like to ask first?`,
          ),
          inlinePrompt: {
            question: "",
            field: "quiz_next",
            options: [
              {
                label: t("Thứ tự thoa chuẩn cho nền da mình", "Best layering order for my skin"),
                value: t("Thứ tự bôi skincare chuẩn 7 tầng cho nền da mình là gì?", "What is the proper skincare layering order for my skin?"),
              },
              {
                label: t("Hoạt chất nào hợp mục tiêu của mình?", "Which actives fit my goal?"),
                value: t("Với hồ sơ da vừa làm quiz, mình nên ưu tiên những hoạt chất nào và cần tránh chất nào?", "Based on my quiz profile, which actives should I prioritize and avoid?"),
              },
              {
                label: t("Lộ trình làm quen hoạt chất an toàn", "Safe onboarding plan"),
                value: t("Cách làm quen hoạt chất mới và Patch Test an toàn cho da mình?", "How should I safely patch test and onboard new actives for my skin?"),
              },
            ],
          },
        },
      ]);
      return;
    }

    setMessages((m) => [
      ...m,
      {
        id: Date.now(),
        role: "user",
        text: t(`Hoàn thành Skin Quiz & lên khung routine: ${res.summaryText}`, `Completed Skin Quiz & solve routine: ${res.summaryText}`),
      },
    ]);
    setThinking(true);
    try {
      const solved = await api.aiSolve({
        active_goal: res.activeGoal,
        skin_type: res.aiSkinType,
        weather: res.weather,
        sensitivity: res.sensitivity,
        experience: res.experience,
        level: res.level,
        budget_vnd: res.profile.budget_vnd ?? null,
        existing_actives: res.existingActives,
        has_barrier_damage: res.hasBarrierDamage,
        has_fungal_acne: res.hasFungalAcne,
        has_eye_concern: res.hasEyeConcern,
        profile: res.profile,
        save_frame: true,
      });
      setMessages((m) => [
        ...m,
        {
          id: Date.now() + 1,
          role: "assistant",
          hardStop: solved.gate_action !== "PROCEED",
          text:
            solved.gate_action !== "PROCEED"
              ? solved.reason || t("Cần tham khảo bác sĩ da liễu.", "Please consult a dermatologist.")
              : t(
                  `Đã đồng bộ hồ sơ Skin Quiz và giải xong khung routine an toàn 22/22 luật cho mục tiêu **${solved.routine_card?.eff_goal_name}**. Bạn có thể xem chi tiết bên dưới hoặc mở thẳng trong Routine builder!`,
                  `Synced your Skin Quiz profile and solved a verified 22/22-invariant routine for **${solved.routine_card?.eff_goal_name}**. Review it below or open it in the Routine builder!`,
                ),
          routineCard: solved.routine_card,
          frame: solved.frame,
        },
      ]);
    } catch (err) {
      setMessages((m) => [
        ...m,
        {
          id: Date.now() + 1,
          role: "assistant",
          text: errorMessage(err, t("Đã lưu hồ sơ Quiz nhưng chưa tính được khung routine lúc này.", "Saved your quiz profile, but could not solve a routine right now.")),
        },
      ]);
    } finally {
      setThinking(false);
    }
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    void send(input);
  };

  const resetChat = () => {
    setMessages([WELCOME]);
    setDrawerOpen(false);
  };

  const fresh = messages.length === 1;

  const controlsPanel = (
    <div className="flex h-full flex-col gap-3">
      <Button onClick={resetChat} className="h-10 w-full justify-center shadow-xs">
        <PlusIcon className="size-4" />
        {t("Cuộc trò chuyện mới", "New conversation")}
      </Button>

      <Card className="gap-3.5 border-border/80 bg-card/95 p-4 text-xs shadow-xs">
        <div className="flex items-center justify-between gap-2 border-b pb-2.5">
          <div className="flex items-center gap-2 font-semibold text-foreground">
            <span className="grid size-6 place-items-center rounded-md bg-accent text-accent-foreground">
              <SlidersHorizontalIcon className="size-3.5" />
            </span>
            <span>{t("Cấu hình CP-SAT", "CP-SAT Controls")}</span>
          </div>
          <Badge variant="outline" className="font-mono text-[11px] text-primary">
            22 {t("luật", "rules")}
          </Badge>
        </div>

        <div className="grid gap-1.5">
          <Label htmlFor="ai-weather" className="flex items-center gap-1.5 text-xs text-muted-foreground">
            <CloudSunIcon className="size-3.5 text-primary/80" />
            {t("Môi trường / Thời tiết VN", "Environment / Weather")}
          </Label>
          <NativeSelect id="ai-weather" className="h-9 w-full text-xs" value={weather} onChange={(e) => setWeather(e.target.value as AiWeather)}>
            <NativeSelectOption value="hot_humid">{t("Nóng ẩm / Ngoài trời", "Hot & humid")}</NativeSelectOption>
            <NativeSelectOption value="ac_office">{t("Điều hòa văn phòng", "AC office")}</NativeSelectOption>
            <NativeSelectOption value="cold_dry">{t("Lạnh / Hanh khô", "Cold & dry")}</NativeSelectOption>
          </NativeSelect>
        </div>

        <div className="grid gap-1.5">
          <Label htmlFor="ai-level" className="flex items-center gap-1.5 text-xs text-muted-foreground">
            <LayersIcon className="size-3.5 text-primary/80" />
            {t("Độ dài chu trình", "Routine level")}
          </Label>
          <NativeSelect id="ai-level" className="h-9 w-full text-xs" value={String(level)} onChange={(e) => setLevel(Number(e.target.value))}>
            <NativeSelectOption value="1">{t("Level 1 — Cơ bản (3–4 bước)", "Level 1 — Minimal")}</NativeSelectOption>
            <NativeSelectOption value="2">{t("Level 2 — Tiêu chuẩn (5–6 bước)", "Level 2 — Balanced")}</NativeSelectOption>
            <NativeSelectOption value="3">{t("Level 3 — Chuyên sâu Cycling", "Level 3 — Advanced Cycling")}</NativeSelectOption>
          </NativeSelect>
        </div>

        {aiMeta && (
          <div className="grid gap-2 border-t pt-3">
            <Label htmlFor="ai-quick-goal" className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <TargetIcon className="size-3.5 text-primary/80" />
              {t("Chọn nhanh mục tiêu", "Quick-pick a goal")}
            </Label>
            <NativeSelect
              id="ai-quick-goal"
              className="h-9 w-full text-xs"
              value={String(quickGoal)}
              onChange={(e) => setQuickGoal(Number(e.target.value))}
            >
              {aiMeta.goals.map((g) => (
                <NativeSelectOption key={g.idx} value={String(g.idx)}>
                  {g.label}
                </NativeSelectOption>
              ))}
            </NativeSelect>
            <Button type="button" size="sm" variant="secondary" className="h-9 font-medium" disabled={thinking} onClick={() => void runQuickSolve()}>
              <SparklesIcon className="size-3.5 text-primary" />
              {t("Lên Routine ngay", "Generate Routine")}
            </Button>
          </div>
        )}
      </Card>

      <div className="grid gap-2.5 rounded-xl border border-border/80 bg-card/90 p-3.5 text-xs shadow-2xs">
        <div className="flex items-center gap-2 font-semibold text-foreground">
          <UserCheckIcon className="size-3.5 text-primary" />
          <span>{t("Hồ sơ làn da", "Skin profile")}</span>
        </div>
        {quizSummary ? (
          <p className="leading-relaxed text-muted-foreground">
            <strong className="text-foreground">{quizSummary}</strong>
          </p>
        ) : profile ? (
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="rounded-md bg-accent px-2 py-0.5 font-medium text-accent-foreground">
              {profile.skin_type} · {profile.sensitivity}
            </span>
          </div>
        ) : (
          <p className="leading-relaxed text-muted-foreground">
            {t("Làm nhanh Skin Quiz 1 phút để AI tư vấn sát hơn.", "Take the 1-min Skin Quiz for tailored advice.")}
          </p>
        )}
        <Button
          type="button"
          size="sm"
          variant="outline"
          className="h-8 w-full bg-background/80"
          onClick={() => {
            setDrawerOpen(false);
            setQuizOpen(true);
          }}
        >
          <ClipboardListIcon className="size-3.5 text-primary" />
          {quizSummary || profile ? t("Cập nhật Skin Quiz", "Update Skin Quiz") : t("Làm Skin Quiz (1 phút)", "Take 1-min Skin Quiz")}
        </Button>
      </div>

      <p className="mt-auto border-t px-1 pt-3 text-xs leading-relaxed text-muted-foreground">
        {t("Khung routine trợ lý tạo sẽ mở thẳng được trong", "Routine frames from the assistant open directly in the")}{" "}
        <Link href="/builder" className="font-medium text-primary underline-offset-4 hover:underline">
          Routine builder
        </Link>
        .
      </p>
    </div>
  );

  return (
    <div className="grid h-[calc(100dvh-9.5rem)] min-h-[36rem] gap-4 lg:grid-cols-[18.5rem_1fr]">
      <aside className="hidden min-h-0 overflow-y-auto lg:block" aria-label={t("Điều khiển trợ lý AI", "AI controls")}>
        {controlsPanel}
      </aside>

      <Card className="min-h-0 gap-0 overflow-hidden border-border/80 py-0 shadow-sm" aria-label={t("Trợ lý AI", "AI assistant")}>
        <header className="flex items-center gap-3 border-b bg-gradient-to-r from-accent/40 via-card to-card px-4 py-3 sm:px-5">
          <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-primary text-primary-foreground shadow-xs" aria-hidden="true">
            <FlaskConicalIcon className="size-4" />
          </span>
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <p className="truncate font-semibold tracking-tight">{t("Trợ lý chăm sóc da AI", "AI Skincare Advisor")}</p>
              <Badge variant="secondary" className="hidden bg-background/80 font-mono text-[11px] sm:inline-flex">
                <span className="mr-1.5 inline-block size-1.5 rounded-full bg-good" aria-hidden="true" />
                {aiMeta?.ai_llm_enabled ? "CP-SAT + LLM" : "CP-SAT + KB"}
              </Badge>
            </div>
            <p className="truncate text-xs text-muted-foreground">
              {t("55 hoạt chất · 22 luật an toàn · 989 sản phẩm · 407 cặp tương khắc", "55 actives · 22 safety invariants · 989 SKUs · 407 interaction pairs")}
            </p>
          </div>

          <div className="flex items-center gap-1.5">
            <Button type="button" size="sm" variant="outline" className="h-8 gap-1.5 bg-background/80 text-xs" onClick={() => setQuizOpen(true)}>
              <ClipboardListIcon className="size-3.5 text-primary" />
              <span className="hidden sm:inline">{t("Skin Quiz", "Skin Quiz")}</span>
            </Button>
            <div className="flex items-center gap-1 lg:hidden">
              <Button type="button" size="icon-sm" variant="ghost" onClick={resetChat} aria-label={t("Cuộc trò chuyện mới", "New conversation")}>
                <PlusIcon className="size-4" />
              </Button>
              <Sheet open={drawerOpen} onOpenChange={setDrawerOpen}>
                <SheetTrigger asChild>
                  <Button type="button" size="sm" variant="outline" className="h-8 gap-1.5 bg-background/80 text-xs">
                    <SlidersHorizontalIcon className="size-3.5" />
                    <span className="hidden xs:inline">{t("Cấu hình", "Controls")}</span>
                  </Button>
                </SheetTrigger>
                <SheetContent side="left" className="w-80 overflow-y-auto">
                  <SheetHeader className="pb-2">
                    <SheetTitle className="flex items-center gap-2 text-base">
                      <FlaskConicalIcon className="size-4 text-primary" />
                      {t("Cấu hình trợ lý AI", "AI Assistant Controls")}
                    </SheetTitle>
                  </SheetHeader>
                  <div className="px-4 pb-6">{controlsPanel}</div>
                </SheetContent>
              </Sheet>
            </div>
          </div>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto bg-background/40 px-4 py-6 sm:px-6" aria-live="polite">
          <div className="mx-auto grid max-w-3xl gap-5">
            {fresh ? (
              <div className="grid gap-5 py-1">
                <div className="rounded-2xl border bg-card p-6 text-center shadow-xs sm:p-7">
                  <span className="mx-auto grid size-12 place-items-center rounded-2xl bg-accent text-accent-foreground">
                    <FlaskConicalIcon className="size-6" aria-hidden="true" />
                  </span>
                  <h1 className="mt-4 text-xl font-bold tracking-tight sm:text-2xl">
                    {t("Hỏi mọi điều về hoạt chất, sản phẩm & routine", "Ask anything about actives, products & routines")}
                  </h1>
                  <p className="mx-auto mt-2 max-w-xl text-sm leading-relaxed text-muted-foreground">
                    {pick(WELCOME_TEXT)}
                  </p>
                  <div className="mt-4 flex flex-wrap justify-center gap-2 text-xs text-muted-foreground">
                    <span className="inline-flex items-center gap-1 rounded-full border bg-background px-2.5 py-1">
                      <ShieldCheckIcon className="size-3.5 text-primary" />
                      {t("Kiểm toán 22 luật an toàn", "22 safety invariants")}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-full border bg-background px-2.5 py-1">
                      <BookOpenIcon className="size-3.5 text-primary" />
                      {t("Trích nguồn PubMed & 989 SKU", "PubMed citations & 989 SKUs")}
                    </span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-primary/25 bg-accent/35 px-4 py-3.5">
                  <div className="flex min-w-0 flex-1 items-start gap-3">
                    <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg bg-primary text-primary-foreground">
                      <ClipboardListIcon className="size-4" />
                    </span>
                    <div className="grid gap-0.5">
                      <p className="text-sm font-semibold text-foreground">
                        {t("Muốn AI cá nhân hóa chuẩn xác theo nền da của bạn?", "Want personalized answers tailored to your skin?")}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {t("Trả lời 6 bước Skin Quiz nhanh (an toàn, loại da, khí hậu, mục tiêu & dị ứng) ngay tại đây.", "Complete the 6-step Skin Quiz (safety gate, skin type, climate, goals & allergies) right here.")}
                      </p>
                    </div>
                  </div>
                  <Button type="button" size="sm" onClick={() => setQuizOpen(true)}>
                    <SparklesIcon className="size-3.5" />
                    {t("Bắt đầu Skin Quiz", "Start Skin Quiz")}
                  </Button>
                </div>

                <div className="grid gap-2.5 sm:grid-cols-2" data-testid="ai-suggestions">
                  {SUGGESTIONS.map((s) => (
                    <button
                      key={s.vi}
                      type="button"
                      onClick={() => void send(pick(s))}
                      className="group flex flex-col justify-between gap-2 rounded-xl border bg-card p-3.5 text-left transition-all duration-150 hover:-translate-y-0.5 hover:border-primary/45 hover:shadow-sm focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[11px] font-semibold tracking-wide text-primary uppercase">
                          {pick(s.tag)}
                        </span>
                        <ArrowRightIcon className="size-3.5 text-muted-foreground/60 transition-transform group-hover:translate-x-0.5 group-hover:text-primary" />
                      </div>
                      <span className="text-sm leading-snug text-foreground">{pick(s)}</span>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages
                .filter((m) => m.id !== 0)
                .map((m) => (
                  <div
                    key={m.id}
                    data-role={m.role}
                    className={cn(
                      "flex gap-3",
                      m.role === "user" ? "justify-end" : "items-start justify-start",
                    )}
                  >
                    {m.role === "assistant" && (
                      <span
                        className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-xl border bg-card text-primary shadow-2xs"
                        aria-hidden="true"
                      >
                        <FlaskConicalIcon className="size-4" />
                      </span>
                    )}

                    <div
                      className={cn(
                        "grid min-w-0 gap-2",
                        m.role === "user" ? "max-w-[85%] justify-items-end" : "flex-1 justify-items-start",
                      )}
                    >
                      <div
                        className={cn(
                          "rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap",
                          m.role === "user"
                            ? "rounded-br-md bg-primary text-primary-foreground shadow-xs"
                            : m.hardStop
                              ? "w-full rounded-tl-md border border-danger/40 bg-danger-soft/80 text-foreground"
                              : "max-w-full rounded-tl-md border bg-card text-card-foreground shadow-2xs",
                        )}
                      >
                        {m.hardStop && (
                          <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-danger">
                            <AlertTriangleIcon className="size-4" />
                            <span>{t("Khuyến nghị thăm khám y khoa", "Medical referral")}</span>
                          </div>
                        )}
                        {m.role === "assistant" ? <FormattedText text={m.text} /> : m.text}
                      </div>

                      {m.interactions && m.interactions.length > 0 && (
                        <div className="grid w-full gap-2">
                          {m.interactions.map((item, idx) => (
                            <div key={idx} className={cn("rounded-xl border px-3.5 py-2.5 text-xs shadow-2xs", relationStyle(item.relation))}>
                              <div className="flex flex-wrap items-center justify-between gap-2 font-semibold">
                                <span className="text-sm">
                                  {item.active_a} <span className="text-muted-foreground">+</span> {item.active_b}
                                </span>
                                <Badge variant="outline" className={cn("text-xs", relationBadgeStyle(item.relation))}>
                                  {item.level}
                                </Badge>
                              </div>
                              <p className="mt-1.5 leading-relaxed text-muted-foreground">{item.mechanism}</p>
                              <p className="mt-1.5 rounded-lg bg-background/70 px-2.5 py-1.5 font-medium text-foreground">
                                ➔ {item.guide}
                              </p>
                            </div>
                          ))}
                        </div>
                      )}

                      {m.inlinePrompt && (
                        <div className="flex flex-wrap gap-1.5 pt-0.5">
                          {m.inlinePrompt.options.map((opt) => (
                            <Button
                              key={opt.label}
                              type="button"
                              size="sm"
                              variant="outline"
                              className="bg-card hover:border-primary/50 hover:bg-accent/40"
                              disabled={thinking}
                              onClick={() => {
                                if (opt.value === "__OPEN_SKIN_QUIZ__") {
                                  setQuizOpen(true);
                                } else {
                                  void send(opt.value);
                                }
                              }}
                            >
                              {opt.label}
                            </Button>
                          ))}
                        </div>
                      )}

                      {m.products && m.products.length > 0 && (
                        <div className="w-full">
                          <AiProductCards products={m.products} />
                        </div>
                      )}

                      {m.builderHandoffUrl && (
                        <div className="pt-0.5">
                          <Button asChild size="sm" variant="outline" className="group bg-card">
                            <Link href={m.builderHandoffUrl}>
                              {t("Mở Routine builder kiểm tra sản phẩm", "Open Routine builder to check products")}
                              <ArrowRightIcon className="size-3.5 transition-transform group-hover:translate-x-0.5" />
                            </Link>
                          </Button>
                        </div>
                      )}

                      {m.citations && m.citations.length > 0 && (
                        <details className="w-full rounded-xl border bg-card/85 px-3.5 py-2 text-xs text-muted-foreground">
                          <summary className="flex cursor-pointer items-center gap-2 font-medium text-foreground select-none">
                            <BookOpenIcon className="size-3.5 text-primary" />
                            <span>{t("Nguồn tham khảo", "Sources")}</span>
                            <Badge variant="secondary" className="ml-auto font-mono text-[11px]">
                              {m.citations.length}
                            </Badge>
                          </summary>
                          <ul className="mt-2 grid gap-1.5 border-t pt-2">
                            {m.citations.map((c, idx) => (
                              <li key={idx} className="leading-snug">
                                <span className="mr-1.5 rounded bg-accent px-1.5 py-0.5 font-mono text-[11px] font-medium text-accent-foreground">
                                  {c.doc_id}
                                </span>
                                <span className="font-medium text-foreground">{c.title}</span>
                                {c.section && <span className="text-muted-foreground"> — {c.section}</span>}
                              </li>
                            ))}
                          </ul>
                        </details>
                      )}

                      {m.routineCard && (
                        <div className="w-full">
                          <AiRoutineCard card={m.routineCard} frame={m.frame ?? null} />
                        </div>
                      )}
                    </div>
                  </div>
                ))
            )}

            {thinking && (
              <div className="flex items-start gap-3" aria-label={t("Trợ lý đang trả lời", "The assistant is replying")}>
                <span className="grid size-8 shrink-0 place-items-center rounded-xl border bg-card text-primary shadow-2xs" aria-hidden="true">
                  <FlaskConicalIcon className="size-4 animate-pulse" />
                </span>
                <div className="flex items-center gap-2.5 rounded-2xl rounded-tl-md border bg-card px-4 py-3 text-xs text-muted-foreground shadow-2xs">
                  <span className="flex gap-1">
                    {[0, 1, 2].map((i) => (
                      <span
                        key={i}
                        className="size-1.5 animate-pulse rounded-full bg-primary"
                        style={{ animationDelay: `${i * 150}ms` }}
                      />
                    ))}
                  </span>
                  <span>{t("Đang phân tích hoạt chất & kiểm toán an toàn...", "Analyzing actives & running safety checks...")}</span>
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>
        </div>

        <div className="border-t bg-card px-4 pt-3 pb-3 sm:px-6">
          <form className="mx-auto max-w-3xl" onSubmit={submit}>
            <div className="flex items-end gap-2 rounded-2xl border bg-background p-1.5 pl-3 shadow-2xs transition-all focus-within:border-primary/60 focus-within:ring-3 focus-within:ring-ring/20">
              <Textarea
                rows={1}
                placeholder={t("Kể về làn da bạn hoặc hỏi 2 hoạt chất dùng chung được không...", "Describe your skin or ask if two actives can be combined...")}
                className="max-h-36 min-h-9 resize-none border-0 bg-transparent px-0 py-1.5 shadow-none focus-visible:ring-0"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void send(input);
                  }
                }}
                aria-label={t("Tin nhắn", "Message")}
              />
              <Button
                type="submit"
                size="icon"
                className="size-9 shrink-0 rounded-xl"
                disabled={!input.trim() || thinking}
                aria-label={t("Gửi", "Send")}
              >
                <SendHorizontalIcon className="size-4" />
              </Button>
            </div>
          </form>
          <div className="mx-auto mt-2 flex max-w-3xl flex-col gap-1.5">
            <Disclaimer className="py-1.5 text-xs [&_svg]:size-3.5" />
          </div>
        </div>
      </Card>

      <AiSkinQuizDialog
        open={quizOpen}
        onOpenChange={setQuizOpen}
        aiMeta={aiMeta}
        initialProfile={profile}
        initialWeather={weather}
        initialLevel={level}
        onComplete={(res, solve) => void handleQuizComplete(res, solve)}
      />
    </div>
  );
}

function FormattedText({ text }: { text: string }) {
  return (
    <>
      {parseInline(text).map((seg, i) =>
        seg.bold ? (
          <strong key={i} className="font-semibold">
            {seg.text}
          </strong>
        ) : seg.italic ? (
          <em key={i}>{seg.text}</em>
        ) : seg.code ? (
          <code key={i} className="rounded bg-accent/60 px-1.5 py-0.5 font-mono text-[0.85em] text-accent-foreground">
            {seg.text}
          </code>
        ) : (
          <span key={i}>{seg.text}</span>
        ),
      )}
    </>
  );
}
