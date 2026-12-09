"use client";

// Sign-in page showcase: a score label that plays a tiny story on a loop.
// 1) a good routine, 2) an AHA is added the same night as retinol, the score drops and a
// conflict appears, 3) the one-click fix splits them across nights and the score recovers.

import { useReducedMotion } from "motion/react";
import { TriangleAlertIcon, WandSparklesIcon } from "lucide-react";
import { useEffect, useState } from "react";

import { AnimatePresence, m } from "@/components/motion";
import { ScoreRing } from "@/components/fx/ScoreRing";
import { LEVEL_BAR, LEVEL_TEXT, level } from "@/lib/score";
import { useI18n, type Text } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import { cn } from "@/lib/utils";

interface Scene {
  step: Text;
  total: number;
  grade: Text;
  scores: [number, number, number, number];
  note?: { tone: "warning" | "good"; text: Text };
}

const LABELS: { key: string; label: Text; weight: number }[] = [
  { key: "skin_fit", label: { vi: "Độ hợp da", en: "Skin fit" }, weight: 0.25 },
  { key: "irritation", label: { vi: "Mức kích ứng", en: "Irritation" }, weight: 0.2 },
  { key: "conflicts", label: { vi: "Xung đột hoạt chất", en: "Active conflicts" }, weight: 0.2 },
  { key: "completeness", label: { vi: "Độ đầy đủ các bước", en: "Completeness" }, weight: 0.15 },
];

const SCENES: Scene[] = [
  {
    step: { vi: "Routine tối 4 bước", en: "A 4-step evening routine" },
    total: 88,
    grade: { vi: "Rất phù hợp", en: "Great fit" },
    scores: [88, 85, 100, 100],
  },
  {
    step: { vi: "+ Thêm toner AHA cùng tối với retinol", en: "+ An AHA toner on the same night as retinol" },
    total: 62,
    grade: { vi: "Cần điều chỉnh", en: "Needs changes" },
    scores: [80, 45, 65, 100],
    note: { tone: "warning", text: { vi: "Retinoid + AHA cùng buổi dễ gây bong tróc", en: "Retinoid + AHA together often cause peeling" } },
  },
  {
    step: { vi: "Bấm “Tách sang ngày khác”", en: "Tap “Split across nights”" },
    total: 91,
    grade: { vi: "Rất phù hợp", en: "Great fit" },
    scores: [90, 88, 100, 100],
    note: { tone: "good", text: { vi: "AHA T2, T6 · Retinol T3, T7", en: "AHA Mon, Fri · Retinol Tue, Sat" } },
  },
];

const SCENE_MS = 3600;

export function ScoreDemo({ className }: { className?: string }) {
  const { t, pick } = useI18n();
  const deviceReduce = useReducedMotion();
  const { prefs } = usePrefs();
  const still = deviceReduce || prefs.motion === "reduce";
  const [i, setI] = useState(0);

  useEffect(() => {
    if (still) return;
    const id = setInterval(() => {
      // Don't run the story in a background tab.
      if (!document.hidden) setI((n) => (n + 1) % SCENES.length);
    }, SCENE_MS);
    return () => clearInterval(id);
  }, [still]);

  const scene = SCENES[i];
  return (
    <div className={cn("relative", className)} data-testid="score-demo" data-scene={i}>
      <div className="mb-3 flex h-7 items-center gap-2" aria-live="polite">
        <span className="flex gap-1" aria-hidden="true">
          {SCENES.map((_, n) => (
            <span key={n} className={cn("h-1.5 rounded-full bg-primary-foreground/30 transition-all duration-500", n === i ? "w-6 bg-primary-foreground" : "w-1.5")} />
          ))}
        </span>
        <AnimatePresence mode="wait" initial={false}>
          <m.span
            key={i}
            className="text-sm font-medium text-primary-foreground/90"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
          >
            {pick(scene.step)}
          </m.span>
        </AnimatePresence>
      </div>

      {/* Compact score card: the ring redraws and the bars slide on every scene. */}
      <div className="flex items-center gap-5 rounded-xl border-2 border-foreground bg-card p-4 text-card-foreground shadow-2xl shadow-black/25">
        <ScoreRing value={scene.total} label={pick(scene.grade)} size={112} />
        <div className="min-w-0 flex-1">
          <p className="text-xs font-semibold text-muted-foreground">{t("Điểm routine", "Routine score")}</p>
          <p className={cn("text-lg leading-tight font-bold", LEVEL_TEXT[level(scene.total)])} data-testid="score-demo-grade">
            {pick(scene.grade)}
          </p>
          <ul className="mt-2.5 grid gap-1.5">
            {LABELS.map((c, n) => {
              const v = scene.scores[n];
              return (
                <li key={c.key} className="grid gap-0.5">
                  <span className="flex justify-between text-[0.7rem]">
                    <span className="truncate">{pick(c.label)}</span>
                    <span className={cn("num font-semibold", LEVEL_TEXT[level(v)])}>{v}</span>
                  </span>
                  <span className="h-1 overflow-hidden rounded-full bg-muted">
                    <span className={cn("block h-full rounded-full transition-[width] duration-700 ease-out", LEVEL_BAR[level(v)])} style={{ width: `${v}%` }} />
                  </span>
                </li>
              );
            })}
          </ul>
        </div>
      </div>

      <div className="pointer-events-none absolute inset-x-4 -bottom-5 flex justify-center">
        <AnimatePresence mode="wait">
          {scene.note && (
            <m.div
              key={i}
              data-testid="score-demo-note"
              initial={{ opacity: 0, y: 12, scale: 0.95 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 8, scale: 0.97 }}
              transition={{ type: "spring", stiffness: 420, damping: 28 }}
              className={cn(
                "flex items-center gap-2 rounded-full border px-3.5 py-2 text-xs font-medium shadow-lg",
                scene.note.tone === "warning" ? "border-warning/40 bg-warning-soft text-foreground" : "border-good/40 bg-good-soft text-foreground",
              )}
            >
              {scene.note.tone === "warning" ? (
                <TriangleAlertIcon className="size-3.5 text-warning" aria-hidden="true" />
              ) : (
                <WandSparklesIcon className="size-3.5 text-good" aria-hidden="true" />
              )}
              {pick(scene.note.text)}
            </m.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
