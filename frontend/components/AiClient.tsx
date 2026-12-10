"use client";

import { AlertTriangleIcon, ArrowRightIcon, BookOpenIcon, ClipboardListIcon, PlusIcon, SendHorizontalIcon, SlidersHorizontalIcon, SparklesIcon } from "lucide-react";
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
  { vi: "Gợi ý sữa rửa mặt cho da dầu không hương liệu dưới 300k", en: "Recommend a fragrance-free cleanser for oily skin under 300k" },
  { vi: "So sánh kem chống nắng Anessa với La Roche-Posay", en: "Compare Anessa vs La Roche-Posay sunscreens" },
  { vi: "Dùng retinol chung với BHA được không?", en: "Can I use retinol together with BHA?" },
  { vi: "Phân biệt đẩy mụn Purging với kích ứng Breakout?", en: "How do I tell Purging apart from Irritation?" },
  { vi: "Review bảng thành phần Paula's Choice BHA 2%", en: "Audit the Full INCI of Paula's Choice BHA 2%" },
  { vi: "Da mình dầu, hay nổi mụn ở trán, nên bắt đầu từ đâu?", en: "My skin is oily with forehead breakouts. Where do I start?" },
];

const WELCOME: Message = { id: 0, role: "assistant", text: "" };
const WELCOME_TEXT = {
  vi: "Chào bạn! Mình là trợ lý skincare chạy bộ giải an toàn CP-SAT (55 hoạt chất • 22 luật kiểm toán). Hãy kể về làn da, vấn đề chính, hoặc hỏi tương khắc giữa 2 hoạt chất bất kỳ — mình sẽ lên lịch Sáng/Tối & mở thẳng trong Routine builder cho bạn!",
  en: "Hi! I am your CP-SAT skincare advisor (55 actives • 22 safety invariants). Tell me about your skin and concerns, or ask whether two actives conflict — I will build a verified routine frame you can open straight in the Routine builder!",
};

function relationStyle(rel: string): string {
  if (rel.startsWith("X")) return "border-destructive/40 bg-destructive/10 text-destructive";
  if (rel.startsWith("!")) return "border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300";
  if (rel.startsWith("++")) return "border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300";
  return "border-border bg-background text-foreground";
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

  const fresh = messages.length === 1;

  return (
    <div className="grid h-[calc(100dvh-9.5rem)] min-h-[34rem] gap-4 md:grid-cols-[17rem_1fr]">
      <aside className="hidden min-h-0 flex-col gap-3 overflow-y-auto md:flex" aria-label={t("Điều khiển trợ lý AI", "AI controls")}>
        <Button onClick={() => setMessages([WELCOME])}>
          <PlusIcon />
          {t("Cuộc trò chuyện mới", "New conversation")}
        </Button>

        <Card className="gap-3 p-3.5 text-xs">
          <div className="flex items-center gap-1.5 font-semibold">
            <SlidersHorizontalIcon className="size-3.5 text-primary" />
            <span>{t("Cấu hình nhanh CP-SAT", "CP-SAT Quick Settings")}</span>
          </div>

          <div className="grid gap-1">
            <Label htmlFor="ai-weather" className="text-xs text-muted-foreground">
              {t("Môi trường / Thời tiết VN", "Environment / Weather")}
            </Label>
            <NativeSelect id="ai-weather" className="h-8 w-full text-xs" value={weather} onChange={(e) => setWeather(e.target.value as AiWeather)}>
              <NativeSelectOption value="hot_humid">{t("Nóng ẩm / Ngoài trời", "Hot & humid")}</NativeSelectOption>
              <NativeSelectOption value="ac_office">{t("Điều hòa văn phòng", "AC office")}</NativeSelectOption>
              <NativeSelectOption value="cold_dry">{t("Lạnh / Hanh khô", "Cold & dry")}</NativeSelectOption>
            </NativeSelect>
          </div>

          <div className="grid gap-1">
            <Label htmlFor="ai-level" className="text-xs text-muted-foreground">
              {t("Độ dài chu trình", "Routine level")}
            </Label>
            <NativeSelect id="ai-level" className="h-8 w-full text-xs" value={String(level)} onChange={(e) => setLevel(Number(e.target.value))}>
              <NativeSelectOption value="1">{t("Level 1 — Cơ bản (3–4 bước)", "Level 1 — Minimal")}</NativeSelectOption>
              <NativeSelectOption value="2">{t("Level 2 — Tiêu chuẩn (5–6 bước)", "Level 2 — Balanced")}</NativeSelectOption>
              <NativeSelectOption value="3">{t("Level 3 — Chuyên sâu Cycling", "Level 3 — Advanced Cycling")}</NativeSelectOption>
            </NativeSelect>
          </div>

          {aiMeta && (
            <div className="grid gap-1.5 border-t pt-2.5">
              <Label htmlFor="ai-quick-goal" className="text-xs text-muted-foreground">
                {t("Hoặc chọn nhanh mục tiêu", "Or quick-pick a goal")}
              </Label>
              <NativeSelect
                id="ai-quick-goal"
                className="h-8 w-full text-xs"
                value={String(quickGoal)}
                onChange={(e) => setQuickGoal(Number(e.target.value))}
              >
                {aiMeta.goals.map((g) => (
                  <NativeSelectOption key={g.idx} value={String(g.idx)}>
                    {g.label}
                  </NativeSelectOption>
                ))}
              </NativeSelect>
              <Button type="button" size="sm" variant="secondary" disabled={thinking} onClick={() => void runQuickSolve()}>
                <SparklesIcon className="size-3.5" />
                {t("Lên Routine ngay", "Generate Routine")}
              </Button>
            </div>
          )}

          <div className="grid gap-2 border-t pt-2.5 text-xs text-muted-foreground">
            {quizSummary ? (
              <p className="leading-relaxed">
                {t("Hồ sơ AI Skin Quiz:", "AI Skin Quiz profile:")}{" "}
                <strong className="text-foreground">{quizSummary}</strong>
              </p>
            ) : profile ? (
              <p>
                {t("Đã đồng bộ hồ sơ Quiz:", "Synced Quiz profile:")}{" "}
                <strong className="text-foreground">
                  {profile.skin_type} • {profile.sensitivity}
                </strong>
              </p>
            ) : (
              <p>{t("Chưa có hồ sơ da — làm nhanh Skin Quiz 1 phút để AI tư vấn sát hơn.", "No skin profile yet — take the 1-min Skin Quiz for tailored advice.")}</p>
            )}
            <Button type="button" size="sm" variant="outline" className="w-full" onClick={() => setQuizOpen(true)}>
              <ClipboardListIcon className="size-3.5" />
              {quizSummary || profile ? t("Cập nhật Skin Quiz", "Update Skin Quiz") : t("Làm Skin Quiz (1 phút)", "Take 1-min Skin Quiz")}
            </Button>
          </div>
        </Card>

        <p className="mt-auto border-t px-1 pt-3 text-xs leading-relaxed text-muted-foreground">
          {t("Khung routine trợ lý tạo sẽ mở thẳng được trong", "Routine frames from the assistant open directly in the")}{" "}
          <Link href="/builder" className="text-primary underline-offset-4 hover:underline">
            Routine builder
          </Link>
          .
        </p>
      </aside>

      <Card className="min-h-0 gap-0 py-0" aria-label={t("Trợ lý AI", "AI assistant")}>
        <header className="flex items-center gap-3 border-b px-4 py-3">
          <span className="grid size-9 place-items-center rounded-full bg-primary text-primary-foreground" aria-hidden="true">
            <SparklesIcon className="size-4" />
          </span>
          <div className="min-w-0 flex-1">
            <p className="font-semibold">{t("Trợ lý chăm sóc da AI", "AI Skincare Advisor")}</p>
            <p className="text-xs text-muted-foreground">
              {t("CP-SAT 55 hoạt chất • Kiểm toán 22 luật an toàn • Tra cứu 407 cặp tương khắc", "CP-SAT 55 actives • 22 safety invariants • 407 interaction pairs")}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Button type="button" size="sm" variant="outline" onClick={() => setQuizOpen(true)}>
              <ClipboardListIcon className="size-3.5" />
              <span>{t("Skin Quiz", "Skin Quiz")}</span>
            </Button>
            <Badge variant="secondary" className="hidden sm:inline-flex">
              {aiMeta?.ai_llm_enabled ? "CP-SAT + LLM" : "CP-SAT + KB"}
            </Badge>
          </div>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto px-4 py-5" aria-live="polite">
          <div className="mx-auto grid max-w-3xl gap-3">
            {messages.map((m) => (
              <div
                key={m.id}
                data-role={m.role}
                className={cn(
                  "grid gap-1.5",
                  m.role === "user" ? "justify-items-end" : "justify-items-start",
                )}
              >
                <div
                  className={cn(
                    "max-w-[90%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed whitespace-pre-wrap",
                    m.role === "user"
                      ? "rounded-br-md bg-primary text-primary-foreground"
                      : m.hardStop
                        ? "rounded-bl-md border border-destructive/40 bg-destructive/10 text-foreground"
                        : "rounded-bl-md bg-muted",
                  )}
                >
                  {m.hardStop && (
                    <div className="mb-1 flex items-center gap-1.5 text-xs font-semibold text-destructive">
                      <AlertTriangleIcon className="size-4" />
                      <span>{t("Khuyến nghị thăm khám y khoa", "Medical referral")}</span>
                    </div>
                  )}
                  {m.id === 0 ? pick(WELCOME_TEXT) : m.role === "assistant" ? <FormattedText text={m.text} /> : m.text}
                </div>

                {m.interactions && m.interactions.length > 0 && (
                  <div className="grid w-full max-w-[92%] gap-2">
                    {m.interactions.map((item, idx) => (
                      <div key={idx} className={cn("rounded-xl border px-3 py-2 text-xs", relationStyle(item.relation))}>
                        <div className="flex flex-wrap items-center justify-between gap-2 font-semibold">
                          <span>
                            {item.active_a} + {item.active_b}
                          </span>
                          <Badge variant="outline" className="text-xs">
                            {item.level}
                          </Badge>
                        </div>
                        <p className="mt-1 opacity-90">{item.mechanism}</p>
                        <p className="mt-1 font-medium">➔ {item.guide}</p>
                      </div>
                    ))}
                  </div>
                )}

                {m.inlinePrompt && (
                  <div className="flex max-w-[92%] flex-wrap gap-1.5 pt-1">
                    {m.inlinePrompt.options.map((opt) => (
                      <Button
                        key={opt.label}
                        type="button"
                        size="sm"
                        variant="outline"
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

                {m.products && m.products.length > 0 && <AiProductCards products={m.products} />}

                {m.builderHandoffUrl && (
                  <div className="pt-1">
                    <Button asChild size="sm" variant="outline">
                      <Link href={m.builderHandoffUrl}>
                        {t("Mở Routine builder kiểm tra sản phẩm", "Open Routine builder to check products")}
                        <ArrowRightIcon className="size-3.5" />
                      </Link>
                    </Button>
                  </div>
                )}

                {m.citations && m.citations.length > 0 && (
                  <details className="max-w-[92%] rounded-xl border bg-background/80 px-3 py-1.5 text-xs text-muted-foreground">
                    <summary className="flex cursor-pointer items-center gap-1.5 font-medium text-foreground">
                      <BookOpenIcon className="size-3.5 text-primary" />
                      <span>{t(`Nguồn tham khảo (${m.citations.length} tài liệu)`, `Sources (${m.citations.length})`)}</span>
                    </summary>
                    <ul className="mt-1.5 grid gap-1 border-t pt-1.5">
                      {m.citations.map((c, idx) => (
                        <li key={idx}>
                          <span className="font-mono text-xs text-primary">[{c.doc_id}]</span>{" "}
                          <span className="font-medium text-foreground">{c.title}</span> — {c.section}
                        </li>
                      ))}
                    </ul>
                  </details>
                )}

                {m.routineCard && (
                  <div className="w-full max-w-[96%]">
                    <AiRoutineCard card={m.routineCard} frame={m.frame ?? null} />
                  </div>
                )}
              </div>
            ))}

            {thinking && (
              <div className="flex gap-1 justify-self-start rounded-2xl rounded-bl-md bg-muted px-4 py-3.5" aria-label={t("Trợ lý đang trả lời", "The assistant is replying")}>
                {[0, 1, 2].map((i) => (
                  <span key={i} className="size-1.5 animate-pulse rounded-full bg-muted-foreground" style={{ animationDelay: `${i * 150}ms` }} />
                ))}
              </div>
            )}

            {fresh && (
              <div className="mt-2 grid gap-3">
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-primary/30 bg-primary/5 px-4 py-3">
                  <div className="grid gap-0.5">
                    <p className="text-sm font-semibold">
                      {t("Chưa rõ nền da hoặc muốn AI cá nhân hóa chuẩn xác?", "Want personalized answers tailored to your skin?")}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {t("Trả lời 6 bước Skin Quiz nhanh (kiểm tra an toàn, loại da, thời tiết, mục tiêu & dị ứng) ngay tại đây.", "Complete the 6-step Skin Quiz (safety gate, skin type, climate, goals & allergies) right here.")}
                    </p>
                  </div>
                  <Button type="button" size="sm" onClick={() => setQuizOpen(true)}>
                    <ClipboardListIcon className="size-3.5" />
                    {t("Bắt đầu Skin Quiz", "Start Skin Quiz")}
                  </Button>
                </div>

                <div className="grid gap-2 sm:grid-cols-2" data-testid="ai-suggestions">
                  {SUGGESTIONS.map((s) => (
                    <button
                      key={s.vi}
                      type="button"
                      onClick={() => void send(pick(s))}
                      className="rounded-xl border bg-card px-3 py-2.5 text-left text-sm transition-colors hover:border-primary/50 hover:bg-accent/40 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
                    >
                      {pick(s)}
                    </button>
                  ))}
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>
        </div>

        <form className="border-t px-4 pt-3 pb-2" onSubmit={submit}>
          <div className="mx-auto flex max-w-3xl items-end gap-2">
            <Textarea
              rows={1}
              placeholder={t("Kể về làn da bạn hoặc hỏi 2 hoạt chất dùng chung được không...", "Describe your skin or ask if two actives can be combined...")}
              className="max-h-36 min-h-10 resize-none"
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
            <Button type="submit" size="icon-lg" className="size-10" disabled={!input.trim() || thinking} aria-label={t("Gửi", "Send")}>
              <SendHorizontalIcon />
            </Button>
          </div>
        </form>
        <div className="mx-auto w-full max-w-3xl px-4 pb-3">
          <Disclaimer className="py-2 text-xs [&_svg]:size-3.5" />
        </div>
      </Card>

      <AiSkinQuizDialog
        open={quizOpen}
        onOpenChange={setQuizOpen}
        initialProfile={profile}
        initialWeather={weather}
        initialLevel={level}
        aiMeta={aiMeta}
        onComplete={(res, solveNow) => void handleQuizComplete(res, solveNow)}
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
          <code key={i} className="rounded bg-background/70 px-1 font-mono text-[0.85em]">
            {seg.text}
          </code>
        ) : (
          <span key={i}>{seg.text}</span>
        ),
      )}
    </>
  );
}
