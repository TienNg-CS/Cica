"use client";

import { WandSparklesIcon } from "lucide-react";

import { ScoreLabel } from "@/components/ScoreLabel";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { Fix, ScoreResult } from "@/lib/types";
import { cn } from "@/lib/utils";

interface Props {
  result: ScoreResult | null;
  loading: boolean;
  error: string | null;
  onApplyFix?: (fix: Fix) => void;
}

const SEVERITY = {
  danger: { label: "Nguy cơ", box: "border-danger/40 bg-danger-soft", text: "text-danger" },
  warning: { label: "Lưu ý", box: "border-warning/40 bg-warning-soft", text: "text-warning" },
  info: { label: "Gợi ý", box: "border-info/30 bg-info-soft", text: "text-info" },
} as const;

export function ScorePanel({ result, loading, error, onApplyFix }: Props) {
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
          footnote="Bấm vào từng tiêu chí để xem lý do. Điểm là gợi ý tham khảo, không thay cho tư vấn của bác sĩ da liễu."
        />
      )}

      {result && result.issues.length > 0 && (
        <section aria-labelledby="issues-heading" className="grid gap-2">
          <h2 id="issues-heading" className="text-sm font-semibold">
            Cần chú ý
          </h2>
          <ul className="grid gap-2">
            {result.issues.map((issue, i) => {
              const s = SEVERITY[issue.severity];
              return (
                <li key={`${issue.code}-${i}`} data-testid="issue" data-severity={issue.severity} className={cn("rounded-lg border px-3 py-2.5 text-sm leading-snug", s.box)}>
                  <span className={cn("font-semibold", s.text)}>{s.label}: </span>
                  {issue.message}
                  {issue.fix && onApplyFix && (
                    <div className="mt-2 flex flex-wrap items-center gap-2">
                      <span className="min-w-40 flex-1 text-xs text-muted-foreground">Gợi ý: {issue.fix.label}</span>
                      <Button size="sm" variant="outline" className="bg-card" onClick={() => onApplyFix(issue.fix!)}>
                        <WandSparklesIcon />
                        Áp dụng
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
