"use client";

import { SearchIcon, WandSparklesIcon } from "lucide-react";

import { ScoreLabel } from "@/components/ScoreLabel";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { Fix, Issue, ScoreResult } from "@/lib/types";
import { AnimatePresence, SPRING, m } from "@/components/motion";
import { cn } from "@/lib/utils";
import { useI18n } from "@/lib/i18n";
import { useMeta } from "@/lib/meta";

interface Props {
  result: ScoreResult | null;
  loading: boolean;
  error: string | null;
  onApplyFix?: (fix: Fix) => void;
  /** Show this product type in the product list (for "missing step" issues). */
  onPickCategory?: (category: string) => void;
}

// Issues about a missing step, and the product type that fills it.
const MISSING_STEP: Record<string, string> = {
  missing_makeup_remover: "makeup_remover",
  missing_sunscreen: "sunscreen",
  missing_moisturizer: "moisturizer",
  missing_cleanser: "cleanser",
  double_cleanse: "makeup_remover",
};

const SEVERITY = {
  danger: { label: { vi: "Nguy cơ", en: "Risk" }, box: "border-danger/40 bg-danger-soft", text: "text-danger" },
  warning: { label: { vi: "Lưu ý", en: "Note" }, box: "border-warning/40 bg-warning-soft", text: "text-warning" },
  info: { label: { vi: "Gợi ý", en: "Tip" }, box: "border-info/30 bg-info-soft", text: "text-info" },
} as const;

/** Stable keys, so an issue that stays across re-scores is not animated out and back in. */
function issueKeys(issues: Issue[]): [string, Issue][] {
  const seen = new Map<string, number>();
  return issues.map((i) => {
    const base = [i.code, i.session ?? "", i.product_ids.join(","), i.days.join(",")].join("|");
    const n = seen.get(base) ?? 0;
    seen.set(base, n + 1);
    return [n ? `${base}#${n}` : base, i];
  });
}

export function ScorePanel({ result, loading, error, onApplyFix, onPickCategory }: Props) {
  const { label } = useMeta();
  const { t, pick } = useI18n();
  return (
    <div className="grid gap-4" aria-live="polite">
      {error && <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm">{error}</p>}
      {!result && !error && <Skeleton className="h-96 rounded-xl" />}
      {result && (
        <ScoreLabel
          total={result.total}
          grade={result.grade}
          criteria={result.criteria}
          costVnd={result.total_cost_vnd}
          busy={loading}
          footnote={t("Bấm vào từng tiêu chí để xem lý do. Điểm là gợi ý tham khảo, không thay cho tư vấn của bác sĩ da liễu.", "Tap a criterion to see why. The score is guidance only and does not replace a dermatologist.")}
        />
      )}

      {result && (
        // Stays mounted while the score is shown, so the first warnings animate in too.
        <section aria-labelledby="issues-heading" className={cn("grid gap-2", result.issues.length === 0 && "hidden")}>
          <h2 id="issues-heading" className="text-sm font-semibold">
            {t("Cần chú ý", "Needs attention")}
          </h2>
          <ul className="relative grid gap-2">
            <AnimatePresence initial={false} mode="popLayout">
            {issueKeys(result.issues).map(([key, issue]) => {
              const s = SEVERITY[issue.severity];
              return (
                <m.li
                  key={key}
                  layout="position"
                  initial={{ opacity: 0, y: -4 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, transition: { duration: 0.12 } }}
                  transition={SPRING}
                  data-testid="issue"
                  data-severity={issue.severity}
                  className={cn("rounded-lg border px-3 py-2.5 text-sm leading-snug", s.box)}
                >
                  <span className={cn("font-semibold", s.text)}>{pick(s.label)}: </span>
                  {issue.message}
                  {!issue.fix && onPickCategory && MISSING_STEP[issue.code] && (
                    <div className="mt-2">
                      <Button size="sm" variant="outline" className="bg-card" data-testid="issue-find" onClick={() => onPickCategory(MISSING_STEP[issue.code])}>
                        <SearchIcon />
                        {t(`Tìm ${label("categories", MISSING_STEP[issue.code]).toLowerCase()}`, `Find a ${label("categories", MISSING_STEP[issue.code]).toLowerCase()}`)}
                      </Button>
                    </div>
                  )}
                  {issue.fix && onApplyFix && (
                    <div className="mt-2 flex flex-wrap items-center gap-2">
                      <span className="min-w-40 flex-1 text-xs text-muted-foreground">{t("Gợi ý", "Suggestion")}: {issue.fix.label}</span>
                      <Button size="sm" variant="outline" className="bg-card" onClick={() => onApplyFix(issue.fix!)}>
                        <WandSparklesIcon />
                        {t("Áp dụng", "Apply")}
                      </Button>
                    </div>
                  )}
                </m.li>
              );
            })}
            </AnimatePresence>
          </ul>
        </section>
      )}
    </div>
  );
}
