"use client";

import { WandSparklesIcon } from "lucide-react";

import { ScoreLabel } from "@/components/ScoreLabel";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { Fix, ScoreResult } from "@/lib/types";
import { cn } from "@/lib/utils";
import { useI18n } from "@/lib/i18n";

interface Props {
  result: ScoreResult | null;
  loading: boolean;
  error: string | null;
  onApplyFix?: (fix: Fix) => void;
}

const SEVERITY = {
  danger: { label: { vi: "Nguy cơ", en: "Risk" }, box: "border-danger/40 bg-danger-soft", text: "text-danger" },
  warning: { label: { vi: "Lưu ý", en: "Note" }, box: "border-warning/40 bg-warning-soft", text: "text-warning" },
  info: { label: { vi: "Gợi ý", en: "Tip" }, box: "border-info/30 bg-info-soft", text: "text-info" },
} as const;

export function ScorePanel({ result, loading, error, onApplyFix }: Props) {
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

      {result && result.issues.length > 0 && (
        <section aria-labelledby="issues-heading" className="grid gap-2">
          <h2 id="issues-heading" className="text-sm font-semibold">
            {t("Cần chú ý", "Needs attention")}
          </h2>
          <ul className="grid gap-2">
            {result.issues.map((issue, i) => {
              const s = SEVERITY[issue.severity];
              return (
                <li key={`${issue.code}-${i}`} data-testid="issue" data-severity={issue.severity} className={cn("rounded-lg border px-3 py-2.5 text-sm leading-snug", s.box)}>
                  <span className={cn("font-semibold", s.text)}>{pick(s.label)}: </span>
                  {issue.message}
                  {issue.fix && onApplyFix && (
                    <div className="mt-2 flex flex-wrap items-center gap-2">
                      <span className="min-w-40 flex-1 text-xs text-muted-foreground">{t("Gợi ý", "Suggestion")}: {issue.fix.label}</span>
                      <Button size="sm" variant="outline" className="bg-card" onClick={() => onApplyFix(issue.fix!)}>
                        <WandSparklesIcon />
                        {t("Áp dụng", "Apply")}
                      </Button>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      )}
    </div>
  );
}
