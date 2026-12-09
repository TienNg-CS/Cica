"use client";

// The signature element: the routine score set like the ingredient / facts panel on a
// cosmetics box. Heavy rules, one big number, one line per criterion.

import { ChevronDownIcon } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { formatVnd } from "@/lib/api";
import { LEVEL_BAR, LEVEL_TEXT, level } from "@/lib/score";
import type { CriterionScore } from "@/lib/types";
import { cn } from "@/lib/utils";
import { useI18n } from "@/lib/i18n";
import { Collapse } from "@/components/motion";

function useCountUp(target: number): number {
  const [value, setValue] = useState(target);
  const from = useRef(target);
  useEffect(() => {
    const reduce = typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce || from.current === target) {
      from.current = target;
      setValue(target);
      return;
    }
    const start = performance.now();
    const begin = from.current;
    let frame = 0;
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / 600);
      const eased = 1 - (1 - t) ** 3;
      setValue(Math.round(begin + (target - begin) * eased));
      if (t < 1) frame = requestAnimationFrame(tick);
      else from.current = target;
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [target]);
  return value;
}

interface Props {
  title?: string;
  total: number;
  grade: string;
  criteria: CriterionScore[];
  costVnd?: number;
  busy?: boolean;
  footnote?: ReactNode;
  /** Let people open each criterion to read why it scored that way. */
  expandable?: boolean;
  className?: string;
}

export function ScoreLabel({
  title,
  total,
  grade,
  criteria,
  costVnd,
  busy,
  footnote,
  expandable = true,
  className,
}: Props) {
  const { t } = useI18n();
  title ??= t("Điểm routine", "Routine score");
  const shown = useCountUp(total);
  const lvl = level(total);
  const [open, setOpen] = useState<string | null>(null);

  return (
    <section
      aria-label={title}
      aria-busy={busy}
      className={cn("rounded-xl border-2 border-foreground bg-card px-4 pt-3 pb-4 text-card-foreground", className)}
    >
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="text-base font-bold tracking-tight">{title}</h2>
        {busy && <span className="text-xs text-muted-foreground">{t("Đang tính…", "Calculating…")}</span>}
      </div>
      <div className="mt-2 h-2 bg-foreground" />

      <div className="flex items-end justify-between gap-4 py-3">
        <p className="leading-none">
          <span data-testid="score-total" className={cn("num text-6xl font-bold tracking-tighter", LEVEL_TEXT[lvl])}>
            {shown}
          </span>
          <span className="num ml-1 text-lg font-medium text-muted-foreground">/100</span>
        </p>
        <div className="text-right">
          <p data-testid="score-grade" className="text-lg font-semibold">
            {grade}
          </p>
          {costVnd !== undefined && (
            <p className="num text-xs text-muted-foreground">{t("Tổng chi phí", "Total cost")} {formatVnd(costVnd)}</p>
          )}
        </div>
      </div>

      {criteria.length > 0 && (
        <>
          <div className="h-1 bg-foreground" />
          <div className="flex justify-between py-1 text-xs font-semibold text-muted-foreground">
            <span>{t("Tiêu chí", "Criterion")}</span>
            <span>{t("Tỷ trọng · Điểm", "Weight · Score")}</span>
          </div>
          <ul className="border-t border-foreground/80">
            {criteria.map((c) => {
              const l = level(c.score);
              const expanded = open === c.key;
              const row = (
                <>
                  <span className="flex min-w-0 items-center gap-1.5">
                    <span className="truncate">{c.label}</span>
                    {expandable && (
                      <ChevronDownIcon
                        className={cn("size-3.5 shrink-0 text-muted-foreground transition-transform", expanded && "rotate-180")}
                        aria-hidden="true"
                      />
                    )}
                  </span>
                  <span className="flex items-center gap-3">
                    <span className="num w-9 text-right text-xs text-muted-foreground">{Math.round(c.weight * 100)}%</span>
                    <span className={cn("num w-8 text-right font-bold", LEVEL_TEXT[l])}>{c.score}</span>
                  </span>
                </>
              );
              return (
                <li key={c.key} className="border-b border-foreground/20 last:border-b-0" data-criterion={c.key}>
                  {expandable ? (
                    <button
                      type="button"
                      onClick={() => setOpen(expanded ? null : c.key)}
                      aria-expanded={expanded}
                      className="flex w-full items-center justify-between gap-3 py-2 text-left text-sm outline-none focus-visible:bg-muted"
                    >
                      {row}
                    </button>
                  ) : (
                    <div className="flex items-center justify-between gap-3 py-2 text-sm">{row}</div>
                  )}
                  <div className="mb-2 h-1 overflow-hidden rounded-full bg-muted" aria-hidden="true">
                    <div className={cn("h-full rounded-full transition-[width] duration-500", LEVEL_BAR[l])} style={{ width: `${c.score}%` }} />
                  </div>
                  <Collapse open={expanded}>
                    <ul className="mb-3 list-disc space-y-1 pl-5 text-xs leading-relaxed text-muted-foreground">
                      {c.reasons.map((r) => (
                        <li key={r}>{r}</li>
                      ))}
                    </ul>
                  </Collapse>
                </li>
              );
            })}
          </ul>
          <div className="mt-1 h-2 bg-foreground" />
        </>
      )}

      {footnote && <div className="pt-2 text-[0.7rem] leading-snug text-muted-foreground">{footnote}</div>}
    </section>
  );
}
