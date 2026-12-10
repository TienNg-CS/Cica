"use client";

import {
  AlertTriangleIcon,
  ArrowLeftIcon,
  ArrowRightIcon,
  CheckCircle2Icon,
  CheckIcon,
  ShieldAlertIcon,
  SparklesIcon,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Switch } from "@/components/ui/switch";
import { useI18n } from "@/lib/i18n";
import {
  DEFAULT_PROFILE,
  type AiMeta,
  type AiWeather,
  type Concern,
  type Profile,
} from "@/lib/types";
import { cn } from "@/lib/utils";

export type QuizSkinType = "oily" | "combo_oily" | "combo_dry" | "dry";
export type QuizSensitivity = "low" | "med" | "high";
export type QuizExperience = "new" | "mid" | "pro";

export interface AiQuizResult {
  profile: Profile;
  aiSkinType: QuizSkinType;
  weather: AiWeather;
  sensitivity: QuizSensitivity;
  experience: QuizExperience;
  activeGoal: number;
  selectedGoals: number[];
  level: number;
  existingActives: number[];
  hasBarrierDamage: boolean;
  hasFungalAcne: boolean;
  hasEyeConcern: boolean;
  summaryText: string;
}

interface GoalOption {
  idx: number;
  cluster: "A" | "B" | "C" | "D";
  vi: string;
  en: string;
  hintVi?: string;
  hintEn?: string;
}

const GOAL_OPTIONS: GoalOption[] = [
  // Cluster A — Barrier & Hydration
  { idx: 0, cluster: "A", vi: "Phục hồi hàng rào yếu / đỏ rát", en: "Barrier repair & redness", hintVi: "Ưu tiên số 1 trước mọi treatment", hintEn: "Top priority before any actives" },
  { idx: 1, cluster: "A", vi: "Da khô sần, bong vảy", en: "Dryness & flaking" },
  { idx: 2, cluster: "A", vi: "Da thiếu nước (dầu ngoài, căng trong)", en: "Dehydrated skin" },
  // Cluster B — Acne & Oil
  { idx: 3, cluster: "B", vi: "Mụn ẩn, đầu đen, sợi bã nhờn", en: "Comedones & blackheads" },
  { idx: 4, cluster: "B", vi: "Mụn viêm đỏ / mụn mủ nhẹ–vừa", en: "Mild–moderate inflammatory acne" },
  { idx: 5, cluster: "B", vi: "Mụn li ti ngứa (nghi mụn nấm Malassezia)", en: "Itchy uniform bumps (fungal-prone)", hintVi: "Tự bật lọc an toàn FA-Safe", hintEn: "Enables FA-Safe lock" },
  { idx: 6, cluster: "B", vi: "Kiềm dầu thừa, bóng nhờn", en: "Excess oiliness" },
  // Cluster C — Pigment
  { idx: 7, cluster: "C", vi: "Thâm đỏ sau mụn (PIE)", en: "Post-acne redness (PIE)", hintVi: "Ấn tay vào thấy nhạt màu đi", hintEn: "Fades slightly when pressed" },
  { idx: 8, cluster: "C", vi: "Thâm đen / nâu sau mụn (PIH)", en: "Dark spots / PIH", hintVi: "Vết thâm sậm, ấn không đổi màu", hintEn: "Brown/dark marks, unchanged when pressed" },
  { idx: 9, cluster: "C", vi: "Da xỉn màu, sạm mỏi", en: "Dull & uneven tone" },
  { idx: 10, cluster: "C", vi: "Nám mảng mờ / tàn nhang nông", en: "Mild melasma / freckles" },
  // Cluster D — Aesthetic & Anti-aging
  { idx: 11, cluster: "D", vi: "Dưỡng sáng bật tone khỏe", en: "Brightening & radiance" },
  { idx: 12, cluster: "D", vi: "Thu gọn lỗ chân lông & mịn da", en: "Pores & texture refinement" },
  { idx: 13, cluster: "D", vi: "Căng bóng ngậm nước (Glass Skin)", en: "Plump glow (Glass Skin)" },
  { idx: 14, cluster: "D", vi: "Chống lão hóa sớm, săn chắc", en: "Early anti-aging & firmness" },
];

const FALLBACK_ACTIVES: { id: number; label: string }[] = [
  { id: 1, label: "Retinol" },
  { id: 2, label: "Retinal" },
  { id: 7, label: "BHA (Salicylic)" },
  { id: 8, label: "AHA (Glycolic)" },
  { id: 9, label: "PHA" },
  { id: 10, label: "Azelaic Acid" },
  { id: 14, label: "Niacinamide (B3)" },
  { id: 15, label: "Vitamin C" },
  { id: 16, label: "Tranexamic (TXA)" },
  { id: 25, label: "Hyaluronic Acid (HA)" },
  { id: 27, label: "Vitamin B5" },
  { id: 28, label: "Ceramides" },
  { id: 34, label: "Rau má (Cica)" },
  { id: 40, label: "Chấm mụn BPO" },
];

/** Clinical priority order: Barrier (#0) > Fungal (#5) > Inflam acne (#4) > Comedonal (#3) > Oil (#6) > Dry/Dehyd (#1,#2) > Pigment (#7..#10) > Beauty (#11..#14). */
const PRIORITY_ORDER = [0, 5, 4, 3, 6, 1, 2, 10, 8, 7, 9, 14, 11, 12, 13];

function pickPrimaryGoal(goals: number[], hasBarrierDamage: boolean, hasFungalAcne: boolean): number {
  if (hasBarrierDamage) return 0;
  if (hasFungalAcne && goals.includes(5)) return 5;
  for (const idx of PRIORITY_ORDER) {
    if (goals.includes(idx)) return idx;
  }
  return 3;
}

function goalsToProfileConcerns(goals: number[]): Concern[] {
  const set = new Set<Concern>();
  for (const g of goals) {
    if (g === 0 || g === 7) set.add("redness");
    if (g === 1 || g === 2) set.add("dehydration");
    if (g === 3 || g === 4 || g === 5) set.add("acne");
    if (g === 6) set.add("oiliness");
    if (g === 8 || g === 10) set.add("dark_spots");
    if (g === 9 || g === 11) set.add("dullness");
    if (g === 12) set.add("pores");
    if (g === 14) set.add("aging");
  }
  return Array.from(set);
}

function mapQuizSkinToProfileSkin(s: QuizSkinType): Profile["skin_type"] {
  if (s === "oily") return "oily";
  if (s === "dry") return "dry";
  return "combination";
}

function mapProfileSkinToQuizSkin(s?: Profile["skin_type"]): QuizSkinType {
  if (s === "oily") return "oily";
  if (s === "dry") return "dry";
  return "combo_oily";
}

function mapQuizSensToProfile(s: QuizSensitivity): Profile["sensitivity"] {
  return s === "med" ? "medium" : s;
}

function mapProfileSensToQuiz(s?: Profile["sensitivity"]): QuizSensitivity {
  if (s === "high") return "high";
  if (s === "medium") return "med";
  return "low";
}

function mapQuizExpToProfile(e: QuizExperience): Profile["experience"] {
  if (e === "new") return "beginner";
  if (e === "mid") return "intermediate";
  return "advanced";
}

function mapProfileExpToQuiz(e?: Profile["experience"]): QuizExperience {
  if (e === "advanced") return "pro";
  if (e === "intermediate") return "mid";
  return "new";
}

const TOTAL_STEPS = 6;

export function AiSkinQuizDialog({
  open,
  onOpenChange,
  initialProfile,
  initialWeather,
  initialLevel,
  aiMeta,
  onComplete,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  initialProfile: Profile | null;
  initialWeather: AiWeather;
  initialLevel: number;
  aiMeta: AiMeta | null;
  onComplete: (result: AiQuizResult, solveImmediately: boolean) => void;
}) {
  const { t, lang } = useI18n();

  const [step, setStep] = useState(1);
  // Step 1 — Medical safety gate
  const [pregnantOrNursing, setPregnantOrNursing] = useState(false);
  const [severeAcne, setSevereAcne] = useState(false);
  const [skinDisease, setSkinDisease] = useState(false);

  // Step 2 — Skin type & Weather
  const [aiSkinType, setAiSkinType] = useState<QuizSkinType>(() => mapProfileSkinToQuizSkin(initialProfile?.skin_type));
  const [weather, setWeather] = useState<AiWeather>(initialWeather);

  // Step 3 — Sensitivity, Barrier & Experience
  const [sensitivity, setSensitivity] = useState<QuizSensitivity>(() => mapProfileSensToQuiz(initialProfile?.sensitivity));
  const [hasBarrierDamage, setHasBarrierDamage] = useState(false);
  const [experience, setExperience] = useState<QuizExperience>(() => mapProfileExpToQuiz(initialProfile?.experience));

  // Step 4 — Goals (1..3)
  const [selectedGoals, setSelectedGoals] = useState<number[]>([3]);
  const [preferredBeautyGoal, setPreferredBeautyGoal] = useState<number | null>(null);

  // Step 5 — Allergies, Existing actives, Level, Eye, Budget
  const [avoidFragrance, setAvoidFragrance] = useState<boolean>(initialProfile?.avoid_fragrance ?? false);
  const [allergens, setAllergens] = useState<string[]>(initialProfile?.allergens ?? []);
  const [avoidSalicylate, setAvoidSalicylate] = useState<boolean>(() =>
    Boolean(initialProfile?.avoid_actives?.includes("bha")),
  );
  const [existingActives, setExistingActives] = useState<number[]>([]);
  const [level, setLevel] = useState<number>(initialLevel);
  const [hasEyeConcern, setHasEyeConcern] = useState(false);
  const [budgetVnd, setBudgetVnd] = useState<number | null>(initialProfile?.budget_vnd ?? null);

  // Sync defaults when reopening
  useEffect(() => {
    if (!open) return;
    setStep(1);
    setPregnantOrNursing(false);
    setSevereAcne(false);
    setSkinDisease(false);
    if (initialProfile) {
      setAiSkinType(mapProfileSkinToQuizSkin(initialProfile.skin_type));
      setSensitivity(mapProfileSensToQuiz(initialProfile.sensitivity));
      setExperience(mapProfileExpToQuiz(initialProfile.experience));
      setAvoidFragrance(initialProfile.avoid_fragrance);
      setAllergens(initialProfile.allergens ?? []);
      setAvoidSalicylate(Boolean(initialProfile.avoid_actives?.includes("bha")));
      setBudgetVnd(initialProfile.budget_vnd ?? null);
    }
    setWeather(initialWeather);
    setLevel(initialLevel);
  }, [open, initialProfile, initialWeather, initialLevel]);

  const hasMedicalStop = pregnantOrNursing || severeAcne || skinDisease;
  const hasFungalAcne = selectedGoals.includes(5);
  const effectiveBarrier = hasBarrierDamage || selectedGoals.includes(0);

  const onlyBeautyGoals =
    !effectiveBarrier &&
    selectedGoals.length >= 2 &&
    selectedGoals.every((g) => g >= 11 && g <= 14);

  const activeGoal = useMemo(() => {
    if (onlyBeautyGoals && preferredBeautyGoal !== null && selectedGoals.includes(preferredBeautyGoal)) {
      return preferredBeautyGoal;
    }
    return pickPrimaryGoal(selectedGoals, effectiveBarrier, hasFungalAcne);
  }, [onlyBeautyGoals, preferredBeautyGoal, selectedGoals, effectiveBarrier, hasFungalAcne]);

  const activeGoalObj = GOAL_OPTIONS.find((g) => g.idx === activeGoal) ?? GOAL_OPTIONS[3];
  const activeChoices = aiMeta?.popular_existing_actives?.length ? aiMeta.popular_existing_actives : FALLBACK_ACTIVES;

  const toggleGoal = (idx: number) => {
    setSelectedGoals((prev) => {
      if (prev.includes(idx)) {
        return prev.length > 1 ? prev.filter((x) => x !== idx) : prev;
      }
      if (prev.length >= 3) return [...prev.slice(1), idx];
      return [...prev, idx];
    });
  };

  const toggleAllergen = (key: string) => {
    setAllergens((prev) => (prev.includes(key) ? prev.filter((x) => x !== key) : [...prev, key]));
  };

  const toggleActive = (id: number) => {
    setExistingActives((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const skinLabel = (s: QuizSkinType) => {
    const map: Record<QuizSkinType, { vi: string; en: string }> = {
      oily: { vi: "Da dầu", en: "Oily" },
      combo_oily: { vi: "Hỗn hợp thiên dầu", en: "Combo-oily" },
      combo_dry: { vi: "Hỗn hợp thiên khô", en: "Combo-dry" },
      dry: { vi: "Da khô", en: "Dry" },
    };
    return lang === "en" ? map[s].en : map[s].vi;
  };

  const weatherLabel = (w: AiWeather) => {
    const map: Record<AiWeather, { vi: string; en: string }> = {
      hot_humid: { vi: "Nóng ẩm / Ngoài trời", en: "Hot & humid" },
      ac_office: { vi: "Điều hòa văn phòng", en: "AC office" },
      cold_dry: { vi: "Lạnh / Hanh khô", en: "Cold & dry" },
    };
    return lang === "en" ? map[w].en : map[w].vi;
  };

  const sensLabel = (s: QuizSensitivity) => {
    const map: Record<QuizSensitivity, { vi: string; en: string }> = {
      low: { vi: "Da khỏe", en: "Low sensitivity" },
      med: { vi: "Nhạy cảm vừa", en: "Medium sensitivity" },
      high: { vi: "Nhạy cảm cao", en: "High sensitivity" },
    };
    return lang === "en" ? map[s].en : map[s].vi;
  };

  const expLabel = (e: QuizExperience) => {
    const map: Record<QuizExperience, { vi: string; en: string }> = {
      new: { vi: "Mới bắt đầu", en: "Beginner" },
      mid: { vi: "Đã có nền", en: "Intermediate" },
      pro: { vi: "Dùng lâu năm", en: "Advanced" },
    };
    return lang === "en" ? map[e].en : map[e].vi;
  };

  const buildResult = (): AiQuizResult => {
    const baseProfile: Profile = {
      ...DEFAULT_PROFILE,
      ...(initialProfile ?? {}),
      skin_type: mapQuizSkinToProfileSkin(aiSkinType),
      sensitivity: mapQuizSensToProfile(sensitivity),
      experience: mapQuizExpToProfile(experience),
      concerns: goalsToProfileConcerns(selectedGoals),
      budget_vnd: budgetVnd,
      avoid_fragrance: avoidFragrance,
      allergens,
      avoid_actives: avoidSalicylate
        ? Array.from(new Set([...(initialProfile?.avoid_actives ?? []), "bha"]))
        : (initialProfile?.avoid_actives ?? []).filter((a) => a !== "bha"),
    };

    const goalName = lang === "en" ? activeGoalObj.en : activeGoalObj.vi;
    const flags: string[] = [];
    if (effectiveBarrier) flags.push(t("Ưu tiên phục hồi hàng rào", "Barrier-first"));
    if (hasFungalAcne) flags.push("FA-Safe");
    if (avoidFragrance) flags.push(t("Tránh hương liệu", "Fragrance-free"));

    const summaryText = `${skinLabel(aiSkinType)} • ${weatherLabel(weather)} • ${sensLabel(sensitivity)} • ${expLabel(experience)} • ${t("Mục tiêu #1", "Goal #1")}: ${goalName}${flags.length ? ` • ${flags.join(", ")}` : ""}`;

    return {
      profile: baseProfile,
      aiSkinType,
      weather,
      sensitivity,
      experience,
      activeGoal,
      selectedGoals,
      level,
      existingActives,
      hasBarrierDamage: effectiveBarrier,
      hasFungalAcne,
      hasEyeConcern,
      summaryText,
    };
  };

  const finish = (solveImmediately: boolean) => {
    const res = buildResult();
    onComplete(res, solveImmediately);
    onOpenChange(false);
  };

  const progressValue = Math.round((step / TOTAL_STEPS) * 100);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="flex max-h-[90dvh] flex-col gap-0 overflow-hidden p-0 sm:max-w-2xl">
        <DialogHeader className="border-b px-5 pt-5 pb-3.5">
          <div className="flex items-center justify-between gap-3 pr-7">
            <div className="flex items-center gap-2">
              <span className="grid size-7 place-items-center rounded-full bg-primary/15 text-primary">
                <SparklesIcon className="size-4" />
              </span>
              <DialogTitle className="text-base">
                {t("Skin Quiz nhanh cho Trợ lý AI", "Quick Skin Quiz for AI Advisor")}
              </DialogTitle>
            </div>
            <Badge variant="secondary" className="num text-xs">
              {t(`Bước ${step}/${TOTAL_STEPS}`, `Step ${step}/${TOTAL_STEPS}`)}
            </Badge>
          </div>
          <DialogDescription className="text-xs">
            {t(
              "6 bước chọn chạm (~1 phút) để đồng bộ hồ sơ làn da vào AI & tự động kiểm tra an toàn.",
              "6 quick tap steps (~1 min) to sync your skin profile with the AI & safety checks.",
            )}
          </DialogDescription>
          <Progress value={progressValue} className="mt-1 h-1.5" />
        </DialogHeader>

        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">
          {/* STEP 1 — Medical Safety Gate */}
          {step === 1 && (
            <div className="grid gap-3.5">
              <div>
                <h3 className="font-semibold">
                  {t(
                    "Kiểm tra an toàn trước khi bắt đầu",
                    "Quick medical safety check first",
                  )}
                </h3>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  {t(
                    "Hệ thống chỉ tư vấn mỹ phẩm skincare hằng ngày, không thay thế phác đồ điều trị của bác sĩ. Bạn có đang thuộc trường hợp nào dưới đây không?",
                    "This advisor only covers daily cosmetic skincare and does not replace medical care. Do any of these apply to you?",
                  )}
                </p>
              </div>

              <div className="grid gap-2">
                {[
                  {
                    checked: pregnantOrNursing,
                    toggle: () => setPregnantOrNursing((v) => !v),
                    title: t("Đang mang thai hoặc cho con bú", "Pregnant or breastfeeding"),
                    desc: t("Cần bác sĩ sản/da liễu duyệt riêng nhóm Retinoids & Acid.", "Retinoids and strong acids require medical clearance."),
                  },
                  {
                    checked: severeAcne,
                    toggle: () => setSevereAcne((v) => !v),
                    title: t("Mụn nang / mụn bọc sưng to đau nhức lan rộng", "Severe cystic / nodular painful acne"),
                    desc: t("Nguy cơ để lại sẹo lõm cao, nên khám da liễu để có phác đồ chuẩn.", "High scarring risk — dermatologist care is strongly advised."),
                  },
                  {
                    checked: skinDisease,
                    toggle: () => setSkinDisease((v) => !v),
                    title: t("Bệnh lý da liễu cấp (viêm da cơ địa, vảy nến, Rosacea bùng phát, dị ứng sưng đỏ cấp)", "Active skin disease (eczema, psoriasis, Rosacea flare, acute swelling allergy)"),
                    desc: t("Cần điều trị ổn định bệnh lý nền trước khi tự xây routine mỹ phẩm.", "Underlying medical flares should be stabilized by a doctor first."),
                  },
                ].map((item) => (
                  <button
                    key={item.title}
                    type="button"
                    onClick={item.toggle}
                    className={cn(
                      "flex items-start gap-3 rounded-xl border p-3 text-left transition-colors",
                      item.checked
                        ? "border-destructive/60 bg-destructive/10"
                        : "hover:border-primary/40 hover:bg-accent/30",
                    )}
                  >
                    <span
                      className={cn(
                        "mt-0.5 grid size-5 shrink-0 place-items-center rounded-md border",
                        item.checked
                          ? "border-destructive bg-destructive text-destructive-foreground"
                          : "border-muted-foreground/40",
                      )}
                    >
                      {item.checked && <CheckIcon className="size-3.5" />}
                    </span>
                    <span className="grid gap-0.5">
                      <span className="text-sm font-medium">{item.title}</span>
                      <span className="text-xs text-muted-foreground">{item.desc}</span>
                    </span>
                  </button>
                ))}
              </div>

              {hasMedicalStop ? (
                <div className="rounded-xl border border-destructive/40 bg-destructive/10 p-3.5 text-xs leading-relaxed">
                  <div className="mb-1 flex items-center gap-1.5 font-semibold text-destructive">
                    <ShieldAlertIcon className="size-4" />
                    <span>{t("Khuyến nghị thăm khám bác sĩ da liễu", "Dermatologist consultation recommended")}</span>
                  </div>
                  <p>
                    {t(
                      "Vì bạn đang thuộc nhóm cần theo dõi y khoa, hệ thống sẽ không tự tạo phác đồ đặc trị để đảm bảo an toàn tối đa. Bạn vẫn có thể đóng bảng này để hỏi AI các kiến thức skincare cơ bản hoặc đọc tài liệu tham khảo.",
                      "Because medical supervision is recommended for your selection, the solver will not auto-prescribe strong actives. You can still close this quiz to ask the AI general educational questions.",
                    )}
                  </p>
                </div>
              ) : (
                <div className="flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-2.5 text-xs text-emerald-700 dark:text-emerald-300">
                  <CheckCircle2Icon className="size-4 shrink-0" />
                  <span>
                    {t(
                      "Không có tình trạng y khoa cần chặn — bấm Tiếp tục để xác định loại da!",
                      "No medical hard-stop selected — click Next to identify your skin type!",
                    )}
                  </span>
                </div>
              )}
            </div>
          )}

          {/* STEP 2 — Skin Type & Environment */}
          {step === 2 && (
            <div className="grid gap-5">
              <div className="grid gap-2.5">
                <div>
                  <h3 className="font-semibold">
                    {t(
                      "Sau khi rửa mặt 2 tiếng không bôi gì, da bạn cảm thấy thế nào?",
                      "2 hours after cleansing bare skin, how does it feel?",
                    )}
                  </h3>
                </div>
                <div className="grid gap-2 sm:grid-cols-2">
                  {[
                    {
                      value: "oily" as const,
                      title: t("Da dầu", "Oily"),
                      desc: t("Bóng dầu toàn mặt (trán, mũi, cả 2 má), lỗ chân lông dễ thấy rõ.", "Shiny all over including both cheeks; visible pores."),
                    },
                    {
                      value: "combo_oily" as const,
                      title: t("Hỗn hợp thiên dầu", "Combination — Oily"),
                      desc: t("Đổ dầu rõ vùng chữ T (trán–mũi–cằm), 2 bên má bình thường.", "Oily T-zone, normal or comfortable cheeks."),
                    },
                    {
                      value: "combo_dry" as const,
                      title: t("Hỗn hợp thiên khô", "Combination — Dry"),
                      desc: t("Chữ T hơi dầu nhẹ nhưng 2 bên má dễ khô căng, mốc nền.", "Slightly oily T-zone, dry or tight cheeks."),
                    },
                    {
                      value: "dry" as const,
                      title: t("Da khô", "Dry"),
                      desc: t("Khô căng toàn mặt, ít đổ dầu, dễ sần hoặc bong vảy nhẹ.", "Tight all over, minimal oil, prone to flaking."),
                    },
                  ].map((opt) => (
                    <button
                      key={opt.value}
                      type="button"
                      onClick={() => setAiSkinType(opt.value)}
                      className={cn(
                        "rounded-xl border p-3 text-left transition-colors",
                        aiSkinType === opt.value
                          ? "border-primary bg-primary/10 ring-1 ring-primary"
                          : "hover:border-primary/40 hover:bg-accent/30",
                      )}
                    >
                      <p className="text-sm font-semibold">{opt.title}</p>
                      <p className="mt-0.5 text-xs text-muted-foreground">{opt.desc}</p>
                    </button>
                  ))}
                </div>
              </div>

              <div className="grid gap-2.5 border-t pt-4">
                <div>
                  <h3 className="font-semibold">
                    {t("Môi trường sống & làm việc chính hằng ngày?", "Your main daily environment?")}
                  </h3>
                  <p className="text-xs text-muted-foreground">
                    {t("Giúp AI cân chỉnh kết cấu gel/lotion/cream phù hợp khí hậu.", "Helps the AI tune gel vs cream textures for your climate.")}
                  </p>
                </div>
                <div className="grid gap-2 sm:grid-cols-3">
                  {[
                    { value: "hot_humid" as const, title: t("Nóng ẩm / Ngoài trời", "Hot & humid"), desc: t("Hay đổ mồ hôi & dầu", "Prone to sweat & oil") },
                    { value: "ac_office" as const, title: t("Điều hòa văn phòng", "AC office"), desc: t("Ngồi máy lạnh ≥6h/ngày", "Indoor AC ≥6h/day") },
                    { value: "cold_dry" as const, title: t("Lạnh / Hanh khô", "Cold & dry"), desc: t("Độ ẩm thấp, dễ nẻ", "Low humidity, dry air") },
                  ].map((opt) => (
                    <button
                      key={opt.value}
                      type="button"
                      onClick={() => setWeather(opt.value)}
                      className={cn(
                        "rounded-xl border p-2.5 text-left transition-colors",
                        weather === opt.value
                          ? "border-primary bg-primary/10 ring-1 ring-primary"
                          : "hover:border-primary/40 hover:bg-accent/30",
                      )}
                    >
                      <p className="text-sm font-medium">{opt.title}</p>
                      <p className="mt-0.5 text-xs text-muted-foreground">{opt.desc}</p>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* STEP 3 — Sensitivity, Barrier Damage & Experience */}
          {step === 3 && (
            <div className="grid gap-5">
              <div className="grid gap-2.5">
                <h3 className="font-semibold">{t("Độ nhạy cảm của da bạn?", "How sensitive is your skin?")}</h3>
                <div className="grid gap-2 sm:grid-cols-3">
                  {[
                    { value: "low" as const, title: t("Da khỏe", "Low"), desc: t("Hiếm khi đỏ rát khi đổi mỹ phẩm.", "Rarely stings or flushes.") },
                    { value: "med" as const, title: t("Nhạy cảm vừa", "Medium"), desc: t("Hơi châm chích khi gặp acid/nắng gắt.", "Occasional stinging with strong actives.") },
                    { value: "high" as const, title: t("Nhạy cảm cao", "High"), desc: t("Rất dễ đỏ ửng, ngứa rát khi đổi món mới.", "Easily flushed, itchy, or reactive.") },
                  ].map((opt) => (
                    <button
                      key={opt.value}
                      type="button"
                      onClick={() => setSensitivity(opt.value)}
                      className={cn(
                        "rounded-xl border p-3 text-left transition-colors",
                        sensitivity === opt.value
                          ? "border-primary bg-primary/10 ring-1 ring-primary"
                          : "hover:border-primary/40 hover:bg-accent/30",
                      )}
                    >
                      <p className="text-sm font-semibold">{opt.title}</p>
                      <p className="mt-0.5 text-xs text-muted-foreground">{opt.desc}</p>
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex items-start justify-between gap-4 rounded-xl border border-amber-500/40 bg-amber-500/10 p-3.5">
                <div className="grid gap-1">
                  <Label htmlFor="quiz-barrier-switch" className="text-sm font-semibold">
                    {t("Da đang có dấu hiệu vỡ hàng rào / quá tải?", "Signs of a damaged skin barrier right now?")}
                  </Label>
                  <p className="text-xs text-muted-foreground">
                    {t(
                      "Rửa nước mát hoặc bôi kem dưỡng dịu cũng thấy châm chích, nóng rát, đỏ căng hoặc bong tróc đau (sau peel, quá liều Retinol/Acid...).",
                      "Stinging/burning even with plain water or gentle moisturizer, tight shiny redness, or painful peeling.",
                    )}
                  </p>
                </div>
                <Switch
                  id="quiz-barrier-switch"
                  checked={hasBarrierDamage}
                  onCheckedChange={setHasBarrierDamage}
                />
              </div>

              <div className="grid gap-2.5 border-t pt-4">
                <h3 className="font-semibold">
                  {t("Kinh nghiệm dùng hoạt chất đặc trị (BHA, AHA, Retinol, Vit C)?", "Experience with active treatments?")}
                </h3>
                <div className="grid gap-2 sm:grid-cols-3">
                  {[
                    { value: "new" as const, title: t("Mới bắt đầu", "Beginner"), desc: t("Chưa dùng hoặc mới dùng SRM – dưỡng – KCN.", "New to actives or basic routine only.") },
                    { value: "mid" as const, title: t("Đã có nền", "Intermediate"), desc: t("Đã quen Niacinamide, BHA/AHA nhẹ hoặc Retinol thấp.", "Used mild acids, Vit C, or low Retinol.") },
                    { value: "pro" as const, title: t("Dùng lâu năm", "Advanced"), desc: t("Quen Skin Cycling, Retinal/Acid mạnh êm da.", "Comfortable with Skin Cycling & strong actives.") },
                  ].map((opt) => (
                    <button
                      key={opt.value}
                      type="button"
                      onClick={() => setExperience(opt.value)}
                      className={cn(
                        "rounded-xl border p-3 text-left transition-colors",
                        experience === opt.value
                          ? "border-primary bg-primary/10 ring-1 ring-primary"
                          : "hover:border-primary/40 hover:bg-accent/30",
                      )}
                    >
                      <p className="text-sm font-semibold">{opt.title}</p>
                      <p className="mt-0.5 text-xs text-muted-foreground">{opt.desc}</p>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* STEP 4 — Skin Concerns & Smart Priority */}
          {step === 4 && (
            <div className="grid gap-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="font-semibold">
                    {t("Chọn 1–3 vấn đề da bạn muốn ưu tiên cải thiện", "Pick 1–3 skin concerns to prioritize")}
                  </h3>
                  <p className="text-xs text-muted-foreground">
                    {t("Máy tự xếp thứ tự ưu tiên khoa học (Phục hồi → Mụn → Thâm/Nám → Làm đẹp).", "Automatically prioritized (Barrier → Acne → Pigment → Glow/Aging).")}
                  </p>
                </div>
                <Badge variant="outline" className="num text-xs">
                  {selectedGoals.length}/3
                </Badge>
              </div>

              {(
                [
                  { id: "A", title: t("Phục hồi & Cấp ẩm", "Barrier & Hydration") },
                  { id: "B", title: t("Mụn & Dầu thừa", "Acne & Oil Control") },
                  { id: "C", title: t("Thâm, Nám & Xỉn màu", "Marks, Melasma & Dullness") },
                  { id: "D", title: t("Làm đẹp & Nâng cấp", "Glow, Pores & Anti-aging") },
                ] as const
              ).map((group) => (
                <div key={group.id} className="grid gap-1.5">
                  <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">{group.title}</p>
                  <div className="grid gap-1.5 sm:grid-cols-2">
                    {GOAL_OPTIONS.filter((g) => g.cluster === group.id).map((g) => {
                      const picked = selectedGoals.includes(g.idx);
                      return (
                        <button
                          key={g.idx}
                          type="button"
                          onClick={() => toggleGoal(g.idx)}
                          className={cn(
                            "flex items-start gap-2 rounded-xl border px-3 py-2 text-left text-xs transition-colors",
                            picked
                              ? "border-primary bg-primary/10 ring-1 ring-primary"
                              : "hover:border-primary/40 hover:bg-accent/30",
                          )}
                        >
                          <span
                            className={cn(
                              "mt-0.5 grid size-4 shrink-0 place-items-center rounded border",
                              picked ? "border-primary bg-primary text-primary-foreground" : "border-muted-foreground/40",
                            )}
                          >
                            {picked && <CheckIcon className="size-3" />}
                          </span>
                          <span>
                            <span className="block font-medium text-foreground">{lang === "en" ? g.en : g.vi}</span>
                            {(g.hintVi || g.hintEn) && (
                              <span className="block text-[11px] text-muted-foreground">
                                {lang === "en" ? g.hintEn : g.hintVi}
                              </span>
                            )}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}

              {onlyBeautyGoals && (
                <div className="rounded-xl border bg-muted/40 p-3">
                  <p className="mb-2 text-xs font-semibold">
                    {t(
                      "Bạn chọn nhiều mục tiêu làm đẹp ngang nhau — muốn AI đánh mạnh mục nào trước?",
                      "You picked multiple equal-priority goals — which one should come first?",
                    )}
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {selectedGoals.map((idx) => {
                      const opt = GOAL_OPTIONS.find((g) => g.idx === idx);
                      if (!opt) return null;
                      return (
                        <Button
                          key={idx}
                          type="button"
                          size="sm"
                          variant={activeGoal === idx ? "default" : "outline"}
                          onClick={() => setPreferredBeautyGoal(idx)}
                        >
                          {lang === "en" ? opt.en : opt.vi}
                        </Button>
                      );
                    })}
                  </div>
                </div>
              )}

              <div className="rounded-xl border bg-primary/5 px-3 py-2 text-xs">
                <span className="text-muted-foreground">{t("Mục tiêu ưu tiên #1 hiện tại:", "Current #1 priority goal:")} </span>
                <strong className="text-foreground">{lang === "en" ? activeGoalObj.en : activeGoalObj.vi}</strong>
              </div>
            </div>
          )}

          {/* STEP 5 — Allergies, Existing Actives & Preferences */}
          {step === 5 && (
            <div className="grid gap-5">
              <div className="grid gap-2">
                <h3 className="font-semibold">
                  {t("Dị ứng hoặc thành phần bạn muốn tránh (tùy chọn)", "Allergies or ingredients to avoid (optional)")}
                </h3>
                <div className="flex flex-wrap gap-1.5">
                  <Button
                    type="button"
                    size="sm"
                    variant={avoidFragrance ? "default" : "outline"}
                    onClick={() => setAvoidFragrance((v) => !v)}
                  >
                    {t("Tránh hương liệu (Fragrance-free)", "Fragrance-free")}
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant={avoidSalicylate ? "default" : "outline"}
                    onClick={() => setAvoidSalicylate((v) => !v)}
                  >
                    {t("Dị ứng Aspirin / Salicylate (BHA)", "Salicylate / BHA allergy")}
                  </Button>
                  {[
                    { key: "essential_oil", vi: "Tinh dầu bay hơi", en: "Essential oils" },
                    { key: "drying_alcohol", vi: "Cồn khô bay hơi", en: "Drying alcohol" },
                    { key: "isothiazolinone", vi: "Chất bảo quản MI/MCI", en: "MI/MCI preservatives" },
                    { key: "sulfate", vi: "Sulfate mạnh (SLS)", en: "Harsh sulfates (SLS)" },
                  ].map((item) => {
                    const active = allergens.includes(item.key);
                    return (
                      <Button
                        key={item.key}
                        type="button"
                        size="sm"
                        variant={active ? "default" : "outline"}
                        onClick={() => toggleAllergen(item.key)}
                      >
                        {lang === "en" ? item.en : item.vi}
                      </Button>
                    );
                  })}
                </div>
              </div>

              <div className="grid gap-2 border-t pt-4">
                <h3 className="font-semibold">
                  {t("Hoạt chất bạn đang có sẵn ở nhà (tùy chọn)", "Actives you already own (optional)")}
                </h3>
                <p className="text-xs text-muted-foreground">
                  {t("AI sẽ kiểm tra xem món sẵn có có hợp không hoặc có bị xung đột với mục tiêu mới không.", "The AI will check whether your existing actives fit or conflict.")}
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {activeChoices.map((a) => {
                    const picked = existingActives.includes(a.id);
                    return (
                      <Button
                        key={a.id}
                        type="button"
                        size="sm"
                        variant={picked ? "default" : "outline"}
                        onClick={() => toggleActive(a.id)}
                      >
                        {a.label}
                      </Button>
                    );
                  })}
                </div>
              </div>

              <div className="grid gap-3 border-t pt-4 sm:grid-cols-2">
                <div className="grid gap-1.5">
                  <Label className="text-xs font-semibold">{t("Độ dài chu trình mong muốn", "Preferred routine length")}</Label>
                  <div className="grid grid-cols-3 gap-1.5">
                    {[
                      { val: 1, label: t("Cơ bản", "Minimal") },
                      { val: 2, label: t("Tiêu chuẩn", "Balanced") },
                      { val: 3, label: t("Chuyên sâu", "Cycling") },
                    ].map((opt) => (
                      <Button
                        key={opt.val}
                        type="button"
                        size="sm"
                        variant={level === opt.val ? "default" : "outline"}
                        onClick={() => setLevel(opt.val)}
                      >
                        {opt.label}
                      </Button>
                    ))}
                  </div>
                </div>

                <div className="grid gap-1.5">
                  <Label htmlFor="quiz-budget" className="text-xs font-semibold">
                    {t("Ngân sách dự kiến (VND, tùy chọn)", "Estimated budget (VND, optional)")}
                  </Label>
                  <Input
                    id="quiz-budget"
                    type="number"
                    min={0}
                    step={100000}
                    placeholder={t("VD: 1000000 (bỏ trống nếu không giới hạn)", "e.g. 1000000 (empty = no limit)")}
                    className="num h-8 text-xs"
                    value={budgetVnd ?? ""}
                    onChange={(e) => setBudgetVnd(e.target.value === "" ? null : Math.max(0, Number(e.target.value)))}
                  />
                </div>
              </div>

              <div className="flex items-center justify-between rounded-xl border px-3.5 py-2.5">
                <Label htmlFor="quiz-eye-switch" className="text-xs font-medium">
                  {t("Muốn thêm bước chăm sóc vùng mắt (quầng thâm / bọng mắt / nhăn)", "Include eye care (dark circles / puffiness / fine lines)")}
                </Label>
                <Switch id="quiz-eye-switch" checked={hasEyeConcern} onCheckedChange={setHasEyeConcern} />
              </div>
            </div>
          )}

          {/* STEP 6 — One-Tap Confirmation Summary */}
          {step === 6 && (
            <div className="grid gap-4">
              <div>
                <h3 className="font-semibold">
                  {t("Xác nhận hồ sơ làn da của bạn", "Confirm your skin profile")}
                </h3>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  {t(
                    "Hồ sơ này sẽ được lưu vào tài khoản và đồng bộ trực tiếp cho Trợ lý AI ở mọi câu hỏi tiếp theo.",
                    "This profile will be saved to your account and synced directly into the AI assistant.",
                  )}
                </p>
              </div>

              <div className="flex flex-wrap gap-1.5 rounded-xl border bg-muted/40 p-3.5">
                <Badge variant="secondary">{skinLabel(aiSkinType)}</Badge>
                <Badge variant="secondary">{weatherLabel(weather)}</Badge>
                <Badge variant="secondary">{sensLabel(sensitivity)}</Badge>
                <Badge variant="secondary">{expLabel(experience)}</Badge>
                <Badge variant="default">
                  {t("Ưu tiên #1:", "Goal #1:")} {lang === "en" ? activeGoalObj.en : activeGoalObj.vi}
                </Badge>
                <Badge variant="outline">Level {level}</Badge>
                {effectiveBarrier && (
                  <Badge variant="destructive">{t("Phục hồi hàng rào trước", "Barrier-First")}</Badge>
                )}
                {hasFungalAcne && <Badge variant="outline">FA-Safe Lock</Badge>}
                {avoidFragrance && <Badge variant="outline">{t("Không hương liệu", "Fragrance-free")}</Badge>}
                {avoidSalicylate && <Badge variant="outline">{t("Tránh BHA/Salicylate", "No BHA/Salicylate")}</Badge>}
                {existingActives.length > 0 && (
                  <Badge variant="outline">
                    {t(`Có sẵn ${existingActives.length} hoạt chất`, `${existingActives.length} owned actives`)}
                  </Badge>
                )}
              </div>

              {effectiveBarrier && (
                <div className="flex items-start gap-2 rounded-xl border border-amber-500/40 bg-amber-500/10 p-3 text-xs">
                  <AlertTriangleIcon className="mt-0.5 size-4 shrink-0 text-amber-600 dark:text-amber-400" />
                  <span>
                    {t(
                      "Bạn đã bật dấu hiệu hàng rào tổn thương — AI sẽ ưu tiên phác đồ phục hồi dịu nhẹ trước khi mở lại các hoạt chất đặc trị mạnh.",
                      "Damaged barrier mode is active — the AI will prioritize gentle barrier repair before strong actives.",
                    )}
                  </span>
                </div>
              )}

              <div className="grid gap-2 pt-1 sm:grid-cols-2">
                <Button type="button" variant="outline" className="h-10" onClick={() => finish(false)}>
                  <CheckCircle2Icon className="size-4" />
                  {t("Lưu hồ sơ & chat tiếp với AI", "Save profile & keep chatting")}
                </Button>
                <Button type="button" className="h-10" onClick={() => finish(true)}>
                  <SparklesIcon className="size-4" />
                  {t("Lưu & Lên khung Routine ngay", "Save & Generate Routine")}
                </Button>
              </div>
            </div>
          )}
        </div>

        <div className="flex items-center justify-between border-t bg-muted/30 px-5 py-3">
          {step > 1 ? (
            <Button type="button" variant="ghost" size="sm" onClick={() => setStep((s) => Math.max(1, s - 1))}>
              <ArrowLeftIcon className="size-4" />
              {t("Quay lại", "Back")}
            </Button>
          ) : (
            <Button type="button" variant="ghost" size="sm" onClick={() => onOpenChange(false)}>
              {t("Đóng", "Close")}
            </Button>
          )}

          <div className="flex items-center gap-2">
            {step === 5 && (
              <Button type="button" variant="ghost" size="sm" onClick={() => setStep(6)}>
                {t("Bỏ qua bước này", "Skip")}
              </Button>
            )}
            {step < TOTAL_STEPS && (
              <Button
                type="button"
                size="sm"
                disabled={step === 1 && hasMedicalStop}
                onClick={() => setStep((s) => Math.min(TOTAL_STEPS, s + 1))}
              >
                {t("Tiếp tục", "Next")}
                <ArrowRightIcon className="size-4" />
              </Button>
            )}
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
